from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError, ValidationFailed
from app.models import Mistake, Tag, mistake_tag

_NAME_LABEL = "标签名称"
_NAME_MAX_LENGTH = 50


def _clean_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise ValidationFailed.for_field("name", "不能为空", _NAME_LABEL)
    if len(cleaned) > _NAME_MAX_LENGTH:
        raise ValidationFailed.for_field("name", "超出范围", _NAME_LABEL)
    return cleaned


class TagService:
    """知识点标签读写：统计引用数、改名与删除；删除时先解除错题关联。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_with_counts(self, subject_id: int | None = None) -> list[tuple[Tag, int]]:
        """列出标签及其使用次数，按名称排序。

        参数：`subject_id` 为空时统计全库；传学科编号时只返回该学科错题用到的标签，
        使用次数也只算该学科，供列表页按学科收窄标签选项。
        返回：`[(标签, 使用次数)]`；传学科但该学科没有错题时返回空列表，不抛异常。
        """
        if subject_id is None:
            stmt = (
                select(Tag, func.count(mistake_tag.c.mistake_id))
                .outerjoin(mistake_tag, mistake_tag.c.tag_id == Tag.id)
                .group_by(Tag.id)
                .order_by(Tag.name)
            )
        else:
            # 内连接即可：只要该学科实际用到的标签，使用次数也只数该学科的错题
            stmt = (
                select(Tag, func.count(Mistake.id))
                .join(mistake_tag, mistake_tag.c.tag_id == Tag.id)
                .join(Mistake, Mistake.id == mistake_tag.c.mistake_id)
                .where(Mistake.subject_id == subject_id)
                .group_by(Tag.id)
                .order_by(Tag.name)
            )
        return [(tag, count) for tag, count in self._session.execute(stmt)]

    def _count(self, tag_id: int) -> int:
        return (
            self._session.scalar(
                select(func.count()).select_from(mistake_tag).where(mistake_tag.c.tag_id == tag_id)
            )
            or 0
        )

    def rename(self, tag_id: int, name: str) -> tuple[Tag, int]:
        """改名并返回 (标签, 使用数)；不存在抛 NotFoundError，空名/超长抛 ValidationFailed，重名抛 ConflictError。"""
        tag = self._session.get(Tag, tag_id)
        if tag is None:
            raise NotFoundError("标签不存在")
        cleaned = _clean_name(name)
        if cleaned != tag.name:
            duplicate = self._session.scalar(
                select(Tag.id).where(Tag.name == cleaned, Tag.id != tag.id)
            )
            if duplicate is not None:
                raise ConflictError("标签已存在")
            tag.name = cleaned
            try:
                self._session.commit()
            except IntegrityError:
                self._session.rollback()
                raise ConflictError("标签已存在") from None
        return tag, self._count(tag.id)

    def delete(self, tag_id: int) -> None:
        """删除标签并解除它与错题的关联；不存在抛 NotFoundError，事务失败会回滚后重抛。"""
        tag = self._session.get(Tag, tag_id)
        if tag is None:
            raise NotFoundError("标签不存在")
        try:
            # tag_id 的外键没有级联：先解除关联，再删标签，同一事务
            self._session.execute(mistake_tag.delete().where(mistake_tag.c.tag_id == tag_id))
            self._session.delete(tag)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
