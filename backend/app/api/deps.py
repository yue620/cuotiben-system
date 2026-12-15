from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings
from app.ocr.base import OcrEngine
from app.services.images import ImageService
from app.services.mistakes import Clock, MistakeService
from app.services.papers import PaperService
from app.services.subjects import SubjectService
from app.services.tags import TagService
from app.services.uploads import UploadService


def get_settings(request: Request) -> Settings:
    """取出应用启动时装配好的配置对象，避免每个请求重新读环境变量。"""
    return request.app.state.settings


def get_ocr_engine(request: Request) -> OcrEngine:
    """取出应用级的 OCR 引擎单例，模型只加载一次。"""
    return request.app.state.ocr_engine


def get_session(request: Request) -> Iterator[Session]:
    """请求级数据库会话：请求结束自动关闭，异常时由服务层自行回滚。"""
    with request.app.state.session_factory() as session:
        yield session


SettingsDep = Annotated[Settings, Depends(get_settings)]
OcrEngineDep = Annotated[OcrEngine, Depends(get_ocr_engine)]
SessionDep = Annotated[Session, Depends(get_session)]


def get_subject_service(session: SessionDep) -> SubjectService:
    """装配学科服务，注入请求级会话。"""
    return SubjectService(session)


def get_image_service(settings: SettingsDep) -> ImageService:
    """装配图片服务，图片目录统一取配置里的数据目录。"""
    return ImageService(settings.data_dir)


ImageServiceDep = Annotated[ImageService, Depends(get_image_service)]


def get_upload_service(
    images: ImageServiceDep, ocr_engine: OcrEngineDep, settings: SettingsDep
) -> UploadService:
    """装配上传服务：图片存储 + OCR 引擎 + 大小上限。"""
    return UploadService(images, ocr_engine, settings.max_upload_mb)


def get_clock(request: Request) -> Clock:
    """取出应用时钟；测试里可换成可拨动的假时钟。"""
    return request.app.state.clock


ClockDep = Annotated[Clock, Depends(get_clock)]


def get_mistake_service(
    session: SessionDep, clock: ClockDep, images: ImageServiceDep
) -> MistakeService:
    """装配错题服务：会话、时钟、图片服务三者缺一不可。"""
    return MistakeService(session, clock, images)


def get_tag_service(session: SessionDep) -> TagService:
    """装配标签服务，注入请求级会话。"""
    return TagService(session)


MistakeServiceDep = Annotated[MistakeService, Depends(get_mistake_service)]
SubjectServiceDep = Annotated[SubjectService, Depends(get_subject_service)]
TagServiceDep = Annotated[TagService, Depends(get_tag_service)]
UploadServiceDep = Annotated[UploadService, Depends(get_upload_service)]


def get_paper_service(
    session: SessionDep, clock: ClockDep, images: ImageServiceDep
) -> PaperService:
    """装配试卷服务：会话、时钟、图片服务三者缺一不可。"""
    return PaperService(session, clock, images)


PaperServiceDep = Annotated[PaperService, Depends(get_paper_service)]
