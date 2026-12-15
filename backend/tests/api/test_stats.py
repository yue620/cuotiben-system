"""T076–T081：GET /api/stats 的全库统计口径。"""

import pytest


def _subject_id(client, name: str) -> int:
    items = client.get("/api/subjects").json()["data"]["items"]
    return next(s["id"] for s in items if s["name"] == name)


def _add(client, subject_id: int, content: str, level: int | None = None) -> int:
    resp = client.post("/api/mistakes", json={"content": content, "subject_id": subject_id})
    assert resp.status_code == 201
    mistake_id = resp.json()["data"]["id"]
    if level is not None and level != 1:
        updated = client.put(f"/api/mistakes/{mistake_id}/mastery", json={"level": level})
        assert updated.status_code == 200
    return mistake_id


def _stats(client) -> dict:
    resp = client.get("/api/stats")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 200
    assert body["message"] == "ok"
    return body["data"]


def _levels_to_dict(levels: list[dict]) -> dict[int, int]:
    return {item["level"]: item["count"] for item in levels}


# T076：空库
def test_stats_of_empty_library_returns_zeros_and_no_subjects(client) -> None:
    data = _stats(client)

    assert data["total"] == 0
    assert data["mastered_count"] == 0
    assert data["unmastered_count"] == 0
    assert data["levels"] == [
        {"level": 1, "count": 0},
        {"level": 2, "count": 0},
        {"level": 3, "count": 0},
        {"level": 4, "count": 0},
        {"level": 5, "count": 0},
    ]
    assert data["subjects"] == []


# T077：全库五级分布固定五档、精确计数、求和等于总数
def test_stats_counts_each_mastery_level_with_five_fixed_buckets(client, math_id) -> None:
    for level, count in [(1, 3), (2, 2), (4, 2), (5, 1)]:
        for index in range(count):
            _add(client, math_id, f"题 {level}-{index}", level)

    data = _stats(client)

    assert data["total"] == 8
    assert [item["level"] for item in data["levels"]] == [1, 2, 3, 4, 5]
    assert _levels_to_dict(data["levels"]) == {1: 3, 2: 2, 3: 0, 4: 2, 5: 1}
    assert sum(item["count"] for item in data["levels"]) == data["total"]


# T078：已掌握 = 四级及以上，待攻克 = 三级及以下
def test_stats_splits_mastered_and_unmastered_at_level_four(client, math_id) -> None:
    for level in [1, 2, 3, 4, 4, 5]:
        _add(client, math_id, f"题 {level}", level)

    data = _stats(client)

    assert data["mastered_count"] == 3
    assert data["unmastered_count"] == 3
    assert data["mastered_count"] + data["unmastered_count"] == data["total"] == 6


# T079：学科分布与全库口径一致，跨学科题不漏计
def test_stats_breaks_down_by_subject_without_omitting_cross_subject_questions(client) -> None:
    chinese = _subject_id(client, "语文")
    math = _subject_id(client, "数学")
    english = _subject_id(client, "英语")

    _add(client, chinese, "语文 1", 1)
    _add(client, chinese, "语文 2", 4)
    _add(client, math, "数学 1", 2)
    _add(client, math, "数学 2", 4)
    _add(client, math, "数学 3", 5)
    _add(client, english, "英语 1", 3)

    data = _stats(client)

    assert data["total"] == 6
    assert sum(item["total"] for item in data["subjects"]) == data["total"]
    assert sum(item["mastered_count"] for item in data["subjects"]) == data["mastered_count"]
    for subject in data["subjects"]:
        assert sum(level["count"] for level in subject["levels"]) == subject["total"]

    by_name = {item["name"]: item for item in data["subjects"]}
    assert by_name["语文"]["total"] == 2
    assert by_name["语文"]["mastered_count"] == 1
    assert by_name["数学"]["total"] == 3
    assert by_name["数学"]["mastered_count"] == 2
    assert by_name["英语"]["total"] == 1
    assert by_name["英语"]["mastered_count"] == 0
    assert _levels_to_dict(by_name["数学"]["levels"]) == {1: 0, 2: 1, 3: 0, 4: 1, 5: 1}


# T080：只列有题的学科，按题量降序、同题量按学科 id 升序
def test_stats_lists_only_subjects_with_mistakes_sorted_by_total_then_id(client) -> None:
    # 默认学科 id 顺序：语文=1、数学=2、英语=3
    chinese = _subject_id(client, "语文")
    math = _subject_id(client, "数学")
    english = _subject_id(client, "英语")

    _add(client, chinese, "语文 1")
    _add(client, math, "数学 1")
    _add(client, math, "数学 2")
    _add(client, english, "英语 1")
    _add(client, english, "英语 2")

    data = _stats(client)

    assert [(item["name"], item["total"]) for item in data["subjects"]] == [
        ("数学", 2),
        ("英语", 2),
        ("语文", 1),
    ]
    assert all(item["total"] > 0 for item in data["subjects"])
    assert "物理" not in {item["name"] for item in data["subjects"]}


# T081：统计是全库口径，不受列表筛选参数影响
def test_stats_ignores_filter_query_parameters(client, math_id) -> None:
    chinese = _subject_id(client, "语文")
    _add(client, math_id, "数学题", 4)
    _add(client, chinese, "语文题", 1)

    plain = _stats(client)
    filtered = client.get(
        "/api/stats?subject_id=2&tag=函数&mastery_min=4&mastery_max=5&q=数学"
    ).json()["data"]

    assert filtered == plain
    assert plain["total"] == 2


@pytest.mark.parametrize("path", ["/api/stats/", "/api/stats?page=2"])
def test_stats_accepts_unknown_parameters_without_error(client, path) -> None:
    resp = client.get(path)

    assert resp.status_code == 200
    assert resp.json()["code"] == 200
