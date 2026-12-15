# Implementation Plan: 统计信息与批量清理（迭代 3，模块 3）

**Branch**: `feat/iteration-3` | **Date**: 2026-11-26 | **Spec**: [spec.md](spec.md)

## Summary

在迭代 2 的基础上增加两块能力，**不改表结构、不需要迁移**：

1. **统计**：新增只读接口 `GET /api/stats`，一次返回全库总数、一~五级分布、已掌握（≥4）/待攻克（<4）数量，以及每个有题学科的题量与等级分布。前端新增独立"统计"页（底部导航），提供全库概览、五级分布条与学科分布表，点学科可下钻；列表页顶部加一条精简概览，按学科筛选时额外显示该学科数字。
2. **批量清理**：新增 `POST /api/mistakes/batch-delete`，按等级分流——四级及以上删除，低于四级保留并回报原因；列表页进入批量模式后可勾选，底部条显示"已选 N 道 · 可清理 K 道"，二次确认后提交。

统计为实时 `GROUP BY` 聚合（百题量级，无需缓存）；批量删除复用 `MistakeService._delete_orphan_tags` 的标签可达性清理。全部实现按 TDD，先写失败测试。

## Technical Context

**Language/Version**: Python 3.12（后端）；TypeScript 5.9 + Vue 3（前端）
**Primary Dependencies**: 沿用 FastAPI、SQLAlchemy 2.0、Pydantic v2、Vue Router、Vitest；**不新增依赖**（统计条与图表用 CSS 实现，不引入图表库）
**Storage**: SQLite，沿用；**本迭代无表结构变更、无迁移**
**Testing**: pytest + TestClient；Vitest + Vue Test Utils + 假后端
**Target Platform**: 手机浏览器优先，兼容桌面
**Project Type**: Web 应用（`backend/` + `frontend/`）
**Performance Goals**: 统计接口在百题量级远低于 1 秒（两次聚合查询）；界面 1 秒内呈现（SC-002）
**Constraints**: 单机无账号；统计只读；批量删除沿用四级门槛与二次确认（宪法 V）；统一响应契约
**Scale/Scope**: 个人使用，容量目标 100 题以内、上限约 200；学科十几个，标签几十到上百

## Constitution Check

*GATE：已对照 `.specify/memory/constitution.md` v1.1.0。设计前通过；实现后复核。*

| 原则 | 结论 | 说明 |
| :--- | :--- | :--- |
| I 测试先行 | ✅ | 每个任务先写失败测试：统计的每个口径（含 0、边界等级、跨学科求和）、批量的每条分流与拒绝路径都有测试；先跑红再实现 |
| II 统一响应契约 | ✅ | 两个新接口都返回 `{code,message,data}`；空编号 422、不存在 404（整批不执行）、全不合格 409（带 skipped）、成功 200 |
| III 分层 | ✅ | 统计聚合与批量删除都放 `MistakeService`（构造函数注入 session/images/clock 不变），路由只解析参数与包响应；`services` 不 import fastapi |
| IV 面向对象 | ✅ | 复用既有 service 类，不新建 `Utils`、不提前抽接口；批量删除复用标签清理私有方法 |
| V 失败不阻断，数据不丢 | ✅ | 统计失败只影响概览条/统计页，不阻断列表；批量删除二次确认、低于四级保留并说明原因、失败保持数据与勾选不变；标签在同事务清理 |
| VI 范围纪律 | ✅ | 本次需求已先写入 PRD（F10/F11）与本规格，再写计划与任务；不含导出、按标签/时间统计、回收站、跨页全选、批量调级 |
| 约束：表结构变更必须版本化 | ✅ | 无表结构变更，故不需要迁移；统计是运行时聚合 |
| VII 移动端优先与可见反馈 | ✅ | 统计页 375px 可读；所有等待有加载态、失败有提示与重试；请求全部走 `api/client.ts` 封装 |

**复杂度偏离**：无。

## Project Structure

### Documentation (this feature)

```text
specs/002-stats-batch-delete/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/api.md
├── quickstart.md
├── tasks.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
backend/app/
├── api/mistakes.py      # 变更：新增 GET /api/stats（或独立 stats.py 路由）与 POST /api/mistakes/batch-delete
├── services/mistakes.py # 变更：stats()（聚合）、batch_delete()（等级分流 + 标签清理）
├── schemas.py           # 变更：LevelCount、SubjectStats、StatsOut、BatchDeleteRequest、BatchDeleteOut、SkippedMistake
└── errors.py            # 变更：FIELD_LABELS 增加 ids；补 list 长度类错误的中文提示
backend/tests/api/
├── test_stats.py        # 新增：统计口径与边界
└── test_batch_delete.py # 新增：批量删除分流与拒绝路径

frontend/src/
├── api/mistakes.ts      # 变更：getStats()、batchDeleteMistakes()
├── api/types.ts         # 变更：Stats、SubjectStats、BatchDeleteResult 类型
├── views/StatsView.vue  # 新增：统计页（概览、五级分布、学科分布、下钻）
├── views/MistakeListView.vue # 变更：概览条、批量模式、底部操作条
├── router.ts, App.vue   # 变更：新增 /stats 路由与"统计"导航项
├── style.css            # 变更：统计与批量模式样式
tests/
├── stats-view.test.ts   # 新增
├── mistake-list-view.test.ts # 变更：概览条、批量清理
├── api-functions.test.ts     # 变更：两个新接口封装
└── helpers/fake-backend.ts   # 不变（路由表按需扩展）
```

**Structure Decision**：沿用迭代 1/2 的前后端分离结构，不新增顶层目录，不新增依赖。

## Phase 1：统计后端

- `MistakeService.stats()`：两条聚合查询（全库按等级计数；学科 × 等级计数），Python 内合并成学科分布，按题量倒序、同学科按 id 升序。
- 响应结构见 `contracts/api.md`；`levels` 固定 5 项，缺的等级补 0。
- 无表结构变更。

## Phase 2：批量删除后端

- `MistakeService.batch_delete(ids)`：去重 → 查全量 → 缺失即 404（整批不执行）→ 按 `mastery_level >= 4` 分流 → 无可删则 409（带 skipped）→ 删除 → 同事务清孤儿标签 → 返回删除编号与保留明细。
- 请求体校验：1~200 项，元素为正整数。

## Phase 3：前端统计

- `StatsView`：概览四块（总题数、已掌握、待攻克、掌握率）、五级分布条、学科分布表（点行下钻显示该学科五级分布与"去复习"链接）、空状态、错误重试。
- 列表页概览条：全库数字 + "查看统计"；按学科筛选时追加该学科数字；统计失败只降级这一条。

## Phase 4：前端批量清理

- 列表页批量模式：勾选、底部条、二次确认、结果提示（删除数 + 保留原因）、数字同步刷新、筛选变化自动退出。
- 删除成功后就地移除条目并更新 `total`/`overall_total`，同时重新拉取概览。

## 风险与应对

| 风险 | 应对 |
| :--- | :--- |
| 统计口径写错导致学科求和 ≠ 总数（跨学科题漏计） | 测试断言 `sum(学科题量) == 总数`、`sum(五级数量) == 总数`；造多学科、多等级数据 |
| 统计接口拖慢列表页 | 概览条独立请求、失败不影响列表；接口只做两次聚合，不取明细 |
| 批量删除部分成功被误当整体成功 | 响应显式返回 `deleted_ids` 与 `skipped`（含等级与原因），前端逐条提示 |
| 批量删除把看不见的题误删 | 勾选只覆盖已加载卡片；筛选变化退出批量模式；二次确认写明数量 |
| 删除后标签残留 | 复用 `_delete_orphan_tags`，与单条删除同一事务路径，写测试断言 |
| 批量模式与卡片整张可点的点击层冲突 | 复选框放在链接层之外，测试验证勾选不跳转 |
