# 结果字段与图件格式（FORMAT）

本文件是 `SKILL.md` 的补充，规定 `result.json` 字段约定、图件要素清单与一个最小示例。所有示例均为**示意**，不冒充正式案例结果。

## 1. 输出字段约定

`result.json` 必须原样保留 `output_contract` 全部字段 + `case_id`。常见字段映射：

| 契约字段 | 填充来源 |
| --- | --- |
| `case_id` | case.json 的 case_id |
| `figures` | 每张图的 `{kind, source, manifest, outputs:[png,svg,pdf], unit, errorbar}` |
| `captions` | `caption` 生成的自足图注（图题 + 数据源 + n + 单位 + 误差线定义 + 统计方法） |
| `interpretation` | 一句话说明图表达了什么、支撑什么结论 |
| `limitations` | 缺失/异常/类别过多/单位不明/假设不成立/导出失败等清单 |
| `status` | `success / partial / failed` |
| `notes` | 来源定位与变更记录 |

## 2. 图件要素清单（评分核对点）

每张图必须可逐元素与源数据核对：

- [ ] **坐标轴标目与单位**：`y=sepal_length (cm)`，单位来自数据字典
- [ ] **刻度与基线**：柱/条形基线从 0 起；对数轴显式标注；不无故截断基线
- [ ] **图例与系列对应**：系列名、颜色、顺序与数据一致
- [ ] **误差线定义**：显式说明 SD / SE / 95% CI（禁混用、禁不说明）
- [ ] **显著性标记**：标在对应两组之上，标记含义（* 等）在图注交代
- [ ] **色标范围**：热图 colorbar 标范围与含义（如 Pearson r，-1~1）
- [ ] **样本量**：图注交代总 n 与各组 n
- [ ] **图注自足**：脱离正文可读懂
- [ ] **导出规格**：300 dpi PNG + 矢量（SVG/PDF），字体嵌入，尺寸匹配栏宽

## 3. 最小结果示例（示意）
```json
{
  "case_id": "example-positive-001",
  "figures": [{
    "kind": "box",
    "source": "data.csv",
    "manifest": "outputs/boxplot.manifest.json",
    "outputs": ["outputs/boxplot.png", "outputs/boxplot.svg", "outputs/boxplot.pdf"],
    "unit": "cm",
    "errorbar": "se"
  }],
  "captions": ["图1 三种物种花萼长度比较。图型：box。数据源：data.csv，样本量 n=150。单位：cm。各组 n：setosa=49，versicolor=50，virginica=50。误差线表示标准误（SE）。"],
  "interpretation": "花萼长度三组间存在明显差异，中位数随物种递增；setosa 组存在 1 个离群点（9.9 cm）已显示未剔除。",
  "limitations": ["setosa 组 1 条缺失（-999）与 1 个异常高值已标记，未插补/未剔除", "1 条重复记录已识别"],
  "status": "success"
}
```
