#!/usr/bin/env python3
"""科研绘图可复用主题与配色（research-visualization skill 资源）。

- OKABE_ITO：8 色色觉障碍友好（Okabe-Ito 2021）调色板，灰阶打印仍可辨明度。
- GRAY_RAMP：纯灰度可辨序列，用于必须灰阶可读的场合。
- DIVERGING：连续量使用感知均匀、色盲安全的 colormap（viridis / coolwarm）。
- apply_theme()：一次性套用发表级 matplotlib 主题（字号下限、线宽、网格、字体嵌入、
  矢量导出文本可编辑）。

字体说明：默认 DejaVu Sans（scientific-python 环境内置、含广泛 Unicode，中文回退）。
若目标期刊指定字体，调用处可传 font 参数覆盖；缺少字体时 matplotlib 自动回退，不崩。
"""
import matplotlib

# Okabe-Ito 色觉障碍安全配色（蓝/橙/绿/红/紫/青/黄/黑），黑白打印明度可辨
OKABE_ITO = [
    "#0072B2",  # blue
    "#E69F00",  # orange
    "#009E73",  # green
    "#D55E00",  # vermillion
    "#CC79A7",  # reddish purple
    "#56B4E9",  # sky blue
    "#F0E442",  # yellow
    "#000000",  # black
]

# 纯灰度可辨序列（深→浅）
GRAY_RAMP = ["#000000", "#3A3A3A", "#6F6F6F", "#A0A0A0", "#C8C8C8", "#E8E8E8"]

# 连续量感知均匀 colormap：viridis 色盲安全；coolwarm 用于正负对称（相关矩阵）
DIVERGING = "coolwarm"
SEQUENTIAL = "viridis"

# 最小可读下限（缩放至单栏后仍可读）
MIN_FONT_SIZE = 7.0
MIN_LINE_WIDTH = 0.6
MIN_MARKER_SIZE = 4.0


def apply_theme(font="DejaVu Sans", fontsize=9.0, dpi=300):
    """套用发表级主题。fontsize 为基准字号（坐标轴/图例按比例缩放）。"""
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": [font, "DejaVu Sans", "Arial", "Liberation Sans"],
        "font.size": max(fontsize, MIN_FONT_SIZE),
        "axes.labelsize": max(fontsize, MIN_FONT_SIZE),
        "axes.titlesize": max(fontsize + 1, MIN_FONT_SIZE),
        "xtick.labelsize": max(fontsize - 1, MIN_FONT_SIZE - 1),
        "ytick.labelsize": max(fontsize - 1, MIN_FONT_SIZE - 1),
        "legend.fontsize": max(fontsize - 1, MIN_FONT_SIZE - 1),
        "legend.frameon": False,
        "axes.linewidth": MIN_LINE_WIDTH,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "grid.linewidth": 0.4,
        "lines.linewidth": 1.4,
        "lines.markersize": max(MIN_MARKER_SIZE, 4.0),
        "xtick.direction": "out",
        "ytick.direction": "out",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": dpi,
        "savefig.dpi": dpi,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.06,
        # 字体嵌入（TrueType），保证 PDF 可移植
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        # SVG 文本保持可编辑（不转路径），下游可再编辑
        "svg.fonttype": "none",
    })
    return plt


def palette(n, style="okabe"):
    """返回 n 个颜色的列表（循环/取灰度）。style: okabe|gray|viridis。"""
    if style == "gray":
        base = GRAY_RAMP
    else:
        base = OKABE_ITO
    if n <= len(base):
        return base[:n]
    # 类别过多：提示用分面，颜色循环
    return [base[i % len(base)] for i in range(n)]


def set_palette(n, style="okabe"):
    """为当前 axes 循环器设置颜色；供 plot 脚本调用。"""
    import matplotlib.pyplot as plt
    cols = palette(n, style)
    import itertools
    cyc = itertools.cycle(cols)
    plt.gca().set_prop_cycle(color=cols)
    return cols
