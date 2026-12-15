from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class OcrResult:
    """一次 OCR 的结构化结果：status 为 ok/empty/failed，text 为识别正文，message 给用户看的原因。"""

    status: Literal["ok", "empty", "failed"]
    text: str
    message: str | None = None


class OcrEngine(Protocol):
    """OCR 引擎适配器。实现必须自行捕获异常并返回 status="failed"，不得向外抛出。"""

    def recognize(self, image_bytes: bytes) -> OcrResult:
        """识别图片中的文字；实现必须自行兜底异常并返回 failed 结果，不向外抛出。"""
        ...
