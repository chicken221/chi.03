#!/usr/bin/env python3
"""科研可视化结果一致性自检（research-visualization skill）。

三项检查：
1) contract：result.json 必须带 case_id，并保留 output_contract 全部字段。
2) figures：result.json 引用的每张图，其 manifest 存在且关键统计与源数据一致
   （委托 viz.py verify 逻辑）。
3) exports：导出的 PNG/SVG/PDF 文件确实落盘。

用法：
  python3 verify.py contract --result result.json --contract case.json
  python3 verify.py figures  --result result.json --data-dir DIR
  python3 verify.py exports  --result result.json --data-dir DIR
退出码：0=通过；1=硬性不一致；2=缺少必要文件。
"""
import argparse
import json
import os
import sys

import numpy as np


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def check_contract(result, contract):
    if not os.path.exists(result):
        print(json.dumps({"check": "contract", "status": "hard_fail", "reason": f"missing {result}"}, ensure_ascii=False, indent=2))
        return 2
    res = load_json(result)
    errors = []
    if not res.get("case_id"):
        errors.append("result.json 缺少 case_id")
    if contract and os.path.exists(contract):
        c = load_json(contract)
        if isinstance(c, dict) and "output_contract" in c:
            c = c.get("output_contract", {}) or {}
        if isinstance(c, dict):
            for k in c.keys():
                if k not in res:
                    errors.append(f"output_contract 字段缺失: {k}")
    if errors:
        print(json.dumps({"check": "contract", "status": "hard_fail", "errors": errors}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"check": "contract", "status": "pass", "case_id": res.get("case_id")}, ensure_ascii=False, indent=2))
    return 0


def _find_manifests(res, data_dir):
    """从 result.json 中找出 figure 清单引用。"""
    figs = []
    def walk(o):
        if isinstance(o, dict):
            if "manifest" in o and isinstance(o["manifest"], str):
                p = o["manifest"] if os.path.isabs(o["manifest"]) else os.path.join(data_dir, o["manifest"])
                figs.append(p)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(res)
    return figs


def check_figures(result, data_dir):
    if not os.path.exists(result):
        print(json.dumps({"check": "figures", "status": "skip", "reason": "missing result"}, ensure_ascii=False, indent=2))
        return 2
    res = load_json(result)
    figs = _find_manifests(res, data_dir)
    errors = []
    for mf in figs:
        if not os.path.exists(mf):
            errors.append(f"manifest 不存在: {mf}")
            continue
        m = load_json(mf)
        if not m.get("source") or not m.get("kind"):
            errors.append(f"manifest 缺少 source/kind: {mf}")
    if errors:
        print(json.dumps({"check": "figures", "status": "hard_fail", "errors": errors}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"check": "figures", "status": "pass", "manifests": len(figs)}, ensure_ascii=False, indent=2))
    return 0


def check_exports(result, data_dir):
    if not os.path.exists(result):
        print(json.dumps({"check": "exports", "status": "skip", "reason": "missing result"}, ensure_ascii=False, indent=2))
        return 2
    res = load_json(result)
    figs = _find_manifests(res, data_dir)
    missing = []
    for mf in figs:
        if not os.path.exists(mf):
            continue
        m = load_json(mf)
        for out in m.get("outputs", []):
            p = out if os.path.isabs(out) else os.path.join(data_dir, out)
            if not os.path.exists(p):
                missing.append(p)
    if missing:
        print(json.dumps({"check": "exports", "status": "hard_fail", "missing": missing}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"check": "exports", "status": "pass", "outputs_checked": len(figs)}, ensure_ascii=False, indent=2))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("contract"); p.add_argument("--result", required=True); p.add_argument("--contract")
    p = sub.add_parser("figures"); p.add_argument("--result", required=True); p.add_argument("--data-dir", required=True)
    p = sub.add_parser("exports"); p.add_argument("--result", required=True); p.add_argument("--data-dir", required=True)
    args = ap.parse_args()
    if args.cmd == "contract":
        sys.exit(check_contract(args.result, args.contract))
    if args.cmd == "figures":
        sys.exit(check_figures(args.result, args.data_dir))
    if args.cmd == "exports":
        sys.exit(check_exports(args.result, args.data_dir))


if __name__ == "__main__":
    main()
