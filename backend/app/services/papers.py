"""手工组卷：把选中的错题按顺序快照成试卷，并导出为 Word。"""

from datetime import date
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import NotFoundError, ValidationFailed
from app.models import Mistake, Paper, PaperItem
from app.services.images import ImageService
from app.services.mistakes import Clock

_MAX_QUESTIONS = 100
_MAX_IMAGE_WIDTH = Cm(14)
_MAX_IMAGE_HEIGHT = Cm(11)


class PaperService:
    """试卷业务层：创建快照、查历史、生成 Word 文件。

    快照保存题干/答案/图片编号/学科名，原错题之后被清理也能重新导出。
    失败时抛 `ValidationFailed`（空选/超量）或 `NotFoundError`（错题不存在）。
    """

    def __init__(self, session: Session, clock: Clock, images: ImageService) -> None:
        self._session = session
        self._clock = clock
        self._images = images

    def create(
        self,
        *,
        title: str,
        class_name: str,
        exam_date: date | None,
        mistake_ids: list[int],
    ) -> Paper:
        """按给定顺序创建一份试卷快照。

        参数：标题、班级、考试日期（空则取今天）、题目编号列表。
        返回：已提交的 Paper 对象。
        异常：编号为空/超过 100 道抛 422；任一编号不存在抛 404。
        """
        unique = list(dict.fromkeys(mistake_ids))
        if not unique:
            raise ValidationFailed.for_field("mistake_ids", "不能为空", "错题编号")
        if len(unique) > _MAX_QUESTIONS:
            raise ValidationFailed.for_field("mistake_ids", "一次最多 100 道", "错题编号")

        rows = self._session.scalars(select(Mistake).where(Mistake.id.in_(unique))).all()
        found = {mistake.id: mistake for mistake in rows}
        missing = [mistake_id for mistake_id in unique if mistake_id not in found]
        if missing:
            raise NotFoundError("错题不存在", {"ids": missing})

        paper = Paper(
            title=title,
            class_name=class_name,
            exam_date=exam_date or self._clock().date(),
            created_at=self._clock(),
        )
        for position, mistake_id in enumerate(unique, start=1):
            mistake = found[mistake_id]
            paper.items.append(
                PaperItem(
                    position=position,
                    content=mistake.content,
                    answer=mistake.answer,
                    image_id=mistake.image_id,
                    subject_name=mistake.subject.name,
                )
            )
        self._session.add(paper)
        self._session.commit()
        return paper

    def list_all(self) -> list[Paper]:
        """按生成时间倒序列出全部试卷（同一时间按 id 倒序）。"""
        return list(
            self._session.scalars(select(Paper).order_by(Paper.created_at.desc(), Paper.id.desc()))
        )

    def get(self, paper_id: int) -> Paper:
        """按编号取试卷；不存在时抛 `NotFoundError`（404）。"""
        paper = self._session.get(Paper, paper_id)
        if paper is None:
            raise NotFoundError("试卷不存在")
        return paper

    def build_docx(self, paper_id: int) -> tuple[str, bytes]:
        """生成 Word 文件，返回 (建议文件名, 二进制内容)。

        题干图片按原始宽高比缩放，最大宽 14cm、高 11cm；答案单独一页，
        页眉写试卷标题。图片文件缺失时跳过图片，不阻断整份导出。
        """
        paper = self.get(paper_id)
        document = Document()
        self._setup_page(document, paper.title)

        document.add_paragraph(paper.title, style="Title").alignment = WD_ALIGN_PARAGRAPH.CENTER
        meta = (
            f"{paper.class_name}　{paper.exam_date.isoformat()}"
            if paper.class_name
            else paper.exam_date.isoformat()
        )
        document.add_paragraph(meta).alignment = WD_ALIGN_PARAGRAPH.CENTER

        for item in paper.items:
            paragraph = document.add_paragraph()
            paragraph.add_run(f"{item.position}. ").bold = True
            paragraph.add_run(item.content)
            paragraph.add_run(f"（{item.subject_name}）").font.size = Pt(9)
            self._add_picture(document, item.image_id)

        document.add_page_break()
        document.add_paragraph("参考答案", style="Heading 1")
        for item in paper.items:
            paragraph = document.add_paragraph()
            paragraph.add_run(f"{item.position}. ").bold = True
            paragraph.add_run(item.answer or "（未填写答案）")

        buffer = BytesIO()
        document.save(buffer)
        return f"{paper.title}.docx", buffer.getvalue()

    def _setup_page(self, document: Document, title: str) -> None:
        """设置 A4 纸、页边距、正文字体与页眉标题。"""
        section = document.sections[0]
        section.page_width = Cm(21)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)

        normal = document.styles["Normal"]
        normal.font.name = "宋体"
        normal.font.size = Pt(11)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
        section.header.paragraphs[0].text = title

    def _add_picture(self, document: Document, image_id: str | None) -> None:
        """按原图宽高比把题目图片放进 Word；文件缺失时静默跳过。"""
        if not image_id:
            return
        path: Path | None = self._images.find(image_id) if self._images.exists(image_id) else None
        if path is None:
            return
        with Image.open(path) as image:
            width, height = image.size
        max_width = _MAX_IMAGE_WIDTH
        max_height = _MAX_IMAGE_HEIGHT
        ratio = width / height if height else 1
        if ratio >= 1:
            draw_width = min(max_width, max_height * ratio)
            document.add_picture(str(path), width=draw_width)
        else:
            draw_height = min(max_height, max_width / ratio)
            document.add_picture(str(path), height=draw_height)
