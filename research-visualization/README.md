# research-visualization：使用与方法说明

面向科研数据的**可复现、可投稿**可视化 Skill。它把「数据读入 → 质量检查 → 图表选择 → 制图（编码/标注/配色）→ 图注生成 → 发表级导出 → 图-数据一致性校验」组织成先读字典、全程留痕、逐元素可核对的流水线。

## 1. 用途与适用条件
- **解决什么问题**：科研图常错在图表类型与数据结构不匹配、坐标轴截断基线、配色灰阶/色盲不可辨、单位与误差线定义缺失、导出分辨率不足或中文乱码、换机器重跑得到另一张图。本 Skill 把这些逐条固化成硬规则与确定性工具。
- **适用**：输入包含**数据字典 + 字段单位/语义 + 出图任务**的表格/SQLite 数据，要求交付可投稿图件与可复跑记录。
- **不适用**：实验设计、统计方法创新、论文写作、图像后期美化。

## 2. 调用方式
运行环境给定 `/input/case.json`（数据源、字典、出图任务、`output_contract`）与 `task.md`。按 `SKILL.md` 标准工作流执行；确定性微工具在 `scripts/`：

```bash
python3 scripts/viz.py load-data --source <db|file> --out data.csv [--table NAME | --query SQL]
python3 scripts/viz.py describe --table data.csv --out desc.json
python3 scripts/viz.py select-chart --table data.csv --x <列> --y <列> --purpose comparison --out chart.json
python3 scripts/viz.py plot --table data.csv --kind box --value <列> --group <列> --unit cm --errorbar se --palette okabe --significance "A-B:***" --out fig.png --formats png,svg,pdf --manifest fig.manifest.json
python3 scripts/viz.py caption --manifest fig.manifest.json --title "图X ..." --out caption.txt
python3 scripts/viz.py verify --manifest fig.manifest.json --table data.csv --out verify.json
```

## 3. 输入 / 输出
- **输入**：`/input/case.json`（数据源、数据字典、出图任务、`output_contract`）。
- **输出**（`/app/output/`）：`result.json`（契约全字段 + `case_id` + 解读）、图件（PNG/SVG/PDF）、`manifest.json`（记录实际画了什么）、图注、`run.log`。

## 4. 关键方法
1. **字典先行**：单位、字段类型、QC 约束来自数据字典，坐标轴与图注都带单位。
2. **数据质量前置**：缺失不算 0、异常显示为离群点、重复计数，任何处理都记录。
3. **图型匹配**：按数据类型（连续/分类/日期）× 目的（分布/比较/关系/趋势/构成）给出推荐图型与禁用图型。
4. **编码诚信**：量用位置/长度，色觉障碍安全（Okabe-Ito）或灰阶可辨，类别过多分面。
5. **标注完整**：图例、误差线定义、显著性标记、样本量、统计方法都进自足图注。
6. **发表级导出**：300 dpi PNG + SVG/PDF，字体嵌入（TrueType），字号/线宽下限。
7. **逐元素核验**：`manifest.json` 记录实际画的数值，`verify` 从源数据重算比对。

## 5. 依赖与版本
`numpy`、`scipy`、`pandas`、`matplotlib`（`scientific-python` 工具预装）；SQLite 用标准库 `sqlite3`。主题与配色在 `scripts/theme.py`，可独立复用。

## 6. 限制
- 只做数据支持的图；类别过多、样本不足、单位不明、字体缺失、导出失败时只标注限制，不做无依据处理。
- 脚本与工单冲突时以工单为准；脚本是复用工具，不是固定答案。

## 7. 失败处理与自查
- 三态：`success` / `partial`（写清未完成项）/ `failed`（写清失败点）。
- 自查命令（全 `pass` 才算通过）：
```bash
python3 scripts/viz.py verify --manifest fig.manifest.json --table data.csv --out verify.json
python3 scripts/verify.py contract --result result.json --contract /input/case.json
python3 scripts/verify.py figures --result result.json --data-dir /app/output
```

## 8. 最小调用示例
见 `examples/`：`positive/` 为三组数据的完整出图（图表选择→箱线图→图注→导出→校验），`negative/` 为异常反例（类别过多/单位不明/样本不足/缺失异常）。二者均**标记为示例**，不是正式考题结果。
