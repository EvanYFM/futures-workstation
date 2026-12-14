#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""注入数据到仪表盘HTML模板（Windows 本地化：路径相对脚本目录，去掉 ln 软链依赖）"""
import json, sys, datetime, os

ROOT = os.path.dirname(os.path.abspath(__file__))
tag = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().strftime("%Y-%m-%d")
_expect = tag.replace("-", "")

data_path = os.path.join(ROOT, "data", "daily", _expect, "dashboard_data.json")
if not os.path.exists(data_path):
    raise SystemExit(f"[FATAL] 缺少当日快照: {data_path} —— 请先运行 assemble2")
data = json.load(open(data_path, encoding="utf-8"))
if str(data.get("date", "")) != _expect:
    raise SystemExit(f"[FATAL] 快照date={data.get('date')} 与目标 {_expect} 不符")

tpl = open(os.path.join(ROOT, "dashboard_template.html"), encoding="utf-8").read()
echarts_src = open(os.path.join(ROOT, "a-share-station/assets/echarts.min.js"), encoding="utf-8").read()

html = tpl.replace("__ECHARTS__", echarts_src)
html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
out_name = os.path.join(ROOT, f"A股行业轮动与资金流向仪表盘_{tag}.html")
open(out_name, "w", encoding="utf-8").write(html)
print("OK", len(html) // 1024, "KB ->", out_name)
