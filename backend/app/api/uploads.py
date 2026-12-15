from dataclasses import asdict

from fastapi import APIRouter, UploadFile

from app.api.deps import UploadServiceDep
from app.errors import BadRequestError
from app.schemas import Envelope, OcrOut, UploadOut, created

router = APIRouter(prefix="/api/uploads", tags=["uploads"])


@router.post("", status_code=201, response_model=Envelope[UploadOut])
def upload_image(service: UploadServiceDep, file: UploadFile | None = None) -> dict:
    """上传题目图片：校验大小与格式后存盘，并顺带返回 OCR 草稿。

    未选文件返回 400，超限返回 413，格式不支持返回 415；OCR 失败不影响上传成功。
    """
    if file is None:
        raise BadRequestError("请选择要上传的图片")
    # 多读 1 字节用于判断是否超限，避免把超大文件整个读进内存
    content = file.file.read(service.max_bytes + 1)
    image_id, result = service.handle(content)
    return created(
        UploadOut(
            image_id=image_id,
            image_url=f"/api/images/{image_id}",
            ocr=OcrOut(**asdict(result)),
        )
    )
