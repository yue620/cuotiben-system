from datetime import date, datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.models import Mistake

T = TypeVar("T")
Difficulty = Literal["easy", "medium", "hard"]
TrendPeriod = Literal["day", "week", "month"]


class Envelope(BaseModel, Generic[T]):
    """统一响应结构，code 与 HTTP 状态码相同。"""

    code: int
    message: str
    data: T | None = None


class ItemList(BaseModel, Generic[T]):
    """不分页的列表包装：只含 items 数组，供学科、标签等固定长度的资源使用。"""

    items: list[T]


class Page(BaseModel, Generic[T]):
    """分页结构：当前页数据、筛选后总数、页码与每页容量。"""

    items: list[T]
    total: int
    page: int
    page_size: int
    # 不受筛选影响的总数（仅错题列表响应设置，容量提醒用）
    overall_total: int | None = None


def ok(data: object = None) -> dict:
    """构造 200 成功信封，message 固定为 "ok"。"""
    return {"code": 200, "message": "ok", "data": data}


def created(data: object = None) -> dict:
    """构造 201 已创建信封，message 固定为 "created"，用于所有新增接口。"""
    return {"code": 201, "message": "created", "data": data}


class OcrOut(BaseModel):
    """一次文字识别的结果：status 取 ok/empty/failed，失败时 message 给用户可读原因。"""

    status: str
    text: str
    message: str | None = None


class UploadOut(BaseModel):
    """上传结果：图片编号与访问地址，外加随图片一起返回的 OCR 草稿。"""

    image_id: str
    image_url: str
    ocr: OcrOut


class MistakeCreate(BaseModel):
    """录入错题的请求体：题目必填，学科必须存在，其余字段可为空。

    `difficulty` 取 easy/medium/hard，缺省为 medium（界面显示“中”）。
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    content: str = Field(min_length=1)
    subject_id: int
    answer: str | None = None
    error_reason: str | None = None
    tags: list[str] = []
    image_id: str | None = None
    difficulty: Difficulty = "medium"


class SubjectBrief(BaseModel):
    """嵌在错题里的学科摘要：只含 id 与名称。"""

    id: int
    name: str


class MistakeOut(BaseModel):
    """错题对外输出：学科展开成摘要对象，标签按名称排序，图片给出可直接访问的地址。

    `difficulty` 固定输出 easy/medium/hard，前端负责映射为易/中/难。
    """

    id: int
    content: str
    answer: str | None
    error_reason: str | None
    subject: "SubjectBrief"
    tags: list[str]
    image_id: str | None
    image_url: str | None
    mastery_level: int
    difficulty: Difficulty
    mastered_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, mistake: "Mistake") -> "MistakeOut":
        """把 ORM 错题对象转成输出模型；标签排序保证同一道题每次输出顺序一致。"""
        return cls(
            id=mistake.id,
            content=mistake.content,
            answer=mistake.answer,
            error_reason=mistake.error_reason,
            subject=SubjectBrief(id=mistake.subject.id, name=mistake.subject.name),
            tags=sorted(t.name for t in mistake.tags),  # 按名称排序，输出顺序才确定
            image_id=mistake.image_id,
            image_url=f"/api/images/{mistake.image_id}" if mistake.image_id else None,
            mastery_level=mistake.mastery_level,
            difficulty=mistake.difficulty,
            mastered_at=mistake.mastered_at,
            created_at=mistake.created_at,
            updated_at=mistake.updated_at,
        )


class MasteryUpdate(BaseModel):
    """设置掌握程度的请求体：只接受 1~5 级，越界由参数校验拦下。"""

    level: int = Field(ge=1, le=5)


class BatchDeleteRequest(BaseModel):
    """批量清理：1~200 个正整数编号，重复编号在服务层去重。"""

    ids: list[Annotated[int, Field(ge=1)]] = Field(min_length=1, max_length=200)


class SkippedMistake(BaseModel):
    """批量清理里被保留的错题：带当前等级与保留原因，便于前端逐条说明。"""

    id: int
    mastery_level: int
    reason: str


class BatchDeleteOut(BaseModel):
    """批量清理结果：实际删除的编号与保留明细，两者按请求顺序排列。"""

    deleted_ids: list[int]
    skipped: list[SkippedMistake]


class MistakeUpdate(MistakeCreate):
    """编辑错题：字段与录入一致，校验规则相同。"""


class NameUpdate(BaseModel):
    """重命名学科/标签。空名与超长由服务层按资源给出中文提示（T033）。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str


class TagOut(BaseModel):
    """标签输出：带引用它的错题数，管理页据此提示删除影响。"""

    id: int
    name: str
    mistake_count: int


class SubjectCreate(BaseModel):
    """新建学科的请求体：名称 1~50 字，首尾空白自动去掉。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=50)


class LevelCount(BaseModel):
    """某一掌握等级的题数，level 取 1~5。"""

    level: int
    count: int


class SubjectStats(BaseModel):
    """单个学科的统计：总题数、已掌握数（≥4 级），以及五级分布明细。"""

    subject_id: int
    name: str
    total: int
    mastered_count: int
    levels: list[LevelCount]


class StatsOut(BaseModel):
    """全库统计：总数、已掌握/待攻克，以及全库与分学科的五级分布。"""

    total: int
    mastered_count: int
    unmastered_count: int
    levels: list[LevelCount]
    subjects: list[SubjectStats]


class SubjectOut(BaseModel):
    """学科输出：带该学科下的错题数，用于管理页与列表展示。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    mistake_count: int = 0


class TrendPoint(BaseModel):
    """趋势图的一个时间桶：日期、显示标签、累计总量与当期新增数。"""

    date: str
    label: str
    total: int
    new_count: int


class TrendOut(BaseModel):
    """错题趋势：period 为 day/week/month，points 连续且已补零，可直接画折线。"""

    period: TrendPeriod
    start: date
    end: date
    points: list[TrendPoint]


class PaperCreate(BaseModel):
    """手工组卷请求：标题必填，班级与日期可选，题目编号 1~100 道。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=100)
    class_name: str = Field(default="", max_length=50)
    exam_date: date | None = None
    mistake_ids: list[Annotated[int, Field(ge=1)]] = Field(min_length=1, max_length=100)


class PaperOut(BaseModel):
    """试卷历史记录：元信息与题目数，导出文件按 id 单独请求。"""

    id: int
    title: str
    class_name: str
    exam_date: date
    created_at: datetime
    question_count: int
