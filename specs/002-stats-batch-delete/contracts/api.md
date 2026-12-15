# 接口契约：统计与批量清理（迭代 3）

所有接口沿用统一响应 `{"code","message","data"}`，`code` 等于 HTTP 状态码。下面只展示 `data`。

---

## GET /api/stats

全库统计，只读，**不接受任何筛选参数**（不受列表页筛选影响）。

### 成功 200

```json
{
  "code": 200,
  "message": "ok",
  "data": {
    "total": 12,
    "mastered_count": 7,
    "unmastered_count": 5,
    "levels": [
      { "level": 1, "count": 3 },
      { "level": 2, "count": 2 },
      { "level": 3, "count": 0 },
      { "level": 4, "count": 5 },
      { "level": 5, "count": 2 }
    ],
    "subjects": [
      {
        "subject_id": 2,
        "name": "数学",
        "total": 6,
        "mastered_count": 4,
        "levels": [
          { "level": 1, "count": 1 },
          { "level": 2, "count": 1 },
          { "level": 3, "count": 0 },
          { "level": 4, "count": 3 },
          { "level": 5, "count": 1 }
        ]
      },
      {
        "subject_id": 3,
        "name": "英语",
        "total": 6,
        "mastered_count": 3,
        "levels": [ … 同上五档 … ]
      }
    ]
  }
}
```

### 规则

- `levels` **固定 5 项**，按 `level` 从 1 到 5；没有题的等级 `count = 0`。
- `subjects` 只包含 `total > 0` 的学科，按 `total` 降序、同题量按 `subject_id` 升序。
- `mastered_count = count(mastery_level >= 4)`；`unmastered_count = total - mastered_count`。
- 不变量：`sum(levels.count) == total`；`sum(subjects.total) == total`；`sum(subjects.mastered_count) == mastered_count`。
- 空库：`total = 0`、五档全 0、`subjects = []`，仍返回 200。

### 错误

| code | 场景 |
| :--- | :--- |
| 500 | 未预期错误，通用提示，不泄漏细节 |

---

## POST /api/mistakes/batch-delete

一次清理多道错题。**只有掌握程度达到四级的会被删除，低于四级的保留并回报原因。**

### 请求

```json
{ "ids": [1, 2, 3, 4] }
```

- `ids` 必填，非空，最多 200 项，元素为正整数；重复编号只处理一次。
- 空白列表 `[]` → 422，字段 `ids`，`message = "错题编号列表不能为空"`。
- 超过 200 项 → 422，`message = "错题编号列表超出范围"`。
- 非整数、0 或负数 → 422，`message = "错题编号格式不正确"`。

### 成功 200（含部分保留）

```json
{
  "code": 200,
  "message": "ok",
  "data": {
    "deleted_ids": [1, 2, 3],
    "skipped": [
      { "id": 4, "mastery_level": 2, "reason": "未达到四级" }
    ]
  }
}
```

- `deleted_ids` 按请求中的顺序；`skipped` 同样按请求顺序。
- 删除后同一事务内清理失去全部引用的标签（与单条删除一致）。
- 请求 3 道四级、1 道二级 → `deleted_ids` 3 个、`skipped` 1 个，HTTP 200。
- 全部可删 → `skipped = []`。

### 错误

| code | 场景 | message / data |
| :--- | :--- | :--- |
| 404 | 任一编号不存在（整批不执行） | `"错题不存在"`，`data = {"ids": [缺失编号…]}` |
| 409 | 所有编号都低于四级（一条都不删） | `"选中的 2 道错题都未达到四级，不能清理"`，`data = {"skipped":[…]}` |
| 422 | `ids` 为空、超 200 项、元素非正整数 | 字段 `ids`，见上 |
| 400 | 请求体不是合法 JSON | `"请求格式不正确"` |
| 500 | 未预期错误 | 通用提示 |

### 与单条删除的关系

单条 `DELETE /api/mistakes/{id}` 规则不变：低于四级 409 并带当前等级。批量接口是它的多题版本，门槛一致，**只多出"部分保留"这一种结果**。
