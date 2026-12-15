# 界面问题分析与修复计划

> 日期：2026-12-09 ｜ 状态：**三个问题均已修复**，真实浏览器快速连点与 390px 视口截图已验收 ｜ 关联迭代 3（F10 统计）与迭代 4（趋势图）

## 问题 1（P1，必须修）：统计页"学科分布"看不到学科名称

### 现象

统计页的学科分布每一行只看得见色点、题数（如"39 道"）、"已掌握 8"，学科名称与掌握率（如"67%"）几乎与卡片底色融为一体，必须点开该行才能在下钻面板里读到学科名。手机尺寸下更明显。

### 复现步骤

1. 打开 `/stats`，错题分属多个学科。
2. 观察"学科分布"列表：色点之后本应是学科名的位置是空白的，行尾百分比也几乎不可见。
3. 点击该行，展开的明细里才出现"数学：共 6 道…"。

### 根因（已定位）

`frontend/src/style.css` 的全局按钮基线把文字设成白色，并且带一套按钮字体：

```css
button {
  color: #fff;
  font: 700 17px/1 var(--serif);
  letter-spacing: 0.14em;
  ...
}
```

统计页的学科行是一个 `<button class="subject-row">`（为了让整行可点、可键盘操作），而迭代 3 新加的 `.subject-row` 样式只覆盖了布局、背景、边框，**没有重置 `color` 与字体**。于是：

- `.row-name`（学科名）没有自己的颜色，继承按钮的 `#fff` → 在 `--sheet`（`#fffdf6`）上不可见；
- `.row-rate`（掌握率）同样继承白色，几乎不可见；
- `.row-count`、`.row-mastered` 显式用了 `var(--muted)`，所以还能看见。

另外 `letter-spacing: 0.14em` 与 `font: 700 17px/1 serif` 也会让学科名即使可见也显得像按钮文字，而不是表格内容。

### 影响

统计页最核心的信息（哪门学科有多少题）不可读，等于 F10 的"按学科分布"在视觉上失效；这也解释了用户"需要点击才能查看科目"的感受。

### 修复方案（待实施）

1. 在 `.subject-row` 上重置按钮基线：`color: var(--ink)`、`font: inherit`、`letter-spacing: normal`。
2. 给 `.row-name` 显式设置字体（衬线、15.5px、字距正常），给 `.row-rate` 显式设色（红色强调或墨色），不再依赖继承。
3. **不要**改全局 `button` 样式，避免影响保存、删除等其他按钮。
4. 色点只作辅助识别，学科名称必须与色点同排直接可读，展开只用于看五级明细（规格 FR-020）。

### 测试与验收

- 结构回归：`tests/stats-view.test.ts` 已有"学科行包含学科名"的断言，修复后继续通过；可补一条断言 `.row-name`、`.row-rate` 均存在且文本非空。
- 颜色与字距属于 CSS，jsdom 不计算样式表，单元测试无法捕获"白字白底"；这类回归**必须**在真实浏览器按 375px 与桌面各截图确认（quickstart 故事 1 第 5 步）。
- 验收标准：不点击任何一行，也能读出全部学科名与掌握率；展开后明细仍正常。

### 状态

✅ 已修复（2026-11-26）：`.subject-row` 上重置 `color: var(--ink)`、`font: inherit`、`letter-spacing: normal`；新增 `.subject-row .row-name`（墨色、衬线、正常字距）与 `.row-rate`（红色、数字对齐）的显式样式；全局 `button` 未改动。`tests/stats-view.test.ts` 增加"不展开也能读到学科名与掌握率"的结构守卫。已用 Chrome 无头模式对生产构建截图（1440×1300）复核：语文、数学、信息技术、物理四行的学科名、题量、"已掌握 N"与百分比均直接可读，无需点击。375px 真机宽度仍并入 T101。对应任务：T103（已完成）。

---

## 问题 2（P2，不强制本轮修）：切换底部导航偶发整页空白

### 现象

在"录入 / 错题本 / 统计 / 管理"之间点击切换，有时主内容区域整块空白，导航栏还在；刷新页面后恢复。发生不规律（"有时候"）。

### 代码证据

`frontend/src/App.vue` 用带 `out-in` 模式的过渡包裹路由视图：

```vue
<RouterView v-slot="{ Component }">
  <Transition name="page" mode="out-in">
    <component :is="Component" />
  </Transition>
</RouterView>
```

各视图模板的根节点数量：

| 视图 | 模板根节点 | 是否单根 |
| :--- | :--- | :--- |
| `UploadView.vue` | `<div>` | ✅ |
| `MistakeListView.vue` | `<div>` | ✅ |
| `StatsView.vue` | `<header>` + `<p>` + `<div>` + `<template>` | ❌ 多根（fragment） |
| `ManageView.vue` | `<header>` + `<p>` + `<div>` + `<template>` | ❌ 多根 |
| `MistakeDetailView.vue` | `<p>` + `<div>` + `<article>` | ❌ 多根 |
| `MistakeEditView.vue` | `<p>` + `<div>` + `<form>`… | ❌ 多根 |

### 根因判断（高置信，待浏览器复现确认）

Vue 的 `<Transition>` 只能对**单一元素根节点**做过渡；组件渲染成 fragment（多根）时会告警
`Component inside <Transition> renders non-element root node that cannot be animated`，过渡钩子挂不上。
`mode="out-in"` 的语义是"等旧页离场动画结束，再挂载新页"：一旦离场钩子（`after-leave` / `transitionend`）没有触发——例如连续快速点击、切到多根页面、动画被系统"减少动态效果"打断——新页面就不会挂载，主区域保持空白；刷新等于重新挂载，所以恢复。

这也解释了为什么只发生在"有时候"，以及为什么涉及统计/管理/详情/编辑时更容易出现：这 4 个页面都是多根模板。

### 影响

演示时可能突然白屏，属于体验级问题；不影响数据与接口。用户明确表示本轮**不强制修**。

### 建议的修复方案（未实施）

1. **首选**：给 4 个多根视图各包一层单根容器（`<div class="view">`），从根上消除 fragment 过渡告警；这是最稳且改动最小的方案。
2. 备选：去掉 `mode="out-in"`（改为默认同时过渡），或给 `Transition` 显式 `:duration` 兜底，避免依赖动画结束事件。
3. 兜底：在 `main.ts` 注册 `app.config.errorHandler` 与 `router.onError`，把异常显示为提示而不是静默白屏，便于以后定位。
4. 不建议只删过渡动画：会破坏 `docs/ui-design.md` 的"页面切换淡入上移"设计，且不解决多根告警。

### 验证方式（修复时）

- 浏览器控制台不再出现 `non-element root node` 告警。
- 在 6 条路由之间快速往返各 20 次（含从统计/管理/详情返回），主内容每次都能渲染。
- 打开系统"减少动态效果"后再重复一轮。

### 状态

✅ 已修复（2026-11-26）：

1. 4 个多根视图（`StatsView`、`ManageView`、`MistakeDetailView`、`MistakeEditView`）的模板各包了一层单根 `<div>`，从根上消除 fragment 过渡告警；
2. `App.vue` 的 `<Transition>` 增加显式 `:duration="180"`（与 `.page-*` 的 0.18s 对齐），即使离场 `transitionend` 没触发（快速连点、系统减少动画），也不会卡在空白——时间到就挂载新页面；
3. `tests/app.test.ts` 增加"在录入 → 统计 → 管理 → 错题本 → 录入之间连续切换，每一页都能渲染"的回归测试。

保留 `docs/ui-design.md` 的页面切换动画，未删除过渡。真实浏览器快速连点（每页 20 次往返）的确认并入 T101。对应任务：T104（已完成）。

## 问题 3（P1，已修）：趋势图在移动端横向溢出、首尾日期被裁切

### 现象

统计页新增两张 SVG 趋势图后，在 390px 视口里图表右侧超出卡片，只看到半张图；横轴最后一个日期（如 `12-07`）被裁掉一半。桌面 1440px 下两张图并排又过小，刻度文字难以阅读。

### 根因

1. SVG 的固有宽度（`viewBox` 720）参与了 flex/grid 的最小内容宽度计算，`.trend-chart` 未设 `min-width: 0`，父容器被撑到 720px，导致横向溢出。
2. 横轴 5 个刻度都用 `text-anchor="middle"`，最后一个标签以右边界为中心，天然有一半在画布外。
3. 两张图并排时每张只有约 340px，缩放后 12px 的刻度字只剩约 6px。

### 修复

1. 趋势图改为上下堆叠，每张占满卡片宽度；`.trend-grid`、`.trend-chart` 设 `min-width: 0`，`svg` 设 `max-width: 100%`。
2. 横轴首尾刻度分别用 `text-anchor="start"` / `"end"`，中间保持居中。
3. 640px 以下把 SVG 刻度与 tooltip 字号放大到 22 个用户单位，抵消等比缩放。
4. 用 Chrome DevTools Protocol 的 `Emulation.setDeviceMetricsOverride` 以真实 390×1000 视口截图验收（Windows 的 `--window-size=390` 会被 Chrome 最小窗口宽度放大，不能作为移动端依据）。

### 验收

- 390px 截图：卡片左右边距完整，`09-21` 与 `12-07` 都完整可见，两张图刻度可读。
- 1440px 截图：两张图上下排列，坐标轴、刻度、图例、hover 提示正常。

## 优先级结论

| 问题 | 优先级 | 本轮处理 |
| :--- | :--- | :--- |
| 统计页学科名称不可见 | P1 | ✅ 已修复（T103） |
| 导航空白 | P2 | ✅ 已修复（T104：单根容器 + 显式 duration） |
| 趋势图移动端横向溢出 | P1 | ✅ 已修复（T216） |
