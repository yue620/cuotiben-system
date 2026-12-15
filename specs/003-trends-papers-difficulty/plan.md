# 实现计划：趋势、手工组卷、难度与注释

## 1. 技术方案

- **趋势聚合**：在 `MistakeService.trend()` 内用 `func.date(created_at)` 按日分组，只把聚合行读入内存，再累加到周/月桶并补零；不把全表拉进 Python。默认窗口日 14 天、周 12 周、月 6 个月，周从周一开始。
- **趋势图**：新增 `TrendChart.vue`，`viewBox` 手写 SVG，用坐标映射生成折线、圆点、刻度和 hover 提示；两张图共用一份 `points`，分别取 `total` 与 `new_count`。
- **组卷**：新增 `Paper` / `PaperItem` 表，创建时把题干、答案、图片 id、学科名写入快照；导出用 `python-docx`，图片按原始宽高比缩放到最大 14×11cm。
- **难度**：`Mistake.difficulty` 用字符串枚举存储，Pydantic 用 `Literal` 校验；迁移 `0003` 给旧表加列并默认 `medium`，`0004` 建试卷表。
- **注释**：AST 检查脚本只统计公共定义；前端用 TypeScript AST 检查导出函数。

## 2. 涉及文件

后端：

- `app/models.py`、`app/schemas.py`、`app/db_version.py`
- `app/services/mistakes.py`、`app/services/papers.py`
- `app/api/mistakes.py`、`app/api/stats.py`、`app/api/papers.py`、`app/api/deps.py`、`app/main.py`
- `scripts/seed_demo.py`、`scripts/check_docstrings.py`
- `tests/api/test_stats_trend.py`、`test_papers.py`、难度筛选与编辑测试

前端：

- `api/types.ts`、`api/mistakes.ts`、`api/client.ts`
- `components/TrendChart.vue`、`views/StatsView.vue`
- `views/MistakeListView.vue`、`views/PapersView.vue`、`router.ts`
- `format.ts`、`filters.ts`、`components/FilterBar.vue`、录入/编辑/详情页
- `style.css`、`scripts/check-jsdoc.mjs` 与对应 Vitest 测试

## 3. 关键决策

- 趋势接口不新增缓存表，保持"运行时聚合、无额外状态"。
- 试卷保存快照而不是引用原题，保证历史试卷不因清理错题而失效。
- 组卷入口放在错题列表而不是新增第 5 个主导航，避免破坏既有 4 项导航契约。
- 试卷导出用浏览器直链，不经过 `request()` 的 JSON 信封解析。
- 难度筛选继续沿用列表查询参数，不新增独立接口。

## 4. 风险与回滚

- `PaperCreate.mistake_ids` 的 `max_length=100` 会在 Pydantic 层先拦截，提示为"错题编号超出范围"，前端同样限制最多 100。
- 旧库迁移只加列不重建，失败时启动会直接报错，需先备份 `backend/data/mistakes.db`。
- SVG 图在移动端可能因最小宽度溢出，已在 `.trend-chart` 设置 `min-width: 0` 并用 390px 真实视口截图验证。
