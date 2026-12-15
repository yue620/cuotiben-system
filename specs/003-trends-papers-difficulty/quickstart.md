# 快速验收

## 后端

```bash
cd backend
uv sync
uv run python scripts/seed_demo.py
uv run python scripts/check_docstrings.py
uv run ruff check . && uv run ruff format --check .
uv run pytest -q
OCR_ENGINE=fake uv run uvicorn app.main:create_app --factory --port 8000
```

打开 `http://127.0.0.1:8000/api/stats/trend?period=month`，确认六个月都有 `new_count`，且不是一条平线。

## 前端

```bash
cd frontend
npm run typecheck
npm test
node scripts/check-jsdoc.mjs
npm run build
```

## 浏览器

1. 统计页：两张折线图有坐标轴、刻度、图例；切换日/周/月重新取数；鼠标悬停显示日期与数值；390px 宽度无横向裁切。
2. 错题列表：点"组卷"进入勾选模式，勾选两题显示"已选 2 道"，全选当前页生效；点"生成试卷"填写标题/班级/日期，提交后跳到试卷库并高亮"刚刚生成"。
3. 试卷库：点"下载 Word"，用 Word 打开，检查题号 1..N、答案单独成页、页眉标题、图片不变形。
4. 难度：录入页可选易/中/难；详情与列表显示难度；筛选下拉与学科、掌握程度组合后结果正确。
5. 注释：后端 100%（135 个公共定义），前端 100%（25 个导出函数）。

## 已知验收口径

- 移动端截图需用 CDP 的 390px 视口，Windows 上 Chrome `--window-size=390` 会被最小窗口宽度放大。
- 试卷导出使用浏览器下载，自动化测试只断言接口与 docx 字节，不模拟系统保存对话框。
