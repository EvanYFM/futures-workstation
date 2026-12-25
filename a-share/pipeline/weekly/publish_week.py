#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A股周报 · 发布到站点（a-share/weekly/ + a-share/data/weekly/）

用法: python publish_week.py [YYYY-Www]   （默认最近一周）
产物:
  <repo>/a-share/weekly/<week>.html        （与 out/ 同文件）
  <repo>/a-share/data/weekly/<week>.json   （周度数据，去 log）
  <repo>/a-share/data/weekly/index.json    （周报索引，latest 在前）
  <repo>/a-share/weekly/index.html         （归档页）
"""
import json, os, sys, shutil, html as H

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "weeks")
OUT = os.path.join(HERE, "out")
REPO = r"C:/Users/29266/WorkBuddy/已有网站优化/futures-workstation-deploy2"
WDIR = os.path.join(REPO, "a-share/weekly")
DDIR = os.path.join(REPO, "a-share/data/weekly")
os.makedirs(WDIR, exist_ok=True)
os.makedirs(DDIR, exist_ok=True)

wid = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].startswith("20") else None
if not wid:
    wid = sorted(x[:-5] for x in os.listdir(DATA) if x.endswith(".json"))[-1]

W = json.load(open(os.path.join(DATA, wid + ".json"), encoding="utf-8"))
W.pop("log", None)
NV = W.get("narrative") or {}

# 1) 数据
json.dump(W, open(os.path.join(DDIR, wid + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# 2) HTML
src_html = os.path.join(OUT, f"A股周报_{wid}.html")
if not os.path.exists(src_html):
    raise SystemExit(f"缺少 {src_html}，先运行 build_week.py")
shutil.copyfile(src_html, os.path.join(WDIR, wid + ".html"))

# 3) 索引
idx_p = os.path.join(DDIR, "index.json")
idx = json.load(open(idx_p, encoding="utf-8")) if os.path.exists(idx_p) else {"latest": None, "weeks": []}
weeks = {x["week"]: x for x in idx.get("weeks", [])}
weeks[wid] = {"week": wid, "start": W["start"], "end": W["end"],
              "verdict": NV.get("verdict", ""),
              "title": (NV.get("attribution") or {}).get("title", ""),
              "shPct": (W["indices"].get("上证指数") or {}).get("weekPct"),
              "url": f"weekly/{wid}.html"}
order = sorted(weeks, reverse=True)
idx = {"latest": order[0], "weeks": [weeks[k] for k in order]}
json.dump(idx, open(idx_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# 4) 归档页
items = "".join(
    f'<li><a href="{w["week"]}.html"><b>{w["week"]}</b><span>{w["start"]} ~ {w["end"]}</span>'
    f'<em style="color:{"#b4322b" if (w.get("shPct") or 0)>=0 else "#2f6f52"}">{w["shPct"]:+.2f}%</em>'
    f'<i>{H.escape(w.get("title",""))}</i></a></li>' for w in idx["weeks"])

page = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>A股周报 · 归档</title><style>
:root{{--ink:#1c1c1c;--paper:#fbfaf7;--grey:#6b6b6b;--line:rgba(28,28,28,.14);}}
body{{background:var(--paper);color:var(--ink);font:15px/1.8 "Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;padding:48px 24px}}
.wrap{{max-width:760px;margin:0 auto}} h1{{font-family:"Source Han Serif SC","Songti SC","SimSun",serif;font-size:26px;letter-spacing:.05em}}
.sub{{color:var(--grey);font-size:13px;margin:6px 0 26px}} ul{{list-style:none;border-top:1px solid var(--ink)}}
li{{border-bottom:1px solid var(--line)}} a{{display:flex;gap:14px;align-items:baseline;text-decoration:none;color:inherit;padding:12px 2px}}
a:hover{{background:rgba(28,28,28,.035)}} b{{font-family:"Source Han Serif SC",serif;font-weight:600;width:96px}}
span{{color:var(--grey);font-size:12.5px;width:176px}} em{{font-style:normal;font-weight:600;width:76px;font-variant-numeric:tabular-nums}}
i{{font-style:normal;color:#43403b;font-size:13.5px}} p{{color:var(--grey);font-size:12.5px;margin-top:26px}}
</style></head><body><div class="wrap"><h1>A股周报 · 归档</h1>
<div class="sub">每周六生成 · 覆盖上一完整交易周 · 口径与日更链一致（红涨绿跌）</div>
<ul>{items}</ul><p>数据与脚本位置：a-share/pipeline/weekly · 字段说明见各期正文脚注</p></div></body></html>"""
open(os.path.join(WDIR, "index.html"), "w", encoding="utf-8").write(page)

print("published", wid, "| html", os.path.getsize(os.path.join(WDIR, wid + ".html")), "bytes | index weeks", len(idx["weeks"]), "| latest", idx["latest"])
