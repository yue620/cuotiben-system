from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import TagServiceDep
from app.schemas import Envelope, ItemList, NameUpdate, TagOut, ok

router = APIRouter(prefix="/api/tags", tags=["tags"])


@router.get("", response_model=Envelope[ItemList[TagOut]])
def list_tags(
    service: TagServiceDep,
    subject_id: Annotated[int | None, Query(ge=1)] = None,
) -> dict:
    """列出知识点标签，按名称排序，并带上每个标签的使用次数。

    传 `subject_id` 时只返回该学科错题用到的标签，次数也只统计该学科，
    供列表页在选定学科后收窄标签选项。
    """
    items = [
        TagOut(id=t.id, name=t.name, mistake_count=n)
        for t, n in service.list_with_counts(subject_id)
    ]
    return ok({"items": items})


@router.patch("/{tag_id}", response_model=Envelope[TagOut])
def rename_tag(tag_id: int, body: NameUpdate, service: TagServiceDep) -> dict:
    """重命名标签：空名、超长、重名分别给出中文提示，成功后回填使用次数。"""
    tag, mistake_count = service.rename(tag_id, body.name)
    return ok({"id": tag.id, "name": tag.name, "mistake_count": mistake_count})


@router.delete("/{tag_id}", response_model=Envelope[None])
def delete_tag(tag_id: int, service: TagServiceDep) -> dict:
    """删除标签：先解除与错题的关联再删标签，同一事务内完成，不留悬空关联。"""
    service.delete(tag_id)
    return ok()
