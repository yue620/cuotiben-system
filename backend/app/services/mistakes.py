from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError, ValidationFailed
from app.models import Mistake, Subject, Tag, mistake_tag
from app.services.images import ImageService

Clock = Callable[[], datetime]


def _escape_like(text: str) -> str:
    """把 LIKE 通配符当普通字符：先转义反斜杠，再转义 % 和 _。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class MistakeService:
    """错题业务层：负责录入、编辑、删除、调级、筛选与统计。

    会话由调用方注入；时间统一从 `clock` 取，便于测试拨动；图片是否存在由
    `ImageService` 判断。业务失败抛 `ValidationFailed`/`NotFoundError`/
    `ConflictError`，由全局异常处理器转成统一信封。
    """

    def __init__(self, session: Session, clock: Clock, images: ImageService) -> None:
        self._session = session
        self._clock = clock
        self._images = images

    def create(
        self,
        *,
        content: str,
        subject_id: int,
        answer: str | None = None,
        error_reason: str | None = None,
        tags: list[str] | None = None,
        image_id: str | None = None,
        difficulty: str = "medium",
    ) -> Mistake:
        """录入一道错题，初始掌握程度为一级。

        参数：题干、学科 id、可选答案/错因/标签/图片/难度。
        返回：已提交的 ORM 错题对象。
        异常：学科或图片不存在时抛 `ValidationFailed`（422）。
        """
        if self._session.get(Subject, subject_id) is None:
            raise ValidationFailed.for_field("subject_id", "不存在", "学科")
        if image_id is not None and not self._images.exists(image_id):
            raise ValidationFailed.for_field("image_id", "不存在", "图片")
        now = self._clock()
        mistake = Mistake(
            content=content,
            subject_id=subject_id,
            answer=answer,
            error_reason=error_reason,
            tags=self._resolve_tags(tags or []),
            image_id=image_id,
            mastery_level=1,
            difficulty=difficulty,
            created_at=now,
            updated_at=now,
        )
        self._session.add(mistake)
        self._session.commit()
        return mistake

    def update(
        self,
        mistake_id: int,
        *,
        content: str,
        subject_id: int,
        answer: str | None = None,
        error_reason: str | None = None,
        tags: list[str] | None = None,
        image_id: str | None = None,
        difficulty: str = "medium",
    ) -> Mistake:
        """编辑错题：校验规则与录入一致；不改掌握程度，只刷新 updated_at。

        参数：错题 id、新的题干/学科及可选字段。
        返回：更新后的 ORM 对象。
        异常：错题、学科或图片不存在时分别抛 404/422。
        """
        mistake = self.get(mistake_id)
        if self._session.get(Subject, subject_id) is None:
            raise ValidationFailed.for_field("subject_id", "不存在", "学科")
        if image_id is not None and not self._images.exists(image_id):
            raise ValidationFailed.for_field("image_id", "不存在", "图片")
        mistake.content = content
        mistake.subject_id = subject_id
        mistake.answer = answer
        mistake.error_reason = error_reason
        mistake.tags = self._resolve_tags(tags or [])
        mistake.image_id = image_id
        mistake.difficulty = difficulty
        mistake.updated_at = self._clock()
        self._delete_orphan_tags()
        self._session.commit()
        return mistake

    def delete(self, mistake_id: int) -> None:
        """清理单道已掌握错题：低于四级抛 409，成功时同事务清理孤儿标签。"""
        mistake = self.get(mistake_id)
        if mistake.mastery_level < 4:
            level = mistake.mastery_level
            raise ConflictError(
                f"掌握程度达到四级后才能清理（当前：{level} 级）",
                {"mastery_level": level},
            )
        # mistake_tag 的 mistake_id 外键带 ON DELETE CASCADE，关联行自动清理；
        # 随后做可达性分析：失去全部引用的标签一并删除（research D16）
        self._session.delete(mistake)
        self._delete_orphan_tags()
        self._session.commit()

    def batch_delete(self, ids: list[int]) -> tuple[list[int], list[dict]]:
        """批量清理：只删四级及以上，低于四级的保留并回报原因。

        任一编号不存在时整批不执行（404）；一条都达不到四级时整批不执行（409）。
        返回 (按请求顺序删除的编号, 按请求顺序保留的明细)。
        """
        unique = list(dict.fromkeys(ids))
        found = {
            mistake.id: mistake
            for mistake in self._session.scalars(select(Mistake).where(Mistake.id.in_(unique)))
        }
        missing = [mistake_id for mistake_id in unique if mistake_id not in found]
        if missing:
            raise NotFoundError("错题不存在", {"ids": missing})

        deletable = [
            found[mistake_id] for mistake_id in unique if found[mistake_id].mastery_level >= 4
        ]
        skipped = [
            {
                "id": mistake_id,
                "mastery_level": found[mistake_id].mastery_level,
                "reason": "未达到四级",
            }
            for mistake_id in unique
            if found[mistake_id].mastery_level < 4
        ]
        if not deletable:
            raise ConflictError(
                f"选中的 {len(skipped)} 道错题都未达到四级，不能清理",
                {"skipped": skipped},
            )

        for mistake in deletable:
            self._session.delete(mistake)
        # 与单条删除同一事务：失去全部引用的标签一并清理（research D16）
        self._delete_orphan_tags()
        self._session.commit()
        return [mistake.id for mistake in deletable], skipped

    def set_mastery(self, mistake_id: int, level: int) -> Mistake:
        """设置掌握程度 1~5；跨过四级记 mastered_at，回落到四级以下清空。"""
        mistake = self.get(mistake_id)
        old_level = mistake.mastery_level
        if level != old_level:
            mistake.mastery_level = level
            if old_level < 4 <= level:
                mistake.mastered_at = self._clock()
            elif level < 4:
                mistake.mastered_at = None
            mistake.updated_at = self._clock()
            self._session.commit()
        return mistake

    def get(self, mistake_id: int) -> Mistake:
        """按编号取错题；不存在时抛 `NotFoundError`（404）。"""
        mistake = self._session.get(Mistake, mistake_id)
        if mistake is None:
            raise NotFoundError("错题不存在")
        return mistake

    def list_page(
        self,
        *,
        page: int,
        page_size: int,
        subject_id: int | None = None,
        tags: list[str] | None = None,
        mastery_min: int | None = None,
        mastery_max: int | None = None,
        q: str | None = None,
        difficulty: str | None = None,
    ) -> tuple[list[Mistake], int, int]:
        """筛选 + 分页，返回 (当前页, 筛选后总数, 不受筛选影响的总数)。

        各条件（学科、标签、掌握区间、难度、关键字）取交集；
        `mastery_min > mastery_max` 时自然得到空结果。
        """
        stmt = select(Mistake)
        if subject_id is not None:
            stmt = stmt.where(Mistake.subject_id == subject_id)
        for name in tags or []:
            stmt = stmt.where(Mistake.tags.any(Tag.name == name))
        if difficulty is not None:
            stmt = stmt.where(Mistake.difficulty == difficulty)
        if mastery_min is not None:
            stmt = stmt.where(Mistake.mastery_level >= mastery_min)
        if mastery_max is not None:
            stmt = stmt.where(Mistake.mastery_level <= mastery_max)
        keyword = (q or "").strip()
        if keyword:
            pattern = f"%{_escape_like(keyword)}%"
            stmt = stmt.where(
                or_(
                    Mistake.content.ilike(pattern, escape="\\"),
                    Mistake.answer.ilike(pattern, escape="\\"),
                    Mistake.error_reason.ilike(pattern, escape="\\"),
                )
            )
        overall_total = self._session.scalar(select(func.count()).select_from(Mistake)) or 0
        total = (
            self._session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
            or 0
        )
        items = self._session.scalars(
            stmt.order_by(Mistake.created_at.desc(), Mistake.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(items), total, overall_total

    def stats(self) -> dict:
        """全库统计：五级分布、已掌握（≥4 级）/待攻克，以及每个有题学科的同口径数字。

        统计只读、不受列表筛选影响；0 题学科不出现（没有可计内容，只制造噪声）。
        """
        level_rows = self._session.execute(
            select(Mistake.mastery_level, func.count()).group_by(Mistake.mastery_level)
        ).all()
        level_counts = {level: 0 for level in range(1, 6)}
        for level, count in level_rows:
            level_counts[level] = count
        total = sum(level_counts.values())

        subject_rows = self._session.execute(
            select(Subject.id, Subject.name, Mistake.mastery_level, func.count())
            .join(Mistake, Mistake.subject_id == Subject.id)
            .group_by(Subject.id, Subject.name, Mistake.mastery_level)
        ).all()
        subjects: dict[int, dict] = {}
        for subject_id, name, level, count in subject_rows:
            entry = subjects.setdefault(
                subject_id,
                {
                    "subject_id": subject_id,
                    "name": name,
                    "total": 0,
                    "mastered_count": 0,
                    "levels": dict.fromkeys(range(1, 6), 0),
                },
            )
            entry["levels"][level] = count
            entry["total"] += count
            if level >= 4:
                entry["mastered_count"] += count

        ordered = sorted(subjects.values(), key=lambda s: (-s["total"], s["subject_id"]))
        return {
            "total": total,
            "mastered_count": sum(level_counts[level] for level in (4, 5)),
            "unmastered_count": sum(level_counts[level] for level in (1, 2, 3)),
            "levels": [{"level": level, "count": level_counts[level]} for level in range(1, 6)],
            "subjects": [
                {
                    "subject_id": entry["subject_id"],
                    "name": entry["name"],
                    "total": entry["total"],
                    "mastered_count": entry["mastered_count"],
                    "levels": [
                        {"level": level, "count": count} for level, count in entry["levels"].items()
                    ],
                }
                for entry in ordered
            ],
        }

    def trend(
        self,
        period: str,
        *,
        subject_id: int | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> dict:
        """按日/周/月聚合错题趋势，返回连续时间桶的总量与新增量。

        参数：`period` 取 day/week/month；`subject_id` 为空表示全库；
        `start`/`end` 为空时按周期给默认窗口（日 14 天、周 12 周、月 6 个月）。
        返回：`{period,start,end,points}`，points 已补齐没有数据的时间桶。
        异常：起始日期晚于结束日期时抛 `ValidationFailed`（422）。
        """
        today = self._clock().date()
        end = end or today
        if start is None:
            start = self._default_start(period, end)
        if start > end:
            raise ValidationFailed.for_field("start", "不能晚于结束日期", "起始日期")
        if (end - start).days > 366:
            raise ValidationFailed.for_field("end", "时间跨度不能超过一年", "结束日期")

        first = self._bucket_start(period, start)
        last = self._bucket_start(period, end)
        next_after_last = self._next_bucket(period, last)
        query_start = datetime.combine(first, time.min, tzinfo=UTC)
        query_end = datetime.combine(next_after_last, time.min, tzinfo=UTC)

        base_stmt = (
            select(func.count()).select_from(Mistake).where(Mistake.created_at < query_start)
        )
        row_stmt = (
            select(func.date(Mistake.created_at).label("day"), func.count())
            .where(Mistake.created_at >= query_start, Mistake.created_at < query_end)
            .group_by("day")
        )
        if subject_id is not None:
            base_stmt = base_stmt.where(Mistake.subject_id == subject_id)
            row_stmt = row_stmt.where(Mistake.subject_id == subject_id)

        base_total = self._session.scalar(base_stmt) or 0
        day_counts = {
            date.fromisoformat(day): count for day, count in self._session.execute(row_stmt).all()
        }

        points: list[dict] = []
        running = base_total
        bucket = first
        while bucket <= last:
            bucket_end = self._next_bucket(period, bucket)
            new_count = sum(
                day_counts.get(bucket + timedelta(days=offset), 0)
                for offset in range((bucket_end - bucket).days)
            )
            running += new_count
            points.append(
                {
                    "date": bucket.isoformat(),
                    "label": self._bucket_label(period, bucket),
                    "total": running,
                    "new_count": new_count,
                }
            )
            bucket = bucket_end

        return {"period": period, "start": first, "end": last, "points": points}

    def _default_start(self, period: str, end: date) -> date:
        """按周期给默认窗口起点，保证返回的桶数适合直接画图。"""
        if period == "week":
            return end - timedelta(days=end.weekday()) - timedelta(weeks=11)
        if period == "month":
            return self._shift_month(end.replace(day=1), -5)
        return end - timedelta(days=13)

    def _bucket_start(self, period: str, value: date) -> date:
        """把日期对齐到时间桶起点：周从周一开始，月从 1 号开始。"""
        if period == "week":
            return value - timedelta(days=value.weekday())
        if period == "month":
            return value.replace(day=1)
        return value

    def _next_bucket(self, period: str, value: date) -> date:
        """返回当前时间桶之后的第一个桶起点。"""
        if period == "week":
            return value + timedelta(days=7)
        if period == "month":
            return self._shift_month(value, 1)
        return value + timedelta(days=1)

    def _bucket_label(self, period: str, value: date) -> str:
        """时间桶的横轴标签：日/周显示月-日，月显示年-月。"""
        return value.strftime("%Y-%m") if period == "month" else value.strftime("%m-%d")

    def _shift_month(self, value: date, months: int) -> date:
        """按月平移日期，返回目标月的 1 号（调用方只传月初日期）。"""
        index = value.year * 12 + (value.month - 1) + months
        year, month = divmod(index, 12)
        month += 1
        return date(year, month, 1)

    def _resolve_tags(self, names: list[str]) -> list[Tag]:
        """去掉首尾空白、去重、忽略空白项；已存在的标签复用，不存在的新建。"""
        cleaned = list(dict.fromkeys(n.strip() for n in names if n.strip()))
        return [self._get_or_create_tag(name) for name in cleaned]

    def _get_or_create_tag(self, name: str) -> Tag:
        """按名称复用已有标签，没有则新建一个尚未提交的标签对象。"""
        tag = self._session.scalar(select(Tag).where(Tag.name == name))
        return tag or Tag(name=name)

    def _delete_orphan_tags(self) -> None:
        """可达性清理：删除不再被任何错题引用的标签（research D16）。

        在删除错题或编辑换标签后调用，必须在 commit 之前（同事务）。
        """
        orphan_ids = self._session.scalars(
            select(Tag.id).where(~Tag.id.in_(select(mistake_tag.c.tag_id)))
        ).all()
        for tag_id in orphan_ids:
            tag = self._session.get(Tag, tag_id)
            if tag is not None:
                self._session.delete(tag)
