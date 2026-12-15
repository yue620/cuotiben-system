# Tasks: 统计信息与批量清理（迭代 3，模块 3）

**Input**: [spec.md](spec.md)、[plan.md](plan.md)、[research.md](research.md)、[data-model.md](data-model.md)、[contracts/api.md](contracts/api.md)
**Tests**: 必须。宪法 I：每个任务先写失败的测试，亲眼看它因断言失败，再写最少的实现。

## 约定

- 格式：`- [ ] T### [P?] [US?] 描述（文件）`
- `[P]`：与同阶段其他任务改的文件不同，可并行。
- 后端命令（`backend/`）：`uv run pytest tests/api/<文件>::<用例> -q`；前端命令（`frontend/`）：`npx vitest run <文件>`
- 本迭代**无表结构变更、无迁移任务**。

## Phase 1：统计后端（US1）

**目标**：`GET /api/stats` 按全库口径返回总数、五级分布、已掌握/待攻克、学科分布。
**独立验收**：多学科、多等级数据下，五档之和与各学科之和都等于总数；空库返回全 0 与空数组。

- [x] T076 [US1] 统计空库：`total=0`、五档全 0、`subjects=[]`，HTTP 200 与完整信封（`tests/api/test_stats.py`）
- [x] T077 [US1] 全库等级计数：造 1~5 级各若干，`levels` 固定 5 项、`count` 精确，`sum == total`（`services/mistakes.py`、`api/mistakes.py`、`schemas.py`）
- [x] T078 [US1] 已掌握/待攻克口径：`mastered_count = ≥4 级`、`unmastered_count = ≤3 级`，两者之和等于总数
- [x] T079 [US1] 学科分布：每学科题量、已掌握、五档；`sum(subjects.total) == total`、`sum(subjects.mastered_count) == mastered_count`（跨学科题不漏计）
- [x] T080 [US1] 学科分布排序与 0 题学科：按题量降序、同题量按学科 id 升序；0 题学科不出现
- [x] T081 [US1] 统计不受筛选影响：带 `subject_id`/`tag` 等查询参数请求，结果与不带参数一致（接口不声明这些参数）

**检查点**：`curl http://127.0.0.1:8000/api/stats` 可读到完整统计。

## Phase 2：批量删除后端（US3）

**目标**：`POST /api/mistakes/batch-delete` 只删达四级，低于四级保留并回报原因。
**独立验收**：3 道四级 + 1 道二级 → 删 3、保留 1；全二级 → 409 且一条不删；含不存在编号 → 404 且一条不删。

- [x] T082 [US3] 成功删除：全部 ≥4 级 → `deleted_ids` 按请求顺序、`skipped=[]`、HTTP 200（`tests/api/test_batch_delete.py`）
- [x] T083 [US3] 分流：混合等级 → 只删 ≥4 级，`skipped` 含 `{id, mastery_level, reason:"未达到四级"}`，按请求顺序
- [x] T084 [US3] 全部低于四级 → 409，`message` 含数量、`data.skipped` 完整，一条都不删；单条删除的 409 规则不变
- [x] T085 [US3] 不存在编号 → 404 `"错题不存在"`、`data.ids` 列出缺失编号，整批不执行（变异检验：去掉缺失检查，测试必须失败）
- [x] T086 [US3] 请求校验：空数组、超过 200 项、0/负数/非整数 → 422；`errors.py` 补 `ids` 中文名与列表长度提示；重复编号只处理一次
- [x] T087 [US3] 删除后同事务清理孤儿标签；被删题不再出现在列表，其他题不受影响（`services/mistakes.py`、`api/mistakes.py`、`schemas.py`）

**检查点**：用接口造数据后批量删除，管理页不残留无引用标签。

## Phase 3：前端统计（US1、US2）

**目标**：独立统计页 + 列表页概览条。
**独立验收**：quickstart 故事 1、故事 2 全部通过。

- [x] T088 [P] [US1] `api.getStats` 与类型（`tests/api-functions.test.ts`、`api/mistakes.ts`、`api/types.ts`）
- [x] T089 [US1] `StatsView`：概览四块 + 五级分布条 + 学科分布表 + 空状态（`tests/stats-view.test.ts`）
- [x] T090 [US1] 学科下钻：点学科展开该学科五级分布与已掌握数，全库数字始终可见，再点收起
- [x] T091 [US1] 统计页加载态、失败提示与重试；掌握率四舍五入、0 题显示"—"
- [x] T092 [P] [US2] 列表页概览条：全库题数/已掌握/掌握率 + "查看统计"；按学科筛选时追加该学科数字；统计失败只降级这一条，不阻断列表（`tests/mistake-list-view.test.ts`）
- [x] T093 [P] [US1] 路由与导航：`/stats`、底部"统计"项；`style.css` 统计样式，375px 可用（`router.ts`、`App.vue`）

**检查点**：统计页在手机尺寸下数字与条形不溢出。

## Phase 4：前端批量清理（US3）

**目标**：列表页批量模式、勾选、二次确认、结果提示、数字同步。
**独立验收**：quickstart 故事 3 全部通过。

- [x] T094 [P] [US3] `api.batchDeleteMistakes` 与返回类型（`tests/api-functions.test.ts`）
- [x] T095 [US3] 批量模式：进入/退出、卡片复选框（不触发跳转）、底部"已选 N 道 · 可清理 K 道"
- [x] T096 [US3] 全部低于四级时按钮禁用并说明原因；取消确认不发请求；确认文案含数量与"不可撤销"（变异检验：去掉禁用判断，测试必须失败）
- [x] T097 [US3] 成功后移除被删条目、更新总数、提示保留项（编号/等级/原因）、重新拉取概览
- [x] T098 [US3] 失败时保留勾选与列表并提示；筛选变化自动退出批量模式、清空勾选
- [x] T099 [US3] 样式：批量模式卡片高亮、底部操作条在手机上不遮挡内容，符合 `docs/ui-design.md`
- [x] T103 [US1] **UI 修复（已完成）**：统计页学科行直接可读——`.subject-row` 重置按钮基线的白色文字与按钮字体，`.row-name`/`.row-rate` 显式设色；不点击即可读到学科名与掌握率（`style.css`、`tests/stats-view.test.ts`；分析与根因见 `docs/ui-issues.md` 问题 1）
- [x] T104 **UI 修复（已完成）**：导航空白——4 个多根视图包单根容器，`App.vue` 的 `Transition` 加显式 `:duration` 兜底；新增连续切换回归测试（`docs/ui-issues.md` 问题 2、各视图、`App.vue`、`tests/app.test.ts`）

**检查点**：故事 3 与单条删除的规则一致，没有绕过四级门槛的入口。

## Phase 5：文档与验收（负责人）

- [x] T100 更新 PRD（F10 统计、F11 批量清理）与迭代计划；architecture 接口表；PROGRESS/README/CLAUDE.md 状态
- [ ] T101 按 `quickstart.md` 在真实浏览器验收（手机与桌面各一遍），并额外确认：统计页不点开也能读到全部学科名与掌握率；在 6 条路由之间快速往返（每页 20 次）不再白屏；记录发现的问题并回到对应任务修
- [ ] T102 扫描密钥与个人信息 → 按主题拆提交 → 推送分支 → 合并 `main` → 打 `v0.3` 标签

## 依赖与顺序

- Phase 1、2 可并行；Phase 3 依赖 Phase 1 的接口；Phase 4 依赖 Phase 2 的接口与 Phase 3 的概览刷新。
- 前端两个故事可分别验收：统计页做完即可演示整体掌握情况，批量清理再补齐编辑能力。


