# Data Model: 统计信息与批量清理（迭代 3）

**结论：本迭代没有表结构变更，不需要数据库迁移。** 统计是运行时聚合的只读视图，批量删除复用既有 `mistake` / `mistake_tag` / `tag` 结构与既有事务规则。

## 1. 既有结构（不变）

```text
subject(id PK, name UNIQUE)
tag(id PK, name UNIQUE)
mistake(
  id PK,
  content TEXT NOT NULL,
  answer TEXT NULL,
  error_reason TEXT NULL,
  subject_id FK -> subject.id NOT NULL,
  image_id TEXT NULL,
  mastery_level INTEGER NOT NULL DEFAULT 1,   -- 一~五级
  mastered_at DATETIME NULL,                  -- 达四级记录（UTC），降级清空
  created_at DATETIME NOT NULL,
  updated_at DATETIME NOT NULL
)
mistake_tag(mistake_id FK CASCADE, tag_id FK, PRIMARY KEY(mistake_id, tag_id))
```

## 2. 统计视图（非持久化）

| 字段 | 类型 | 口径 |
| :--- | :--- | :--- |
| `total` | int | 全库错题数 |
| `mastered_count` | int | `mastery_level >= 4` 的题数 |
| `unmastered_count` | int | `mastery_level <= 3` 的题数 |
| `levels` | array[5] | 每级 `{level, count}`，固定输出 1~5，缺的等级 `count = 0` |
| `subjects` | array | 每个**有题**的学科：`{subject_id, name, total, mastered_count, levels[5]}` |

### 聚合规则

- 全库等级计数：`SELECT mastery_level, COUNT(*) FROM mistake GROUP BY mastery_level`，Python 补 0 到五档。
- 学科 × 等级计数：`SELECT subject_id, mastery_level, COUNT(*) FROM mistake GROUP BY subject_id, mastery_level`，按学科合并。
- 学科排序：`total` 降序，同题量按 `subject_id` 升序。
- 不变量（测试守卫）：
  - `sum(levels.count) == total`
  - `sum(subjects.total) == total`
  - `sum(subjects.mastered_count) == mastered_count`
  - `mastered_count + unmastered_count == total`

### 掌握率

`mastery_rate = mastered_count / total`，由前端计算并四舍五入为整数百分比；`total = 0` 时显示"—"。接口只返回计数，避免同一口径在两处计算不一致。

## 3. 批量删除的输入与输出（非持久化）

**输入**：`ids: int[]`，`1 ≤ 长度 ≤ 200`，元素为正整数；重复编号去重。

**分流规则**：

| 条件 | 处理 |
| :--- | :--- |
| 编号不存在 | 整批 404，不删除任何题 |
| `mastery_level >= 4` | 删除（`skipped` 不含） |
| `mastery_level <= 3` | 保留，进入 `skipped`，`reason = "未达到四级"` |
| 一条都不可删 | 409，不删除任何题，返回全部 `skipped` |

**输出**：

```json
{
  "deleted_ids": [1, 2, 3],
  "skipped": [{ "id": 4, "mastery_level": 2, "reason": "未达到四级" }]
}
```

**事务与级联**：删除后在同一事务内调用 `_delete_orphan_tags()`；`mistake_tag` 的 `mistake_id` 外键带 `ON DELETE CASCADE`，关联行自动清理；失败整体回滚。删除不删除原始图片文件（沿用迭代 2 的孤儿图片策略）。

## 4. 与既有规则的一致性

- "已掌握"与"可清理"是同一个阈值（四级），统计与删除不会互相矛盾。
- 统计不受列表筛选影响：接口不接受筛选参数。
- `mastered_at` 只影响详情展示，不参与统计口径。
