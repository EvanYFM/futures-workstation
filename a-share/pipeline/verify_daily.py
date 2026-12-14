#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付前校验（替代 verify.js 的视觉验收）：deep_keys=0 + 占位符/空值残留检查

用法: python verify_daily.py YYYYMMDD [--html]
检查：
  1) data/daily/<date>/dashboard_data.json 与上一交易日快照的结构一致性（结构性缺失必须为 0，动态键白名单除外）
  2) 数据层：NaN 出现次数、关键顶层键齐全、date 字段匹配、四大指数与四条件可解析
  3) --html：独立 HTML 中 __DATA__/__ECHARTS__ 占位符残留应为 0、页面内嵌入的 date 与目标日期一致
退出码非 0 表示不可交付。
"""
import json, os, sys, glob, re

HERE = os.path.dirname(os.path.abspath(__file__))
DATE = next((a for a in sys.argv[1:] if re.fullmatch(r"\d{8}", a)), None)
CHECK_HTML = "--html" in sys.argv
if not DATE:
    raise SystemExit("用法: python verify_daily.py YYYYMMDD [--html]")

OUT = os.path.join(HERE, "data", "daily", DATE)
P = os.path.join(OUT, "dashboard_data.json")
if not os.path.exists(P):
    raise SystemExit(f"FAIL 缺少 {P}")

cur = json.load(open(P, encoding="utf-8"))
prevs = sorted(d for d in glob.glob(os.path.join(HERE, "data", "daily", "[0-9]" * 8)) if os.path.basename(d) < DATE)
ref = json.load(open(os.path.join(prevs[-1], "dashboard_data.json"), encoding="utf-8"))


def keys_of(o, pre=""):
    s = set()
    if isinstance(o, dict):
        for k, v in o.items():
            s.add(pre + "." + k)
            s |= keys_of(v, pre + "." + k)
    elif isinstance(o, list) and o:
        s |= keys_of(o[0], pre + "[]")
    return s


DYN = ("industries[].name", "zt_industry_top", "lb_dist", "hot_concepts", "cold_concepts",
       "concept_matrix", "ths_cont", "attribution", "days30", "hist")
kc, kr = keys_of(cur), keys_of(ref)
missing = [m for m in sorted(kr - kc) if not any(x in m for x in DYN)]

fails = []
if missing:
    fails.append("结构性缺失 %d 项: %s" % (len(missing), missing[:8]))

# 数据层
s = json.dumps(cur, ensure_ascii=False)
if "NaN" in s:
    fails.append("数据层含 NaN %d 处" % s.count("NaN"))
if str(cur.get("date")) != DATE:
    fails.append("date 字段=%s 与目标 %s 不符" % (cur.get("date"), DATE))
for k in ("indices", "market", "four_conditions", "calls", "participants", "narrative", "ext_benchmarks"):
    if k not in cur:
        fails.append("缺少顶层键 %s" % k)
try:
    n_idx = len(cur["indices"])
    fc = cur["four_conditions"]["count"]
    n_ind = len(cur["industries"])
except Exception as e:
    n_idx, fc, n_ind = -1, "?", -1
    fails.append("关键结构不可解析: %s" % e)

# HTML
html_msg = "未检查(--html 未开启)"
if CHECK_HTML:
    hp = os.path.join(HERE, f"A股行业轮动与资金流向仪表盘_{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}.html")
    if not os.path.exists(hp):
        fails.append("缺少独立 HTML: %s" % os.path.basename(hp))
        html_msg = "缺失"
    else:
        h = open(hp, encoding="utf-8").read()
        ph = h.count("__DATA__") + h.count("__ECHARTS__")
        if ph:
            fails.append("HTML 占位符残留 %d 处" % ph)
        if DATE not in h:
            fails.append("HTML 未含目标日期 %s" % DATE)
        html_msg = "%.1f MB · 占位符残留 %d" % (len(h) / 1048576, ph)

print("verify %s | 字段 CUR=%d REF=%d | 结构性缺失=%d | 指数%d 行业%d 四条件=%s | HTML: %s"
      % (DATE, len(kc), len(kr), len(missing), n_idx, n_ind, fc, html_msg))
if fails:
    print("FAIL")
    for f in fails:
        print("  -", f)
    sys.exit(1)
print("PASS")
