from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import MistakeServiceDep
from app.schemas import Envelope, StatsOut, TrendOut, TrendPeriod, ok

router = APIRouter(tags=["stats"])


@router.get("/api/stats", response_model=Envelope[StatsOut])
def get_stats(service: MistakeServiceDep) -> dict:
    """全库统计，只读；不接受筛选参数，列表页的筛选不影响统计口径。"""
    return ok(StatsOut.model_validate(service.stats()))


@router.get("/api/stats/trend", response_model=Envelope[TrendOut])
def get_trend(
    service: MistakeServiceDep,
    period: TrendPeriod = "week",
    subject_id: Annotated[int | None, Query(ge=1)] = None,
    start: Annotated[date | None, Query()] = None,
    end: Annotated[date | None, Query()] = None,
) -> dict:
    """按日/周/月返回错题总量与新增量两条序列；可按学科和日期范围缩小口径。"""
    data = service.trend(period, subject_id=subject_id, start=start, end=end)
    return ok(TrendOut.model_validate(data))
