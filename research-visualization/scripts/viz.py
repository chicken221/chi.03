#!/usr/bin/env python3
"""科研可视化确定性微工具（research-visualization skill）。

定位：把「数据读入 → 质量检查 → 图表选择 → 制图（编码/标注/配色）→ 图注生成 →
发表级导出 → 图-数据一致性校验」做成确定性函数。Agent 负责读数据字典（单位、语义）、
按工单编排、写结果解读；本脚本负责可复算的机械步骤。

依赖：numpy、pandas、matplotlib、scipy（scientific-python 预装）；SQLite 用标准库 sqlite3。
约定：中间数据统一 UTF-8 CSV；每张图同时落一份 manifest.json（记录实际画了什么），
供 verify 逐元素核对与 caption 生成图注。

用法：
  python3 viz.py inspect        --case CASE.json
  python3 viz.py load-data      --source DB|FILE --out data.csv [--table NAME | --query SQL]
  python3 viz.py describe       --table data.csv --out desc.json
  python3 viz.py melt           --table wide.csv --id IDCOL --value-name NAME --out long.csv
  python3 viz.py select-chart   --table data.csv --x COL [--y COL] [--group COL] --purpose P --out chart.json
  python3 viz.py plot           --table data.csv --kind KIND --value COL [--group COL|--x COL|--y COL]
                                [--unit U] [--errorbar sd|se|ci|none] [--palette okabe|gray]
                                [--significance "A-B:*"] --out OUT.png [--formats png,svg,pdf] [--manifest M.json]
  python3 viz.py caption        --manifest M.json [--title T] --out caption.txt
  python3 viz.py export         --fig FIG.png --outdir DIR --formats png,svg,pdf --dpi 300
  python3 viz.py verify         --manifest M.json --table data.csv --out verify.json

退出码：0=成功；2=输入/依赖错误。硬伤拦截、疑似问题输出软告警。
"""
import argparse
import csv
import json
import os
import sqlite3
import sys

import numpy as np

try:
    import scipy.stats as st
except ImportError:  # pragma: no cover
    st = None


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------

def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
        print(f"无法解析 JSON: {path}（{e}）", file=sys.stderr)
        sys.exit(2)


def dump_json(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=_jd)
    return path


def _jd(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def read_csv(path):
    with open(path, "r", encoding="utf-8") as f:
        rows = [r for r in csv.reader(f)]
    if not rows:
        return [], []
    return [str(h).strip() for h in rows[0]], rows[1:]


def _is_missing(v):
    s = str(v).strip()
    if s == "":
        return True
    return s.lower() in {"na", "nan", "null", "none", "n/a", "nd", "n.d.", "-999", "-9999", "9999", "<lod", "bld"}


def _col_index(headers, col):
    if col in headers:
        return headers.index(col)
    try:
        i = int(col)
        return i if 0 <= i < len(headers) else -1
    except ValueError:
        return -1


def _get_col(headers, rows, col):
    ci = _col_index(headers, col)
    if ci < 0:
        print(f"列不存在: {col}（可用：{', '.join(headers)}）", file=sys.stderr)
        sys.exit(2)
    return [r[ci] if ci < len(r) else "" for r in rows]


def to_numbers(values):
    out = np.full(len(values), np.nan)
    for i, v in enumerate(values):
        s = str(v).strip()
        if _is_missing(s):
            continue
        try:
            out[i] = float(s.replace(",", ""))
        except ValueError:
            continue
    return out


def _require_scipy():
    if st is None:
        print("需要 scipy（scientific-python 预装）", file=sys.stderr)
        sys.exit(2)
    return st


# ---------------------------------------------------------------------------
# 子命令：inspect / load-data / describe / melt
# ---------------------------------------------------------------------------

def cmd_inspect(case):
    obj = load_json(case)
    print(json.dumps(_flatten(obj), ensure_ascii=False, indent=2))


def _flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}{k}"
            if isinstance(v, (dict, list)):
                out[key] = _flatten(v, key + ".")
            else:
                s = str(v)
                out[key] = s[:120] + ("..." if len(s) > 120 else "")
    elif isinstance(obj, list):
        out[f"{prefix}[list]"] = f"len={len(obj)}" + (f" item0={_flatten(obj[0], prefix+'[0].') if obj else ''}")
    return out


def cmd_load_data(source, outfile, table=None, query=None):
    ext = os.path.splitext(source)[1].lower()
    if ext in (".sqlite", ".db", ".sqlite3", ".db3"):
        con = sqlite3.connect(source)
        try:
            if query:
                cur = con.execute(query)
            elif table:
                cur = con.execute(f'SELECT * FROM "{table}"')
            else:
                tabs = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
                if not tabs:
                    print("数据库无可用表", file=sys.stderr); sys.exit(2)
                cur = con.execute(f'SELECT * FROM "{tabs[0]}"')
            headers = [d[0] for d in cur.description]
            rows = [[("" if v is None else v) for v in r] for r in cur.fetchall()]
        finally:
            con.close()
    elif ext == ".json":
        obj = load_json(source)
        if isinstance(obj, list):
            headers = []
            for r in obj:
                for k in r:
                    if k not in headers:
                        headers.append(k)
            rows = [[r.get(h, "") for h in headers] for r in obj]
        elif isinstance(obj, dict) and "columns" in obj and "rows" in obj:
            headers = list(obj["columns"]); rows = [list(r) for r in obj["rows"]]
        else:
            print("不支持的 JSON 表格结构", file=sys.stderr); sys.exit(2)
    else:
        headers, rows = read_csv(source)
    with open(outfile, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow([str(h) for h in headers])
        w.writerows([[("" if v is None else str(v)) for v in r] for r in rows])
    print(json.dumps({"data": outfile, "rows": len(rows), "columns": len(headers),
                      "headers": headers}, ensure_ascii=False, indent=2))


def _col_type(headers, rows, ci):
    vals = [r[ci] if ci < len(r) else "" for r in rows]
    nums = to_numbers(vals)
    n = int(np.sum(~np.isnan(nums)))
    # 尝试解析日期时间
    import re
    dt_like = 0
    for v in vals[:50]:
        s = str(v).strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}", s) or re.match(r"^\d{2}/\d{2}/\d{4}", s):
            dt_like += 1
    if dt_like >= max(1, min(10, len(vals) // 3)):
        return "datetime"
    # 数值比例高 → continuous；唯一值少 → categorical
    n_nonmissing = sum(1 for v in vals if not _is_missing(v))
    uniq = len(set(str(v).strip() for v in vals if not _is_missing(v)))
    if n_nonmissing and n / max(1, n_nonmissing) >= 0.9:
        return "continuous"
    if n_nonmissing and uniq <= max(12, int(0.1 * n_nonmissing) + 1):
        return "categorical"
    return "continuous" if n / max(1, n_nonmissing) >= 0.5 else "categorical"


def cmd_describe(table, outfile):
    headers, rows = read_csv(table)
    cols = []
    for ci, h in enumerate(headers):
        vals = [r[ci] if ci < len(r) else "" for r in rows]
        nums = to_numbers(vals)
        clean = nums[~np.isnan(nums)]
        cols.append({
            "column": h, "type": _col_type(headers, rows, ci),
            "n": int(len(clean)), "n_missing": int(np.sum(np.isnan(nums))),
            "n_unique": len(set(str(v).strip() for v in vals if not _is_missing(v))),
            "min": float(np.min(clean)) if len(clean) else None,
            "max": float(np.max(clean)) if len(clean) else None,
            "mean": float(np.mean(clean)) if len(clean) else None,
            "sd": float(np.std(clean, ddof=1)) if len(clean) > 1 else None,
        })
    dump_json({"table": os.path.basename(table), "rows": len(rows), "columns": cols}, outfile)
    print(json.dumps({"describe": outfile, "columns": len(cols)}, ensure_ascii=False, indent=2))


def cmd_melt(table, idcol, value_name, outfile):
    headers, rows = read_csv(table)
    id_idx = _col_index(headers, idcol)
    if id_idx < 0:
        print(f"id 列不存在: {idcol}", file=sys.stderr); sys.exit(2)
    value_cols = [h for h in headers if h != idcol]
    out = [[idcol, "variable", value_name]]
    for r in rows:
        rid = r[id_idx] if id_idx < len(r) else ""
        for ci, h in enumerate(headers):
            if h == idcol:
                continue
            v = r[ci] if ci < len(r) else ""
            out.append([rid, h, v])
    with open(outfile, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(out)
    print(json.dumps({"melt": outfile, "value_columns": value_cols, "rows": len(out) - 1}, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# 子命令：select-chart（图表选择决策）
# ---------------------------------------------------------------------------

def select_chart(table, xcol, ycol, group, purpose, headers, rows):
    def typ(col):
        ci = _col_index(headers, col)
        return _col_type(headers, rows, ci) if ci >= 0 else None
    t = {}
    for label, col in [("x", xcol), ("y", ycol), ("group", group)]:
        if col:
            t[label] = typ(col)
    out = {"purpose": purpose, "variables": t, "recommend": [], "avoid": [], "rationale": []}

    def rec(chart, reason):
        out["recommend"].append({"chart": chart, "reason": reason})

    def avo(chart, reason):
        out["avoid"].append({"chart": chart, "reason": reason})

    # 分布
    if purpose == "distribution":
        if t.get("x") == "continuous":
            rec("histogram", "连续变量看分布形态，柱面积=频数，不截断基线")
            rec("KDE/密度曲线", "叠加平滑密度便于多组比较形态")
            avo("pie", "饼图用于构成比例，不适于分布")
        elif t.get("x") == "categorical":
            rec("bar（频数，含样本量标注）", "分类频数比较用条形，基线从 0 开始")
            avo("pie", "类别>4 或无序时饼图角度不可比，用条形")
    # 比较
    elif purpose == "comparison":
        if t.get("x") == "categorical" and t.get("y") == "continuous":
            rec("boxplot + 散点抖动（2~8 组）", "连续量跨分类比较，显示中位数/四分位/离群点")
            rec("violin（大样本且想显示分布形态）", "violin 展示密度形状，配合箱线")
            rec("bar + 误差线（聚合均值比较，标误差线定义）", "均值比较需给 SD/SE/CI 定义")
            avo("pie", "饼图不能表达连续量的分布与误差")
        elif t.get("group") == "categorical" and t.get("x") == "continuous":
            rec("分组箱线/密度（分面或分组着色）", "按分组变量叠加连续量分布")
            avo("pie", "同上")
    # 关系/相关
    elif purpose == "relationship":
        if t.get("x") == "continuous" and t.get("y") == "continuous":
            rec("scatter（点图）", "两个连续量看关系，位置编码最准确")
            rec("scatter + 回归线（趋势时标 r 与 n）", "线性趋势附 Pearson/Spearman r 与置信带")
            avo("bar（把连续量强行分箱）", "分箱丢失信息，先用散点")
    # 趋势/时间
    elif purpose == "trend":
        if t.get("x") in ("datetime", "continuous") and t.get("y") == "continuous":
            rec("line（折线，x 有序）", "有序 x（时间/浓度）用折线，不截断 y 基线")
            avo("并列柱（时间序列画成柱）", "时间序列用折线表达趋势，柱用于离散比较")
    # 构成
    elif purpose == "composition":
        rec("stacked bar / 归一化柱（≤6 部分，基线 0）", "构成比例用长度编码")
        avo("pie（3D/多片）", "角度与面积难比较；>5 片或无序时禁用饼图")
        avo("exploded pie", "3D 与爆炸式饼图夸大差异，学术图避免")
    else:
        rec("按数据类型最简图型", "目的不明时先用最直接的编码（位置/长度）")
    return out


def cmd_select_chart(table, xcol, ycol, group, purpose, outfile):
    headers, rows = read_csv(table)
    out = select_chart(table, xcol, ycol, group, purpose, headers, rows)
    dump_json(out, outfile)
    print(json.dumps({"select": outfile, "recommend": [r["chart"] for r in out["recommend"]]}, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# 子命令：plot（制图 + manifest）
# ---------------------------------------------------------------------------

def _mean_ci(data, alpha=0.05):
    x = np.asarray(data, float); x = x[~np.isnan(x)]
    n = len(x)
    if n == 0:
        return {"n": 0}
    m = float(np.mean(x)); sd = float(np.std(x, ddof=1)) if n > 1 else None
    se = sd / np.sqrt(n) if sd else None
    ci = None
    if n >= 3 and sd:
        z = st.t.ppf(1 - alpha / 2, n - 1)
        ci = [m - z * se, m + z * se]
    return {"n": n, "mean": m, "median": float(np.median(x)), "sd": sd, "se": se, "ci95": ci}


def _error_values(stats, mode):
    if mode == "sd":
        return stats.get("sd")
    if mode == "se":
        return stats.get("se")
    if mode == "ci":
        ci = stats.get("ci95")
        return (ci[1] - ci[0]) / 2 if ci else None
    return None


def _group_numeric(headers, rows, value, group):
    v = to_numbers(_get_col(headers, rows, value))
    g = _get_col(headers, rows, group)
    groups = {}
    order = []
    for i, gi in enumerate(g):
        if _is_missing(gi) or np.isnan(v[i]):
            continue
        gi = str(gi).strip()
        if gi not in groups:
            groups[gi] = []
            order.append(gi)
        groups[gi].append(v[i])
    return order, groups


def cmd_plot(table, kind, value, group, x, y, unit, errorbar, palette, significance, outfile, formats, manifest):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from theme import apply_theme, palette as get_palette
    apply_theme(fontsize=9.0, dpi=300)
    headers, rows = read_csv(table)
    fig, ax = plt.subplots(figsize=(4.2, 3.2))
    man = {"kind": kind, "source": os.path.basename(table), "unit": unit,
           "errorbar": errorbar, "palette": palette, "value": value, "group": group,
           "x": x, "y": y, "n_total": len(rows), "significance": significance,
           "versions": {"numpy": np.__version__, "matplotlib": matplotlib.__version__}}
    cols = None

    if kind in ("box", "violin"):
        if not (value and group):
            print("box/violin 需要 --value 与 --group", file=sys.stderr); sys.exit(2)
        order, groups = _group_numeric(headers, rows, value, group)
        if len(order) > 12:
            print(f"组数 {len(order)} 过多，建议分面或排序条形，而非硬塞一张图（软告警）", file=sys.stderr)
        cols = get_palette(len(order), palette)
        stats = {g: _mean_ci(groups[g]) for g in order}
        data = [np.asarray(groups[g]) for g in order]
        if kind == "box":
            bp = ax.boxplot(data, patch_artist=True, showfliers=True,
                            medianprops=dict(color="black", linewidth=1.2), whis=1.5)
            ax.set_xticks(range(1, len(order) + 1)); ax.set_xticklabels(order)
            for patch, c in zip(bp["boxes"], cols):
                patch.set_facecolor(c); patch.set_alpha(0.75)
            # 叠加散点抖动
            for i, g in enumerate(order):
                yv = np.asarray(groups[g])
                jitter = np.random.default_rng(0).normal(0, 0.04, len(yv))
                ax.scatter(np.full(len(yv), i + 1) + jitter, yv, s=8, c="black", alpha=0.35, linewidths=0)
        else:
            vp = ax.violinplot(data, positions=range(1, len(order) + 1), showmedians=True)
            for b, c in zip(vp["bodies"], cols):
                b.set_facecolor(c); b.set_alpha(0.7)
            ax.set_xticks(range(1, len(order) + 1)); ax.set_xticklabels(order)
        ax.set_ylabel(f"{value}{' (' + unit + ')' if unit else ''}")
        ax.set_xlabel(group)
        man["per_group"] = stats
        man["groups"] = order
        _apply_significance(ax, order, significance)
    elif kind == "scatter":
        if not (x and y):
            print("scatter 需要 --x 与 --y", file=sys.stderr); sys.exit(2)
        xv = to_numbers(_get_col(headers, rows, x)); yv = to_numbers(_get_col(headers, rows, y))
        mask = ~(np.isnan(xv) | np.isnan(yv))
        xc, yc = xv[mask], yv[mask]
        if group:
            gv = _get_col(headers, rows, group)
            gmask = [not _is_missing(g) for g in gv]
            uniq_g = []
            for gi in gv:
                if not _is_missing(gi) and str(gi).strip() not in uniq_g:
                    uniq_g.append(str(gi).strip())
            cols = get_palette(len(uniq_g), palette)
            for gi, gname in enumerate(uniq_g):
                idx = [i for i in range(len(gv)) if str(gv[i]).strip() == gname and mask[i]]
                ax.scatter(xv[idx], yv[idx], s=14, c=cols[gi % len(cols)], label=gname, alpha=0.8, linewidths=0)
            ax.legend(title=group)
        else:
            ax.scatter(xc, yc, s=14, c="#0072B2", alpha=0.7, linewidths=0)
        ax.set_xlabel(f"{x}{' (' + unit + ')' if unit else ''}")
        ax.set_ylabel(f"{y}{' (' + unit + ')' if unit else ''}")
        man["n"] = int(len(xc))
        if st and len(xc) >= 3:
            r, p = st.pearsonr(xc, yc)
            man["pearson_r"] = float(r); man["pearson_p"] = float(p)
    elif kind == "bar":
        if not (value and (x or group)):
            print("bar 需要 --value 与 --x/--group", file=sys.stderr); sys.exit(2)
        catcol = x or group
        cats = _get_col(headers, rows, catcol)
        vals = to_numbers(_get_col(headers, rows, value))
        order, groups = {}, []
        for ci, vi in zip(cats, vals):
            if _is_missing(ci) or np.isnan(vi):
                continue
            ci = str(ci).strip()
            if ci not in order:
                order[ci] = []; groups.append(ci)
            order[ci].append(vi)
        stats = {g: _mean_ci(order[g]) for g in groups}
        means = [stats[g]["mean"] for g in groups]
        errs = [_error_values(stats[g], errorbar) for g in groups]
        cols = get_palette(len(groups), palette) if len(groups) > 1 else ["#0072B2"]
        ax.bar(range(len(groups)), means, yerr=errs, capsize=3, color=cols, edgecolor="black", linewidth=0.6)
        ax.set_xticks(range(len(groups))); ax.set_xticklabels(groups, rotation=30 if len(groups) > 4 else 0, ha="right" if len(groups) > 4 else "center")
        ax.set_ylabel(f"{value}{' (' + unit + ')' if unit else ''}")
        ax.set_ylim(bottom=0)  # 基线从 0 起，不夸大差异
        man["per_category"] = stats; man["categories"] = groups
    elif kind == "hist":
        if not value:
            print("hist 需要 --value", file=sys.stderr); sys.exit(2)
        vals = to_numbers(_get_col(headers, rows, value)); vc = vals[~np.isnan(vals)]
        ax.hist(vc, bins=20, edgecolor="white", color="#0072B2")
        ax.set_xlabel(f"{value}{' (' + unit + ')' if unit else ''}")
        ax.set_ylabel("频数")
        man["n"] = int(len(vc)); man["min"] = float(np.min(vc)); man["max"] = float(np.max(vc))
    elif kind == "line":
        if not (x and y):
            print("line 需要 --x 与 --y", file=sys.stderr); sys.exit(2)
        xv = to_numbers(_get_col(headers, rows, x)); yv = to_numbers(_get_col(headers, rows, y))
        mask = ~(np.isnan(xv) | np.isnan(yv))
        # 按 x 排序
        idx = np.argsort(xv[mask]); xs, ys = xv[mask][idx], yv[mask][idx]
        ax.plot(xs, ys, marker="o", markersize=3.5, linewidth=1.4, color="#0072B2")
        ax.set_xlabel(f"{x}{' (' + unit + ')' if unit else ''}")
        ax.set_ylabel(f"{y}{' (' + unit + ')' if unit else ''}")
        man["n_points"] = int(len(xs))
    elif kind == "heatmap":
        # 相关矩阵热图：数值列两两相关
        numcols = []
        for ci, h in enumerate(headers):
            if _col_type(headers, rows, ci) == "continuous":
                numcols.append(ci)
        if len(numcols) < 2:
            print("heatmap 需要至少 2 个连续列", file=sys.stderr); sys.exit(2)
        M = np.column_stack([to_numbers([r[c] if c < len(r) else "" for r in rows]) for c in numcols])
        mask = ~np.isnan(M).any(axis=1)
        Mc = M[mask]
        corr = np.corrcoef(Mc.T)
        im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
        ax.set_xticks(range(len(numcols))); ax.set_xticklabels([headers[c] for c in numcols], rotation=45, ha="right")
        ax.set_yticks(range(len(numcols))); ax.set_yticklabels([headers[c] for c in numcols])
        fig.colorbar(im, ax=ax, label="Pearson r")
        man["columns"] = [headers[c] for c in numcols]
        man["correlation_matrix"] = corr.tolist()
        man["n"] = int(len(Mc))
    else:
        print(f"未知图表类型: {kind}", file=sys.stderr); sys.exit(2)

    man["chart_type"] = kind
    fig.tight_layout()
    # 保存主 PNG（300 dpi）与可选矢量
    if outfile:
        fig.savefig(outfile, dpi=300)
        print(json.dumps({"plot": outfile}, ensure_ascii=False, indent=2))
    saved = []
    if outfile:
        saved.append(outfile)
        if formats:
            base = os.path.splitext(outfile)[0]
            fmts = [f.strip().lower() for f in formats.split(",")]
            for f in fmts:
                if f == "png":
                    continue
                dest = f"{base}.{f}"
                fig.savefig(dest, dpi=300 if f == "png" else None)
                saved.append(dest)
    plt.close(fig)
    man["outputs"] = saved
    if manifest:
        dump_json(man, manifest)
        print(json.dumps({"manifest": manifest, "outputs": saved}, ensure_ascii=False, indent=2))


def _apply_significance(ax, order, significance):
    """解析 significance 如 'A-B:*;A-C:**' 画显著性标记。软处理：失败不崩。"""
    if not significance or len(order) < 2:
        return
    marks = {"ns": "n.s.", "*": "*", "**": "**", "***": "***"}
    try:
        import re
        for part in significance.replace(";", ",").split(","):
            part = part.strip()
            m = re.match(r"^([^:]+):(.+)$", part)
            if not m:
                continue
            pair, mk = m.group(1).strip(), m.group(2).strip()
            a, b = pair.split("-")
            if a in order and b in order:
                ia, ib = order.index(a), order.index(b)
                y = ax.get_ylim()[1]
                ax.plot([ia + 1, ib + 1], [y, y], color="black", linewidth=0.8)
                ax.text((ia + ib + 2) / 2, y, marks.get(mk, mk), ha="center", va="bottom", fontsize=8)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 子命令：caption / export / verify
# ---------------------------------------------------------------------------

def cmd_caption(manifest_path, title, outfile):
    m = load_json(manifest_path)
    lines = []
    if title:
        lines.append(title)
    kind = m.get("kind")
    unit = m.get("unit")
    n = m.get("n") or m.get("n_total")
    err = m.get("errorbar", "none")
    err_txt = {"sd": "误差线表示标准差（SD）", "se": "误差线表示标准误（SE）",
               "ci": "误差线表示 95% 置信区间", "none": ""}.get(err, "")
    seg = [f"图型：{kind}", f"数据源：{m.get('source','')}，样本量 n={n}"]
    if unit:
        seg.append(f"单位：{unit}")
    if m.get("per_group"):
        gs = m["per_group"]
        seg.append("各组 n：" + "，".join(f"{g}={v.get('n')}" for g, v in gs.items()))
    if err_txt:
        seg.append(err_txt)
    if m.get("pearson_r") is not None:
        seg.append(f"Pearson r={m['pearson_r']:.3f}（p={m.get('pearson_p'):.3g}）")
    if m.get("significance"):
        seg.append(f"显著性标记：{m['significance']}")
    lines.append("。".join(seg) + "。")
    with open(outfile, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(json.dumps({"caption": outfile, "text": lines[-1]}, ensure_ascii=False, indent=2))


def cmd_export(fig, outdir, formats, dpi):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.image as mpimg
    if not os.path.exists(fig):
        print(f"图不存在: {fig}", file=sys.stderr); sys.exit(2)
    os.makedirs(outdir, exist_ok=True)
    saved = []
    # PNG 已是位图，若需调整 dpi 用 PIL；这里默认 fig 已按 300dpi 存
    for f in [x.strip().lower() for x in formats.split(",")]:
        dest = os.path.join(outdir, os.path.splitext(os.path.basename(fig))[0] + "." + f)
        if f in ("png", "jpg", "jpeg"):
            img = mpimg.imread(fig)
            import matplotlib.pyplot as plt
            plt.imsave(dest, img, dpi=dpi)
        else:
            # 矢量格式需重画；提示用 plot 的 --formats 直接导出
            print(f"矢量格式 {f} 请用 plot 的 --formats 参数直接导出（保留字体与文本可编辑）", file=sys.stderr)
            continue
        saved.append(dest)
    print(json.dumps({"exported": saved}, ensure_ascii=False, indent=2))


def cmd_verify(manifest_path, table, outfile):
    m = load_json(manifest_path)
    headers, rows = read_csv(table)
    errors, warnings = [], []
    kind = m.get("kind")
    # 一致性：重算并比对 manifest 中的统计
    if m.get("per_group"):
        value, group = m.get("value"), m.get("group")
        order, groups = _group_numeric(headers, rows, value, group)
        for g, v in m["per_group"].items():
            if g not in groups:
                errors.append(f"组 {g} 在 manifest 有、数据无")
                continue
            actual = _mean_ci(groups[g])
            for k in ("n", "mean", "median"):
                if v.get(k) is not None and actual.get(k) is not None and abs(v[k] - actual[k]) > 1e-6:
                    errors.append(f"组 {g} 的 {k}: manifest={v[k]} 数据={actual[k]}")
    if m.get("per_category"):
        value = m.get("value")
        catcol = m.get("x") or m.get("group")
        cats = _get_col(headers, rows, catcol)
        vals = to_numbers(_get_col(headers, rows, value))
        agg = {}
        for ci, vi in zip(cats, vals):
            if _is_missing(ci) or np.isnan(vi):
                continue
            agg.setdefault(str(ci).strip(), []).append(vi)
        for g, v in m["per_category"].items():
            if g not in agg:
                errors.append(f"类别 {g} 在 manifest 有、数据无")
                continue
            actual = _mean_ci(agg[g])
            if v.get("n") is not None and v["n"] != actual["n"]:
                errors.append(f"类别 {g} 的 n: manifest={v['n']} 数据={actual['n']}")
    if m.get("correlation_matrix") is not None and m.get("columns"):
        numcols = [headers.index(c) for c in m["columns"] if c in headers]
        M = np.column_stack([to_numbers([r[c] if c < len(r) else "" for r in rows]) for c in numcols])
        mask = ~np.isnan(M).any(axis=1); Mc = M[mask]
        corr = np.corrcoef(Mc.T)
        if corr.shape != np.array(m["correlation_matrix"]).shape:
            errors.append("相关矩阵形状与数据不一致")
        elif not np.allclose(corr, np.array(m["correlation_matrix"]), atol=1e-6):
            errors.append("相关矩阵数值与数据不一致")
    result = {"check": "verify", "status": "hard_fail" if errors else "pass",
              "errors": errors, "warnings": warnings}
    dump_json(result, outfile)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(1 if errors else 0)


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="科研可视化确定性微工具")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("inspect"); p.add_argument("--case", required=True)
    p = sub.add_parser("load-data"); p.add_argument("--source", required=True); p.add_argument("--out", required=True); p.add_argument("--table"); p.add_argument("--query")
    p = sub.add_parser("describe"); p.add_argument("--table", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("melt"); p.add_argument("--table", required=True); p.add_argument("--id", required=True); p.add_argument("--value-name", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("select-chart"); p.add_argument("--table", required=True); p.add_argument("--x"); p.add_argument("--y"); p.add_argument("--group"); p.add_argument("--purpose", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("plot"); p.add_argument("--table", required=True); p.add_argument("--kind", required=True); p.add_argument("--value"); p.add_argument("--group"); p.add_argument("--x"); p.add_argument("--y"); p.add_argument("--unit"); p.add_argument("--errorbar", default="none"); p.add_argument("--palette", default="okabe"); p.add_argument("--significance"); p.add_argument("--out", required=True); p.add_argument("--formats"); p.add_argument("--manifest")
    p = sub.add_parser("caption"); p.add_argument("--manifest", required=True); p.add_argument("--title"); p.add_argument("--out", required=True)
    p = sub.add_parser("export"); p.add_argument("--fig", required=True); p.add_argument("--outdir", required=True); p.add_argument("--formats", default="png"); p.add_argument("--dpi", type=int, default=300)
    p = sub.add_parser("verify"); p.add_argument("--manifest", required=True); p.add_argument("--table", required=True); p.add_argument("--out", required=True)
    args = ap.parse_args()

    if args.cmd == "inspect":
        cmd_inspect(args.case)
    elif args.cmd == "load-data":
        cmd_load_data(args.source, args.out, args.table, args.query)
    elif args.cmd == "describe":
        cmd_describe(args.table, args.out)
    elif args.cmd == "melt":
        cmd_melt(args.table, args.id, args.value_name, args.out)
    elif args.cmd == "select-chart":
        cmd_select_chart(args.table, args.x, args.y, args.group, args.purpose, args.out)
    elif args.cmd == "plot":
        cmd_plot(args.table, args.kind, args.value, args.group, args.x, args.y, args.unit,
                 args.errorbar, args.palette, args.significance, args.out, args.formats, args.manifest)
    elif args.cmd == "caption":
        cmd_caption(args.manifest, args.title, args.out)
    elif args.cmd == "export":
        cmd_export(args.fig, args.outdir, args.formats, args.dpi)
    elif args.cmd == "verify":
        cmd_verify(args.manifest, args.table, args.out)


if __name__ == "__main__":
    main()
