from fastapi import APIRouter

from app.api.deps import SubjectServiceDep
from app.schemas import Envelope, ItemList, NameUpdate, SubjectCreate, SubjectOut, created, ok

router = APIRouter(prefix="/api/subjects", tags=["subjects"])


@router.get("", response_model=Envelope[ItemList[SubjectOut]])
def list_subjects(service: SubjectServiceDep) -> dict:
    """列出全部学科，按学科 id 升序，并带上每个学科下的错题数。"""
    items = [
        SubjectOut(id=s.id, name=s.name, mistake_count=n) for s, n in service.list_with_counts()
    ]
    return ok({"items": items})


@router.post("", status_code=201, response_model=Envelope[SubjectOut])
def create_subject(body: SubjectCreate, service: SubjectServiceDep) -> dict:
    """新增学科；名称重复时返回 409，不会建出两条同名记录。"""
    return created(SubjectOut.model_validate(service.create(body.name)))


@router.patch("/{subject_id}", response_model=Envelope[SubjectOut])
def rename_subject(subject_id: int, body: NameUpdate, service: SubjectServiceDep) -> dict:
    """重命名学科：空名、超长、重名分别给出中文提示，成功后回填最新题量。"""
    subject, mistake_count = service.rename(subject_id, body.name)
    return ok({"id": subject.id, "name": subject.name, "mistake_count": mistake_count})


@router.delete("/{subject_id}", response_model=Envelope[None])
def delete_subject(subject_id: int, service: SubjectServiceDep) -> dict:
    """删除学科；学科下仍有错题时拒绝删除并告知剩余题数。"""
    service.delete(subject_id)
    return ok()
