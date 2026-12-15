from datetime import date, datetime

from sqlalchemy import Column, Date, ForeignKey, String, Table, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UtcDateTime


class Subject(Base):
    """学科：一道错题归属一个学科，名称全局唯一。"""

    __tablename__ = "subject"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)


mistake_tag = Table(
    "mistake_tag",
    Base.metadata,
    Column("mistake_id", ForeignKey("mistake.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tag.id"), primary_key=True),
)


class Tag(Base):
    """知识点标签：可被多道错题共享，名称全局唯一。"""

    __tablename__ = "tag"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)


class Mistake(Base):
    """错题：题干、答案、错因、学科、图片、五级掌握程度与难度。

    难度取 easy/medium/hard，默认 medium；掌握程度 1~5，达到四级时记录 mastered_at。
    """

    __tablename__ = "mistake"

    id: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    error_reason: Mapped[str | None] = mapped_column(Text)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id"))
    image_id: Mapped[str | None] = mapped_column(String(32))
    mastery_level: Mapped[int] = mapped_column(default=1, server_default="1")
    difficulty: Mapped[str] = mapped_column(String(10), default="medium", server_default="medium")
    mastered_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)

    subject: Mapped[Subject] = relationship()
    tags: Mapped[list[Tag]] = relationship(secondary=mistake_tag)


class Paper(Base):
    """手工组卷记录：标题、班级、考试日期与生成时间。

    题目内容保存在 `PaperItem` 快照里，不随原错题删除而丢失。
    """

    __tablename__ = "paper"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(100))
    class_name: Mapped[str] = mapped_column(String(50), default="", server_default="")
    exam_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)

    items: Mapped[list["PaperItem"]] = relationship(
        back_populates="paper",
        cascade="all, delete-orphan",
        order_by="PaperItem.position",
    )


class PaperItem(Base):
    """试卷中的一道题：生成时的题干、答案、图片编号与学科名快照。

    `position` 从 1 开始，决定导出时的题号顺序；同一试卷内不重复。
    """

    __tablename__ = "paper_item"
    __table_args__ = (UniqueConstraint("paper_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(ForeignKey("paper.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column()
    content: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    image_id: Mapped[str | None] = mapped_column(String(32))
    subject_name: Mapped[str] = mapped_column(String(50))

    paper: Mapped[Paper] = relationship(back_populates="items")
