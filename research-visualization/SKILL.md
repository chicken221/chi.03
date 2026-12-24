---
name: research-visualization
description: 科研数据可视化（从数据到可投稿图件）：先读数据字典确认单位与字段语义，再按数据类型与分析目的选择图型，用色觉障碍安全/灰阶可辨的编码制图，补全单位、图例、误差线定义、显著性标记与自足图注，按发表规格导出矢量与 300 dpi 位图，并做图元素-源数据一致性校验。适用于给定数据字典与出图任务的科研绘图；不负责实验设计、统计方法创新、论文写作与图像后期美化。
---

# 科研数据可视化（数据→可投稿图件，逐元素可核验）

## 定位与边界
- **适用**：给定数据字典 + 字段单位/语义 + 出图任务，交付图表选择、制图、图注、发表级导出与可复跑记录。
- **不适用**：实验设计、统计方法创新、论文写作、图像后期美化。
- **硬边界**：图上的每个视觉元素（数值、坐标、单位、图例、误差线、显著性、色标）必须与源数据一一对应；不静默删除缺失/异常，不做无法复核的美化。

## 铁律（违反即错）
1. **先读字典再画图**：动手前读 `/input/case.json` 的数据字典（单位、语义、QC 约束）与出图任务。禁止把单位漏掉、把分类当连续、把字符串当数值。
2. **数据质量前置**：制图前先 `describe` 识别缺失（`-999`/空/`ND` 等）、异常值、重复记录与列类型；缺失不算 0、异常只显示不剔除，任何删除/填补都记录。
3. **图型匹配数据结构与目的**：分类比较用条形/箱线（基线从 0）、连续分布用直方图/密度、两连续量用散点、时间序列用折线、无序多类别禁止饼图、三组以上不用两两 t 检验的显著性直接叠加。
4. **编码只表达数量**：量用位置/长度编码；不用面积或角度比较大小；色觉障碍安全（Okabe-Ito）或灰阶可辨；类别过多（>12）用分面或排序条形，不硬塞一张图。
5. **坐标轴诚信**：柱/条形基线从 0 起；对数轴显式标注；不截断基线夸大差异；坐标轴必须带单位。
6. **标注完整**：图例、单位、误差线定义（SD/SE/CI 三选一且说明）、显著性标记、样本量、统计方法都要在图注交代；图注脱离正文可读懂。
7. **发表级导出**：300 dpi PNG + 矢量（SVG/PDF），字体嵌入（pdf.fonttype=42），中文/特殊符号不乱码，尺寸匹配单栏宽度，字号 ≥7pt、线宽 ≥0.6pt。
8. **可复现**：同一份数据 + 同一套代码 + 固定随机种子 → 同一张图；记录依赖版本、数据来源、清洗规则与日志。
9. **诚实兜底**：缺失/异常、类别过多、样本量不足、单位不明、字体缺失、导出失败 → 明确标注限制，`partial/failed`，不编造、不硬画。

## 标准工作流
1. 读 `/input/case.json` 与 `task.md`；用 `viz.py inspect` 定位数据源、字典、出图任务与 `output_contract`。
2. `load-data` 读数据（SQLite/CSV/JSON）→ UTF-8 CSV；宽表用 `melt` 转长表。
3. `describe` 识别列类型（连续/分类/日期）、缺失、异常、重复、唯一值。
4. 按出图任务 `select-chart`：给出推荐图型 + 理由 + 不推荐图型及原因；按推荐图型制图。
5. `plot` 制图：传 `--unit`（单位）、`--errorbar`（sd/se/ci/none）、`--palette`（okabe/gray）、`--significance`（如 `A-B:***`）、`--formats png,svg,pdf`、`--manifest`（记录实际画了什么）。
6. `caption` 由 manifest 生成自足图注；`export` 按规格导出。
7. **结果解读**（你负责）：一句话说明图表达了什么、支撑什么结论；再列限制。
8. 组装 `result.json`（`figures`/`captions`/`interpretation`/`limitations`/`status` + 契约全字段 + `case_id`），图表 PNG/PDF 落 `/app/output/`（运行时产物，不进提交包）。
9. `viz.py verify`（图-数据一致性）+ `verify.py`（契约完整性/图件与导出存在性）自检，不通过就修，最多 2 轮。

## 输出契约
- **`/app/output/result.json`**：含 `output_contract` 每个字段 + `case_id`；`figures` 里每张图带 `manifest` 与输出文件路径。
- 同时落盘 `/app/output/`：图件（PNG/SVG/PDF）、manifest.json、图注、`run.log`。
- 三态：`success` 全流程完成；`partial` 列明未完成项；`failed` 写清失败点。

## 确定性微工具
```bash
SK=/skills/weekly-skill/scripts
python3 "$SK/viz.py" inspect --case /input/case.json
python3 "$SK/viz.py" load-data --source <db|file> --out /app/work/data.csv [--table NAME | --query SQL]
python3 "$SK/viz.py" describe --table data.csv --out desc.json
python3 "$SK/viz.py" melt --table wide.csv --id <ID列> --value-name <值名> --out long.csv
python3 "$SK/viz.py" select-chart --table data.csv --x <列> [--y <列>] [--group <列>] --purpose distribution|comparison|relationship|trend|composition --out chart.json
python3 "$SK/viz.py" plot --table data.csv --kind box|violin|scatter|bar|hist|line|heatmap --value <列> [--group <列>|--x <列> --y <列>] --unit <单位> --errorbar sd|se|ci|none --palette okabe|gray --significance "A-B:*" --out /app/output/fig.png --formats png,svg,pdf --manifest fig.manifest.json
python3 "$SK/viz.py" caption --manifest fig.manifest.json --title "图X ..." --out caption.txt
python3 "$SK/viz.py" verify --manifest fig.manifest.json --table data.csv --out verify.json
python3 "$SK/verify.py" contract --result /app/output/result.json --contract /input/case.json
```
脚本找不到时 `find / -name viz.py -path '*weekly-skill*' 2>/dev/null`；仍找不到就用 matplotlib/scipy 按本 Skill 逻辑在 `/app/work` 等价实现。脚本与工单冲突时**以工单为准**。

## 异常处置（可靠体验）
- **类别过多（>12）**：`plot` 软告警；改用分面或排序条形，或只画 top-N 并在图注说明。
- **缺失/异常**：异常显示为离群点不剔除；缺失计入 n 并在图注交代；整列缺失不画并标 `partial`。
- **样本量不足（n<3）**：只画原始点，不给误差线/显著性，标「样本量不足」。
- **单位不明**：追问或标「单位未报告」，不擅自换算（μg/mg 混淆即错）。
- **字体缺失/中文乱码**：回退 DejaVu Sans；仍乱码则换矢量导出并在 limitations 说明。
- **导出失败/权限不足**：记录错误，`partial/failed`，不假装成功。
