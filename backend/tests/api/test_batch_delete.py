"""T082–T087：POST /api/mistakes/batch-delete 的等级分流与拒绝路径。"""


def _add(client, subject_id: int, content: str, level: int = 1, tags=None) -> int:
    payload = {"content": content, "subject_id": subject_id}
    if tags:
        payload["tags"] = tags
    resp = client.post("/api/mistakes", json=payload)
    assert resp.status_code == 201
    mistake_id = resp.json()["data"]["id"]
    if level != 1:
        assert (
            client.put(f"/api/mistakes/{mistake_id}/mastery", json={"level": level}).status_code
            == 200
        )
    return mistake_id


def _ids(client) -> list[int]:
    return [
        m["id"]
        for m in client.get("/api/mistakes", params={"page_size": 100}).json()["data"]["items"]
    ]


def _batch(client, ids):
    return client.post("/api/mistakes/batch-delete", json={"ids": ids})


# T082：全部达四级 → 全部删除，skipped 为空
def test_batch_delete_removes_all_when_every_mistake_is_mastered(client, math_id) -> None:
    ids = [_add(client, math_id, "题一", 4), _add(client, math_id, "题二", 5)]

    resp = _batch(client, ids)

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 200
    assert body["message"] == "ok"
    assert body["data"] == {"deleted_ids": ids, "skipped": []}
    assert client.get("/api/mistakes").json()["data"]["total"] == 0
    assert client.get(f"/api/mistakes/{ids[0]}").status_code == 404


# T083：混合等级 → 只删 ≥4 级，低于四级的保留并逐条回报原因
def test_batch_delete_keeps_low_level_mistakes_and_reports_why(client, math_id) -> None:
    kept_id = _add(client, math_id, "二级题", 2)
    mastered_one = _add(client, math_id, "四级题", 4)
    kept_three = _add(client, math_id, "三级题", 3)
    mastered_two = _add(client, math_id, "五级题", 5)

    resp = _batch(client, [kept_id, mastered_one, kept_three, mastered_two])

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["deleted_ids"] == [mastered_one, mastered_two]
    assert data["skipped"] == [
        {"id": kept_id, "mastery_level": 2, "reason": "未达到四级"},
        {"id": kept_three, "mastery_level": 3, "reason": "未达到四级"},
    ]
    assert sorted(_ids(client)) == sorted([kept_id, kept_three])


# T084：全部低于四级 → 409，一条都不删
def test_batch_delete_rejects_whole_batch_when_nothing_is_mastered(client, math_id) -> None:
    first = _add(client, math_id, "一级题", 1)
    second = _add(client, math_id, "三级题", 3)

    resp = _batch(client, [first, second])

    assert resp.status_code == 409
    body = resp.json()
    assert body["code"] == 409
    assert body["message"] == "选中的 2 道错题都未达到四级，不能清理"
    assert body["data"] == {
        "skipped": [
            {"id": first, "mastery_level": 1, "reason": "未达到四级"},
            {"id": second, "mastery_level": 3, "reason": "未达到四级"},
        ]
    }
    assert sorted(_ids(client)) == sorted([first, second])


# T085：含不存在的编号 → 404，整批不执行
def test_batch_delete_with_unknown_id_deletes_nothing(client, math_id) -> None:
    mastered = _add(client, math_id, "四级题", 4)

    resp = _batch(client, [mastered, 9999])

    assert resp.status_code == 404
    body = resp.json()
    assert body["code"] == 404
    assert body["message"] == "错题不存在"
    assert body["data"] == {"ids": [9999]}
    assert _ids(client) == [mastered]


# T086：请求校验
def test_batch_delete_with_empty_ids_returns_422(client) -> None:
    resp = _batch(client, [])

    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == 422
    assert body["message"] == "错题编号列表不能为空"
    assert body["data"] == {"fields": [{"field": "ids", "message": "不能为空"}]}


def test_batch_delete_with_too_many_ids_returns_422(client) -> None:
    resp = _batch(client, list(range(1, 202)))

    assert resp.status_code == 422
    assert resp.json()["message"] == "错题编号列表超出范围"


def test_batch_delete_with_non_positive_id_returns_422(client) -> None:
    resp = _batch(client, [0])

    assert resp.status_code == 422
    assert resp.json()["message"] == "错题编号列表超出范围"


def test_batch_delete_with_non_integer_id_returns_422(client) -> None:
    resp = _batch(client, ["abc"])

    assert resp.status_code == 422
    assert resp.json()["message"] == "错题编号列表格式不正确"


def test_batch_delete_deduplicates_repeated_ids(client, math_id) -> None:
    mastered = _add(client, math_id, "四级题", 4)

    resp = _batch(client, [mastered, mastered, mastered])

    assert resp.status_code == 200
    assert resp.json()["data"] == {"deleted_ids": [mastered], "skipped": []}
    assert client.get("/api/mistakes").json()["data"]["total"] == 0


# T087：删除后同事务清理失去全部引用的标签，其他题与标签不受影响
def test_batch_delete_cleans_orphan_tags_and_keeps_other_mistakes(client, math_id) -> None:
    doomed = _add(client, math_id, "四级题", 4, tags=["函数", "易错"])
    keeper = _add(client, math_id, "三级题", 3, tags=["易错"])

    resp = _batch(client, [doomed])

    assert resp.status_code == 200
    tags = client.get("/api/tags").json()["data"]["items"]
    assert {(t["name"], t["mistake_count"]) for t in tags} == {("易错", 1)}

    kept = client.get(f"/api/mistakes/{keeper}").json()["data"]
    assert kept["tags"] == ["易错"]
    assert kept["content"] == "三级题"
    assert kept["mastery_level"] == 3
