from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import MistakeServiceDep
from app.schemas import (
    BatchDeleteOut,
    BatchDeleteRequest,
    Difficulty,
    Envelope,
    MasteryUpdate,
    MistakeCreate,
    MistakeOut,
    MistakeUpdate,
    Page,
    created,
    ok,
)

router = APIRouter(prefix="/api/mistakes", tags=["mistakes"])


@router.get("", response_model=Envelope[Page[MistakeOut]])
def list_mistakes(
    service: MistakeServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    subject_id: Annotated[int | None, Query()] = None,
    tag: Annotated[list[str] | None, Query()] = None,
    mastery_min: Annotated[int | None, Query(ge=1, le=5)] = None,
    mastery_max: Annotated[int | None, Query(ge=1, le=5)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    difficulty: Annotated[Difficulty | None, Query()] = None,
) -> dict:
    """按学科、标签、掌握程度区间、难度与关键字筛选错题，分页返回。

    各条件取交集；返回值额外带 overall_total（不受筛选影响的总数），供容量提醒使用。
    """
    items, total, overall_total = service.list_page(
        page=page,
        page_size=page_size,
        subject_id=subject_id,
        tags=tag or [],
        mastery_min=mastery_min,
        mastery_max=mastery_max,
        q=q,
        difficulty=difficulty,
    )
    return ok(
        {
            "items": [MistakeOut.from_model(m) for m in items],
            "total": total,
            "page": page,
            "page_size": page_size,
            "overall_total": overall_total,
        }
    )


@router.post("/batch-delete", response_model=Envelope[BatchDeleteOut])
def batch_delete(body: BatchDeleteRequest, service: MistakeServiceDep) -> dict:
    """批量清理已掌握错题：删除达到四级的，低于四级的保留并说明原因。

    任一编号不存在返回 404；一条都达不到四级返回 409，整批不执行。
    """
    deleted_ids, skipped = service.batch_delete(body.ids)
    return ok({"deleted_ids": deleted_ids, "skipped": skipped})


@router.patch("/{mistake_id}", response_model=Envelope[MistakeOut])
def update_mistake(mistake_id: int, body: MistakeUpdate, service: MistakeServiceDep) -> dict:
    """编辑错题内容：校验规则与录入一致，不改掌握程度，只刷新 updated_at。"""
    mistake = service.update(
        mistake_id,
        content=body.content,
        subject_id=body.subject_id,
        answer=body.answer,
        error_reason=body.error_reason,
        tags=body.tags,
        image_id=body.image_id,
        difficulty=body.difficulty,
    )
    return ok(MistakeOut.from_model(mistake))


@router.delete("/{mistake_id}", response_model=Envelope[None])
def delete_mistake(mistake_id: int, service: MistakeServiceDep) -> dict:
    """清理单道错题：只允许四级及以上，未达标返回 409 并带上当前等级。"""
    service.delete(mistake_id)
    return ok()


@router.put("/{mistake_id}/mastery", response_model=Envelope[MistakeOut])
def set_mastery(mistake_id: int, body: MasteryUpdate, service: MistakeServiceDep) -> dict:
    """设置掌握程度：跨过四级时记掌握时间，回落到四级以下则清空掌握时间。"""
    mistake = service.set_mastery(mistake_id, body.level)
    return ok(MistakeOut.from_model(mistake))


@router.get("/{mistake_id}", response_model=Envelope[MistakeOut])
def get_mistake(mistake_id: int, service: MistakeServiceDep) -> dict:
    """按编号取单道错题，不存在时返回 404。"""
    return ok(MistakeOut.from_model(service.get(mistake_id)))


@router.post("", status_code=201, response_model=Envelope[MistakeOut])
def create_mistake(body: MistakeCreate, service: MistakeServiceDep) -> dict:
    """录入一道错题：初始掌握程度固定为一级，学科与图片必须已存在。"""
    mistake = service.create(
        content=body.content,
        subject_id=body.subject_id,
        answer=body.answer,
        error_reason=body.error_reason,
        tags=body.tags,
        image_id=body.image_id,
        difficulty=body.difficulty,
    )
    return created(MistakeOut.from_model(mistake))
