"""手工组卷路由：创建试卷、查历史、导出 Word。"""

from urllib.parse import quote

from fastapi import APIRouter, Response

from app.api.deps import PaperServiceDep
from app.schemas import Envelope, ItemList, PaperCreate, PaperOut, created, ok

router = APIRouter(prefix="/api/papers", tags=["papers"])

_DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@router.get("", response_model=Envelope[ItemList[PaperOut]])
def list_papers(service: PaperServiceDep) -> dict:
    """列出历史试卷，按生成时间从新到旧；只返回元信息与题目数。"""
    items = [
        PaperOut(
            id=paper.id,
            title=paper.title,
            class_name=paper.class_name,
            exam_date=paper.exam_date,
            created_at=paper.created_at,
            question_count=len(paper.items),
        )
        for paper in service.list_all()
    ]
    return ok({"items": items})


@router.post("", status_code=201, response_model=Envelope[PaperOut])
def create_paper(body: PaperCreate, service: PaperServiceDep) -> dict:
    """按选中的错题创建试卷快照；题目不存在返回 404。"""
    paper = service.create(
        title=body.title,
        class_name=body.class_name,
        exam_date=body.exam_date,
        mistake_ids=body.mistake_ids,
    )
    return created(
        PaperOut(
            id=paper.id,
            title=paper.title,
            class_name=paper.class_name,
            exam_date=paper.exam_date,
            created_at=paper.created_at,
            question_count=len(paper.items),
        )
    )


@router.get("/{paper_id}/export")
def export_paper(paper_id: int, service: PaperServiceDep) -> Response:
    """导出 Word：题号连续、答案单独成页、页眉为试卷标题；不存在返回 404。"""
    filename, content = service.build_docx(paper_id)
    quoted = quote(filename)
    return Response(
        content=content,
        media_type=_DOCX_MEDIA_TYPE,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quoted}"},
    )
