"""把一道错题渲染成"手机拍摄的错题照片"。

用途：替代从网络下载的无关图片，保证图片内容与数据库里的题干完全一致。
同一份题干文本既写进库，也画到图上，因此不需要逐张肉眼比对。

排版规则：中文用楷体，英文与公式用 Times New Roman（整词连排，不逐字拆），
两者都不支持的生僻符号回退到微软雅黑。

命令行示例（在 backend 目录下）：

    uv run python scripts/render_question_image.py --subject 数学 --index 1 \
        --content "已知函数 f(x)=x²−4x+3，求它在区间 [0,3] 上的最大值与最小值。" \
        --out ../samples/math-1.jpg
"""

import argparse
import io
import random
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# 纸面与墨色，和前端界面的练习本风格保持一致
PAPER = "#fffdf6"
RULE = "#cfe0ee"
MARGIN_LINE = "#e8a09a"
INK = "#1f2a44"
LABEL_INK = "#d0312d"
NOTE_INK = "#aec6d8"

CANVAS = (1200, 900)
BODY_FONT_SIZE = 46
LABEL_FONT_SIZE = 38
NOTE_FONT_SIZE = 26
FIRST_LINE_TOP = 132
LINE_STEP = 92
BODY_X = 196
MAX_TEXT_WIDTH = 860

FONT_DIR = Path(r"C:\Windows\Fonts")
CJK_FONT_CANDIDATES = [FONT_DIR / "simkai.ttf", FONT_DIR / "STKAITI.TTF"]
LATIN_FONT_CANDIDATES = [FONT_DIR / "times.ttf", FONT_DIR / "msyh.ttc"]
FALLBACK_FONT_CANDIDATES = [FONT_DIR / "msyh.ttc", FONT_DIR / "simsun.ttc"]
LABEL_FONT_CANDIDATES = [FONT_DIR / "simhei.ttf", FONT_DIR / "msyh.ttc"]

# 中文按字断行；连续的英文、数字、ASCII 符号（如 [0,3]）整体不拆
_TOKEN = re.compile(r"[^\u4e00-\u9fff\u3000-\u303f\uff00-\uffef\s]+|\s+|.")


def _is_cjk(char: str) -> bool:
    """判断是否为中日韩文字或全角标点，这类字符逐字断行。"""
    code = ord(char)
    return 0x4E00 <= code <= 0x9FFF or 0x3000 <= code <= 0x303F or 0xFF00 <= code <= 0xFFEF


def _pick_font(candidates: list[Path], size: int) -> ImageFont.FreeTypeFont:
    """按候选顺序取第一个存在的字体；全部缺失时抛 FileNotFoundError。

    参数：candidates 为字体文件路径列表，size 为像素字号。
    返回：已加载的字体对象。
    异常：候选项都不存在时抛 FileNotFoundError，避免静默用默认字体画出乱码。
    """
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    raise FileNotFoundError(f"找不到可用字体：{[str(p) for p in candidates]}")


class Typesetter:
    """中英混排：中文楷体、拉丁字母与公式 Times New Roman，缺字形再回退。

    构造参数：cjk 中文字体、latin 西文字体、fallback 兜底字体（同为正文号）。
    """

    def __init__(
        self,
        cjk: ImageFont.FreeTypeFont,
        latin: ImageFont.FreeTypeFont,
        fallback: ImageFont.FreeTypeFont,
    ) -> None:
        self.cjk = cjk
        self.latin = latin
        self.fallback = fallback
        self._notdef = {
            id(cjk): bytes(cjk.getmask("\ue000")),
            id(latin): bytes(latin.getmask("\ue000")),
        }

    def _has_glyph(self, font: ImageFont.FreeTypeFont, char: str) -> bool:
        """判断字体是否有该字符的字形；空白字符一律视为有。"""
        if char.isspace():
            return True
        notdef = self._notdef.get(id(font))
        if notdef is None:
            notdef = bytes(font.getmask("\ue000"))
            self._notdef[id(font)] = notdef
        return bytes(font.getmask(char)) != notdef

    def width(self, token: str) -> float:
        """计算一个排版单元的像素宽度；拉丁整词用整体字宽，中文逐字累加。"""
        if token.isascii() and token.strip():
            return self.latin.getlength(token)
        return sum(self.cjk.getlength(char) for char in token)

    def draw(
        self, draw: ImageDraw.ImageDraw, xy: tuple[float, float], token: str, fill: str
    ) -> None:
        """绘制一个排版单元：拉丁整词一次绘出以保留字距，中文逐字绘制。"""
        x, y = xy
        if token.isascii() and token.strip():
            draw.text((x, y), token, font=self.latin, fill=fill)
            return
        for char in token:
            font = self.cjk if self._has_glyph(self.cjk, char) else self.fallback
            draw.text((x, y), char, font=font, fill=fill)
            x += font.getlength(char)


def _wrap(text: str, typesetter: Typesetter, max_width: float) -> list[str]:
    """按像素宽度折行，中文逐字断、英文整词不拆。

    参数：text 原始文本（可含换行），typesetter 排版器，max_width 行宽上限。
    返回：折行后的文本行列表，已去掉空行。
    失败行为：不抛异常；超宽单词单独成行。
    """
    lines: list[str] = []
    for paragraph in text.split("\n"):
        line = ""
        for token in _TOKEN.findall(paragraph):
            if token.isspace() and not line:
                continue
            if typesetter.width(line + token) <= max_width or not line:
                line += token
            else:
                lines.append(line.rstrip())
                line = "" if token.isspace() else token
        lines.append(line.rstrip())
    return [item for item in lines if item != ""] or [""]


def text_width(text: str) -> float:
    """按当前排版规则计算一段文本的像素宽度（不折行）。

    参数：text 待测文本。
    返回：像素宽度；用于判断某一行是否会被自动折行。
    """
    typesetter = Typesetter(
        _pick_font(CJK_FONT_CANDIDATES, BODY_FONT_SIZE),
        _pick_font(LATIN_FONT_CANDIDATES, BODY_FONT_SIZE),
        _pick_font(FALLBACK_FONT_CANDIDATES, BODY_FONT_SIZE),
    )
    return typesetter.width(text)


def measure_lines(content: str, max_width: int = MAX_TEXT_WIDTH) -> list[str]:
    """返回按当前排版规则实际画出的文本行。

    参数：content 题干正文，max_width 行宽上限。
    返回：折行结果；行数多于原文的显式行数，说明发生了自动折行（可能不好看）。
    """
    typesetter = Typesetter(
        _pick_font(CJK_FONT_CANDIDATES, BODY_FONT_SIZE),
        _pick_font(LATIN_FONT_CANDIDATES, BODY_FONT_SIZE),
        _pick_font(FALLBACK_FONT_CANDIDATES, BODY_FONT_SIZE),
    )
    return _wrap(content, typesetter, max_width)


def render_question_image(
    content: str,
    subject: str,
    index: int,
    out_path: Path,
    *,
    seed: int = 1,
    rotate: float = 0.5,
) -> Image.Image:
    """渲染一张题目图片并保存为 JPEG。

    参数：content 题干正文；subject 学科名（画在右上角）；index 题号；
    out_path 输出路径；seed 控制噪点与倾斜的随机源；rotate 倾斜角度（度）。
    返回：已保存的 PIL 图像对象。
    失败行为：字体缺失抛 FileNotFoundError；目录不可写时由 PIL 抛 OSError。
    """
    rng = random.Random(seed)
    image = Image.new("RGB", CANVAS, PAPER)
    draw = ImageDraw.Draw(image)

    for y in range(FIRST_LINE_TOP + 54, CANVAS[1], LINE_STEP):
        draw.line([(0, y), (CANVAS[0], y)], fill=RULE, width=2)
    draw.line([(168, 0), (168, CANVAS[1])], fill=MARGIN_LINE, width=3)

    typesetter = Typesetter(
        _pick_font(CJK_FONT_CANDIDATES, BODY_FONT_SIZE),
        _pick_font(LATIN_FONT_CANDIDATES, BODY_FONT_SIZE),
        _pick_font(FALLBACK_FONT_CANDIDATES, BODY_FONT_SIZE),
    )
    label_font = _pick_font(LABEL_FONT_CANDIDATES, LABEL_FONT_SIZE)
    note_font = _pick_font(FALLBACK_FONT_CANDIDATES, NOTE_FONT_SIZE)

    draw.text((40, 36), subject, font=note_font, fill=MARGIN_LINE)
    note = "错题整理"
    draw.text(
        (CANVAS[0] - 60 - draw.textlength(note, font=note_font), 36),
        note,
        font=note_font,
        fill=NOTE_INK,
    )

    draw.text((42, FIRST_LINE_TOP - 2), f"{index}.", font=label_font, fill=LABEL_INK)

    for offset, line in enumerate(_wrap(content, typesetter, MAX_TEXT_WIDTH)):
        typesetter.draw(draw, (BODY_X, FIRST_LINE_TOP + offset * LINE_STEP), line, INK)

    if rotate:
        image = image.rotate(
            rng.uniform(-rotate, rotate), resample=Image.BICUBIC, expand=False, fillcolor=PAPER
        )

    noise = Image.effect_noise(CANVAS, 18).convert("L")
    image = Image.blend(image, Image.merge("RGB", (noise, noise, noise)), 0.045)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=88, optimize=True)
    out_path.write_bytes(buffer.getvalue())
    return image


def main() -> None:
    """命令行入口：渲染单张题目图片，打印文件大小与像素尺寸。"""
    parser = argparse.ArgumentParser(description="渲染单张题目图片")
    parser.add_argument("--content", required=True, help="题干正文")
    parser.add_argument("--subject", required=True, help="学科名")
    parser.add_argument("--index", type=int, default=1, help="题号，从 1 开始")
    parser.add_argument("--out", required=True, help="输出图片路径（.jpg）")
    parser.add_argument("--seed", type=int, default=1, help="噪点与倾斜随机种子")
    args = parser.parse_args()

    out = Path(args.out)
    image = render_question_image(args.content, args.subject, args.index, out, seed=args.seed)
    print(f"saved={out.resolve()} size={out.stat().st_size} px={image.size}")


if __name__ == "__main__":
    main()
