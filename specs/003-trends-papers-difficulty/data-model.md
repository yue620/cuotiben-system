# 数据模型变更

## mistake 新增字段

| 字段 | 类型 | 约束 | 说明 |
| :--- | :--- | :--- | :--- |
| `difficulty` | VARCHAR(10) | NOT NULL DEFAULT `medium` | `easy` / `medium` / `hard`，界面显示易/中/难 |

迁移 `0003` 使用 `ALTER TABLE mistake ADD COLUMN ... DEFAULT 'medium'`，存量行自动得到 `medium`。

## paper

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 试卷编号 |
| `title` | VARCHAR(100) | 试卷标题，非空 |
| `class_name` | VARCHAR(50) | 班级，可为空字符串 |
| `exam_date` | DATE | 考试日期；请求为空时取当天 |
| `created_at` | DATETIME | 生成时间（UTC） |

## paper_item

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `id` | INTEGER PK | 明细编号 |
| `paper_id` | FK -> paper.id | 级联删除 |
| `position` | INTEGER | 题号，从 1 开始；与 paper_id 唯一 |
| `content` | TEXT | 题干快照 |
| `answer` | TEXT NULL | 答案快照 |
| `image_id` | VARCHAR(32) NULL | 原图 id；导出时按需读取 |
| `subject_name` | VARCHAR(50) | 学科名快照 |

`paper_item` 与 `mistake` 之间没有外键：试卷是生成时的独立快照，原错题删除不影响导出。

## 版本链

`0001` 基线 → `0002` 掌握程度五级 → `0003` 难度 → `0004` 试卷表。
