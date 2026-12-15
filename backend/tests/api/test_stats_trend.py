"""统计趋势：日/周/月连续时间桶、累计总量、新增量与筛选。"""

from datetime import UTC, datetime

import pytest

from app.models import Mistake


def _add(client, subject_id: int, content: str) -> int:
    resp = client.post("/api/mistakes", json={"content": content, "subject_id": subject_id})
    assert resp.status_code == 201
    return resp.json()["data"]["id"]


def _move(client, mistake_id: int, iso: str) -> None:
    """直接改库里的创建时间，模拟跨日/跨周的历史数据。"""
    when = datetime.fromisoformat(iso).replace(tzinfo=UTC)
    with client.app.state.session_factory() as session:
        mistake = session.get(Mistake, mistake_id)
        mistake.created_at = when
        session.commit()


def _trend(client, **params) -> dict:
    resp = client.get("/api/stats/trend", params=params)
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 200
    return body["data"]


def test_trend_day_returns_continuous_buckets_and_cumulative_total(client, math_id) -> None:
    old = _add(client, math_id, "旧的")
    today = _add(client, math_id, "今天的")
    _move(client, old, "2026-09-25T09:00:00")
    _move(client, today, "2026-10-03T09:00:00")

    data = _trend(client, period="day")

    assert data["period"] == "day"
    assert len(data["points"]) == 14
    assert data["points"][0]["date"] == "2026-09-20"
    assert data["points"][-1]["date"] == "2026-10-03"
    assert data["points"][-1]["total"] == 2
    assert data["points"][-1]["new_count"] == 1
    assert data["points"][5]["new_count"] == 1  # 09-25
    assert [p["total"] for p in data["points"]] == [0] * 5 + [1] * 8 + [2]
    assert sum(p["new_count"] for p in data["points"]) == 2


def test_trend_week_starts_on_monday_and_aggregates_new_counts(client, math_id) -> None:
    first = _add(client, math_id, "上周")
    second = _add(client, math_id, "本周")
    _move(client, first, "2026-09-22T09:00:00")  # 周二
    _move(client, second, "2026-10-01T09:00:00")  # 周四

    data = _trend(client, period="week")

    assert len(data["points"]) == 12
    assert data["points"][-1]["date"] == "2026-09-28"
    assert data["points"][-2]["date"] == "2026-09-21"
    assert data["points"][-2]["new_count"] == 1
    assert data["points"][-1]["new_count"] == 1
    assert data["points"][-1]["total"] == 2


def test_trend_month_returns_six_buckets_and_respects_subject(client, math_id) -> None:
    math_old = _add(client, math_id, "数学旧题")
    math_new = _add(client, math_id, "数学新题")
    chinese_id = next(
        item["id"]
        for item in client.get("/api/subjects").json()["data"]["items"]
        if item["name"] == "语文"
    )
    chinese = _add(client, chinese_id, "语文题")
    _move(client, math_old, "2026-07-01T09:00:00")
    _move(client, math_new, "2026-10-02T09:00:00")
    _move(client, chinese, "2026-08-01T09:00:00")

    data = _trend(client, period="month", subject_id=math_id)

    assert [p["label"] for p in data["points"]] == [
        "2026-05",
        "2026-06",
        "2026-07",
        "2026-08",
        "2026-09",
        "2026-10",
    ]
    assert data["points"][2]["new_count"] == 1
    assert data["points"][-1]["new_count"] == 1
    assert data["points"][-1]["total"] == 2


def test_trend_accepts_explicit_range_and_clamps_to_bucket(client, math_id) -> None:
    mistake_id = _add(client, math_id, "范围外")
    _move(client, mistake_id, "2026-09-01T09:00:00")

    data = _trend(client, period="day", start="2026-09-01", end="2026-09-03")

    assert [p["date"] for p in data["points"]] == [
        "2026-09-01",
        "2026-09-02",
        "2026-09-03",
    ]
    assert data["points"][0]["new_count"] == 1
    assert data["points"][-1]["total"] == 1


def test_trend_rejects_start_after_end(client) -> None:
    resp = client.get(
        "/api/stats/trend", params={"period": "day", "start": "2026-10-03", "end": "2026-09-01"}
    )

    assert resp.status_code == 422
    assert resp.json()["message"] == "起始日期不能晚于结束日期"


@pytest.mark.parametrize("period", ["year", "d"])
def test_trend_rejects_unknown_period(client, period) -> None:
    resp = client.get("/api/stats/trend", params={"period": period})

    assert resp.status_code == 422
    assert "统计周期" in resp.json()["message"]


def test_trend_empty_library_still_returns_zero_points(client) -> None:
    data = _trend(client, period="month")

    assert data["points"]
    assert all(point["total"] == 0 and point["new_count"] == 0 for point in data["points"])
