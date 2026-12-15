# 接口契约

## GET /api/stats/trend

查询参数：

| 参数 | 类型 | 必填 | 说明 |
| :--- | :--- | :--- | :--- |
| `period` | `day` / `week` / `month` | 否 | 默认 `week` |
| `subject_id` | int | 否 | 只统计该学科；不存在返回空序列 |
| `start` / `end` | `YYYY-MM-DD` | 否 | 起止日期；start 晚于 end 返回 422 |

响应 `data`：

```json
{
  "period": "week",
  "start": "2026-09-21",
  "end": "2026-12-07",
  "points": [
    { "date": "2026-09-21", "label": "09-21", "total": 41, "new_count": 9 }
  ]
}
```

- `points` 连续补零。
- `total` 是该桶结束时的累计错题数；`new_count` 是该桶内新增数。
- 周桶从周一开始，标签为周一日期；月桶标签为 `YYYY-MM`。

## GET /api/mistakes?difficulty=...

`difficulty` 可选，值为 `easy|medium|hard`；非法值返回 422，`message` 为"难度格式不正确"。可与 `subject_id`、`tag`、`mastery_min`、`mastery_max`、`q` 组合。

## POST /api/papers

```json
{ "title": "错题试卷", "class_name": "软件2班", "exam_date": "2026-12-09", "mistake_ids": [3, 1] }
```

- 题目 1~100 道，后端去重并保持请求顺序。
- 不存在的题目整批不创建，返回 404，`data.ids` 列出缺失编号。
- 成功 201，返回试卷元信息与 `question_count`。

## GET /api/papers

返回 `{"items": [PaperOut]}`，按生成时间倒序。

## GET /api/papers/{id}/export

返回 `.docx` 附件，`Content-Disposition` 使用 RFC5987 中文文件名；不存在返回 404。文档结构：页眉试卷标题、题目区连续题号、分页后答案区连续题号、图片按原比例缩放。
