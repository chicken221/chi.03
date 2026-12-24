# 正例 / 最小调用示例（示意，非正式考题）

`data.csv` 是**示意**三组数据（类 Iris），人为注入缺失（`-999`/空）、异常高值（`9.9`）与重复行，用来演示完整出图流程。

## 调用方式（示意）
```bash
S=../../scripts/viz.py
python3 $S load-data --source data.csv --out work_data.csv
python3 $S describe --table work_data.csv --out outputs/desc.json
python3 $S select-chart --table work_data.csv --x species --y sepal_length --purpose comparison --out outputs/chart.json
python3 $S plot --table work_data.csv --kind box --value sepal_length --group species --unit "cm" --errorbar se --significance "setosa-versicolor:***;versicolor-virginica:***" --out outputs/boxplot.png --formats png,svg,pdf --manifest outputs/boxplot.manifest.json
python3 $S caption --manifest outputs/boxplot.manifest.json --title "图1 三种物种花萼长度比较" --out outputs/caption.txt
python3 $S verify --manifest outputs/boxplot.manifest.json --table work_data.csv --out outputs/verify.json
```

## 示意输出（完整见 `outputs/`）
- `chart.json`：推荐箱线图/小提琴/条形（连续×分类比较），禁用饼图及理由。
- `boxplot.png/svg/pdf`：色觉障碍安全配色（蓝/橙/绿）、单位标注 `(cm)`、散点抖动叠加、`***` 显著性标记、离群点 9.9 单独显示。
- `boxplot.manifest.json`：记录各组 n/均值/中位数/sd/标准误/95%CI 等实际画的数值。
- `caption.txt`：自足图注（图题 + 数据源 + 总 n + 各组 n + 单位 + 误差线定义）。
- `verify.json`：图-数据一致性校验 `pass`。

> 本目录所有输入与输出均为**示意样例**，用于说明接口与流程，不代表正式案例；图表 PNG/SVG/PDF 是运行时产物，不进入提交包（提交只收文本文件）。
