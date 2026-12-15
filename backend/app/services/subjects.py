from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError, ValidationFailed
from app.models import Mistake, Subject

_NAME_LABEL = "学科名称"
_NAME_MAX_LENGTH = 50

DEFAULT_SUBJECTS = ["语文", "数学", "英语", "物理", "化学", "生物", "政治", "历史", "地理"]


class SubjectService:
    """学科读写：默认学科初始化、增删改查，并在删除前检查是否仍被错题引用。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def seed_defaults(self) -> None:
        """库中一个学科都没有时写入九个默认学科；已有数据则原样返回，不覆盖用户改名。"""
        if self._session.scalar(select(Subject.id).limit(1)) is not None:
            return
        self._session.add_all(Subject(name=name) for name in DEFAULT_SUBJECTS)
        self._session.commit()

    def create(self, name: str) -> Subject:
        """新建学科并返回实体；名称重复时回滚并抛 ConflictError。"""
        subject = Subject(name=name)
        self._session.add(subject)
        try:
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            raise ConflictError("学科已存在") from None
        return subject

    def list_all(self) -> list[Subject]:
        """按创建顺序返回全部学科；不计算错题数，管理页可用 list_with_counts。"""
        return list(self._session.scalars(select(Subject).order_by(Subject.id)))

    def list_with_counts(self) -> list[tuple[Subject, int]]:
        """一次 LEFT JOIN + GROUP BY，算出每个学科下的错题数（含 0）。"""
        rows = self._session.execute(
            select(Subject, func.count(Mistake.id))
            .outerjoin(Mistake, Mistake.subject_id == Subject.id)
            .group_by(Subject.id)
            .order_by(Subject.id)
        )
        return [(subject, count) for subject, count in rows]

    def rename(self, subject_id: int, name: str) -> tuple[Subject, int]:
        """改名并返回 (学科, 该学科错题数)；不存在抛 NotFoundError，空名/超长抛 ValidationFailed，重名抛 ConflictError。"""
        subject = self._session.get(Subject, subject_id)
        if subject is None:
            raise NotFoundError("学科不存在")
        cleaned = name.strip()
        if not cleaned:
            raise ValidationFailed.for_field("name", "不能为空", _NAME_LABEL)
        if len(cleaned) > _NAME_MAX_LENGTH:
            raise ValidationFailed.for_field("name", "超出范围", _NAME_LABEL)
        if cleaned != subject.name:
            duplicate = self._session.scalar(
                select(Subject.id).where(Subject.name == cleaned, Subject.id != subject.id)
            )
            if duplicate is not None:
                raise ConflictError("学科已存在")
            subject.name = cleaned
            try:
                self._session.commit()
            except IntegrityError:
                self._session.rollback()
                raise ConflictError("学科已存在") from None
        count = (
            self._session.scalar(
                select(func.count()).select_from(Mistake).where(Mistake.subject_id == subject.id)
            )
            or 0
        )
        return subject, count

    def delete(self, subject_id: int) -> None:
        """删除空学科；不存在抛 NotFoundError，仍有错题时抛 ConflictError 并带上数量。"""
        subject = self._session.get(Subject, subject_id)
        if subject is None:
            raise NotFoundError("学科不存在")
        count = (
            self._session.scalar(
                select(func.count()).select_from(Mistake).where(Mistake.subject_id == subject_id)
            )
            or 0
        )
        if count > 0:
            raise ConflictError(
                f"该学科下还有 {count} 道错题，请先处理这些错题",
                {"mistake_count": count},
            )
        self._session.delete(subject)
        self._session.commit()
