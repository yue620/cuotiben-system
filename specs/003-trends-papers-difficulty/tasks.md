# 任务清单

> 状态：全部实现完成（2026-12-09）。勾选表示代码、测试与验收均已完成。

## Phase 1：难度属性

- [x] T201 模型加 `difficulty`，默认 `medium`
- [x] T202 迁移 `0003` 兼容旧库；同步版本链与迁移测试
- [x] T203 创建/编辑接口接收难度，非法值 422
- [x] T204 列表支持难度筛选，可与学科、掌握程度组合
- [x] T205 录入/编辑表单、详情、列表接入难度
- [x] T206 "标签"文案改为"知识点标签"

## Phase 2：统计趋势

- [x] T211 `MistakeService.trend()` 按日聚合、周/月累加补零
- [x] T212 `GET /api/stats/trend` 与 Pydantic 契约
- [x] T213 种子数据扩展到 120 天并补难度分布
- [x] T214 `TrendChart.vue` SVG 折线、坐标轴、刻度、图例、hover
- [x] T215 统计页两张图与日/周/月切换
- [x] T216 390px 真实视口截图验收，修复横向溢出与首尾标签裁切

## Phase 3：手工组卷

- [x] T221 `Paper` / `PaperItem` 模型与迁移 `0004`
- [x] T222 `PaperService.create` 去重保序、校验存在、保存快照
- [x] T223 `PaperService.build_docx` 题号、答案分页、页眉、图片等比
- [x] T224 `POST/GET /api/papers` 与导出路由
- [x] T225 列表组卷模式、当前页全选、已选数量、与批量清理互斥
- [x] T226 试卷信息表单与提交后跳转试卷库
- [x] T227 试卷库历史列表与重新导出
- [x] T228 5 题导出 docx 实测：3 张图、答案在第 11 段、页眉正确

## Phase 4：注释与验收

- [x] T231 后端公共类/函数中文 docstring，AST 覆盖率 100%
- [x] T232 前端 API/format 导出函数 JSDoc，TS AST 覆盖率 100%
- [x] T233 后端全量 pytest、ruff check/format
- [x] T234 前端 typecheck、Vitest、build
- [x] T235 真实 `backend/data` 启动、迁移与趋势接口验证
- [x] T236 同步 PRD、架构、README、CLAUDE、PROGRESS 与 UI 问题文档
- [x] T237 清理临时日志，不推送 GitHub
