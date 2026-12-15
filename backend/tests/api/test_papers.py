"""手工组卷：创建、历史列表、Word 导出与重启后持久化。"""

import io
import zipfile

from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app


def _add(client, subject_id: int, content: str, answer: str | None = None, image_id=None) -> int:
    payload = {"content": content, "subject_id": subject_id, "answer": answer}
    if image_id:
        payload["image_id"] = image_id
    resp = client.post("/api/mistakes", json=payload)
    assert resp.status_code == 201
    return resp.json()["data"]["id"]


def _create_paper(client, ids, title="期末错题练习卷", klass="2024 软件工程 1 班"):
    return client.post(
        "/api/papers",
        json={
            "title": title,
            "class_name": klass,
            "exam_date": "2026-12-20",
            "mistake_ids": ids,
        },
    )


def test_create_paper_and_export_docx_with_images_and_answer_page(client, math_id) -> None:
    buffer = io.BytesIO()
    Image.new("RGB", (400, 200), "white").save(buffer, format="PNG")
    image_id = client.post(
        "/api/uploads", files={"file": ("q.png", buffer.getvalue(), "image/png")}
    ).json()["data"]["image_id"]

    first = _add(client, math_id, "求 f(2)", "4", image_id)
    second = _add(client, math_id, "求导数", "2x")

    resp = _create_paper(client, [first, second])

    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["question_count"] == 2
    paper_id = data["id"]

    export = client.get(f"/api/papers/{paper_id}/export")
    assert export.status_code == 200
    assert export.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert "attachment" in export.headers["content-disposition"]

    with zipfile.ZipFile(io.BytesIO(export.content)) as package:
        document_xml = package.read("word/document.xml").decode("utf-8")
        header_xml = package.read("word/header1.xml").decode("utf-8")
        media = [name for name in package.namelist() if name.startswith("word/media/")]

    assert "期末错题练习卷" in document_xml
    assert "求 f(2)" in document_xml
    assert "求导数" in document_xml
    assert "参考答案" in document_xml
    assert 'w:type="page"' in document_xml
    assert "期末错题练习卷" in header_xml
    assert len(media) == 1


def test_paper_history_survives_restart_and_snapshots_question_content(
    client, settings, clock, math_id
) -> None:
    first = _add(client, math_id, "会被删除的题", "答案仍在")
    paper_id = _create_paper(client, [first], title="历史卷").json()["data"]["id"]

    # 原错题被清理后，试卷快照与导出仍然完整
    client.put(f"/api/mistakes/{first}/mastery", json={"level": 4})
    assert client.delete(f"/api/mistakes/{first}").status_code == 200

    with TestClient(create_app(settings, clock=clock)) as restarted:
        items = restarted.get("/api/papers").json()["data"]["items"]
        assert [(item["id"], item["title"], item["question_count"]) for item in items] == [
            (paper_id, "历史卷", 1)
        ]
        export = restarted.get(f"/api/papers/{paper_id}/export")
        assert export.status_code == 200
        with zipfile.ZipFile(io.BytesIO(export.content)) as package:
            document_xml = package.read("word/document.xml").decode("utf-8")
        assert "会被删除的题" in document_xml
        assert "答案仍在" in document_xml


def test_paper_keeps_selection_order_and_deduplicates(client, math_id) -> None:
    first = _add(client, math_id, "第一题")
    second = _add(client, math_id, "第二题")

    resp = _create_paper(client, [second, first, second])

    assert resp.status_code == 201
    assert resp.json()["data"]["question_count"] == 2
    export = client.get(f"/api/papers/{resp.json()['data']['id']}/export")
    with zipfile.ZipFile(io.BytesIO(export.content)) as package:
        document_xml = package.read("word/document.xml").decode("utf-8")
    assert document_xml.index("第二题") < document_xml.index("第一题")


def test_create_paper_with_unknown_mistake_returns_404(client, math_id) -> None:
    known = _add(client, math_id, "存在")

    resp = _create_paper(client, [known, 9999])

    assert resp.status_code == 404
    assert resp.json()["message"] == "错题不存在"
    assert resp.json()["data"] == {"ids": [9999]}


def test_create_paper_validates_title_and_question_ids(client, math_id) -> None:
    known = _add(client, math_id, "题")

    blank = _create_paper(client, [known], title="   ")
    assert blank.status_code == 422
    assert blank.json()["message"] == "试卷标题不能为空"

    empty = _create_paper(client, [])
    assert empty.status_code == 422
    assert empty.json()["message"] == "错题编号不能为空"

    too_many = _create_paper(client, list(range(1, 102)))
    assert too_many.status_code == 422
    assert too_many.json()["message"] == "错题编号超出范围"


def test_export_unknown_paper_returns_404(client) -> None:
    resp = client.get("/api/papers/9999/export")

    assert resp.status_code == 404
    assert resp.json()["message"] == "试卷不存在"
