#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A股周报 · 构建与渲染

用法: python build_week.py [YYYY-Www]   （默认最近一周）
输入: data/weeks/<week>.json（collect_week.py 产物；可含 narrative 字段）
      attribution_weekly.json（周度趋势归因库）
输出: out/A股周报_<YYYY-Www>.html（自包含·纯 SVG/CSS）
      并 upsert 当周行到 attribution_weekly.json
"""
import json, os, sys, html, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
WEEKS = os.path.join(DATA, "weeks")
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
ATT = os.path.join(HERE, "attribution_weekly.json")

wid = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].startswith("20") else None
if not wid:
    wid = sorted(x[:-5] for x in os.listdir(WEEKS) if x.endswith(".json"))[-1]
W = json.load(open(os.path.join(WEEKS, wid + ".json"), encoding="utf-8"))

RED, GREEN = "#b4322b", "#2f6f52"


def col(v):
    return RED if v > 0 else (GREEN if v < 0 else "#6b6b6b")


def sgn(v, dec=2, suf="%"):
    if v is None:
        return "—"
    return ("%+." + str(dec) + "f" + suf.replace("%", "%%")) % v


ix = W["indices"]
tp = W["turnover"]
ind = W["industries"]
lm = W["limit"]
mg = W["margin"]
ww = W["wangwang"]
ff = W["fundflow"]
nv = W.get("narrative") or {}
att = json.load(open(ATT, encoding="utf-8"))

# ---- 归因库 upsert ----
row = {
    "week": wid, "period": f"{W['start']} ~ {W['end']}",
    "indexPct": ix.get("上证指数", {}).get("weekPct"), "cybPct": ix.get("创业板指", {}).get("weekPct"),
    "mainWeek": ff.get("main") if ff.get("ok") else None,
    "turnAvg": tp.get("avg_yi"), "marginWeek": mg.get("delta_yi"),
    "zt": lm.get("ztTotal"), "dt": lm.get("dtTotal"),
    "title": (nv.get("attribution") or {}).get("title") or "(待评估)",
    "who": (nv.get("attribution") or {}).get("who") or "",
    "evidence": (nv.get("attribution") or {}).get("evidence") or "",
}
rows = [r for r in att.get("weeks", []) if r.get("week") != wid] + [row]
rows.sort(key=lambda r: r["week"])
att["weeks"] = rows
json.dump(att, open(ATT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---- 指数表 ----
IDX_ORDER = ["上证指数", "深证成指", "创业板指", "科创50", "沪深300", "上证50", "中证500", "中证1000", "北证50", "国证成长", "国证价值"]
idx_rows = "".join(
    f'<tr><td>{n}</td><td class="val">{ix[n]["close"]:,.2f}</td>'
    f'<td class="val" style="color:{col(ix[n]["weekPct"])}">{sgn(ix[n]["weekPct"])}</td>'
    f'<td class="val">{ix[n]["prevClose"]:,.2f}</td></tr>'
    for n in IDX_ORDER if n in ix)

# ---- 成交额柱（本周每日 + 前周均值参考） ----
td = tp.get("daily") or []
mxa = max([d["amt"] for d in td] + [tp.get("prevWeekAvg_yi") or 0]) or 1
tbars = "".join(
    f'<div class="tbar"><div class="tcol" style="height:{d["amt"]/mxa*100:.1f}%"></div>'
    f'<div class="tval">{d["amt"]/1e4:.2f}</div><div class="tday">{d["date"][5:]}</div></div>' for d in td)

# ---- 行业条形图 ----
maxabs = max([abs(x["weekPct"]) for x in ind] + [0.01])
rows_svg = []
for i, x in enumerate(ind):
    y = i * 22 + 4
    w = abs(x["weekPct"]) / maxabs * 180
    bx = 250 + 2 if x["weekPct"] >= 0 else 250 - 2 - w
    rows_svg.append(
        f'<text x="0" y="{y+14}" class="lb">{html.escape(x["name"])}</text>'
        f'<rect x="{bx:.1f}" y="{y+3}" width="{max(w,1):.1f}" height="14" fill="{col(x["weekPct"])}" opacity="0.85"/>'
        f'<text x="{272 if x["weekPct"]>=0 else 228:.0f}" y="{y+14}" class="vl" fill="{col(x["weekPct"])}" '
        f'text-anchor="{"start" if x["weekPct"]>=0 else "end"}">{x["weekPct"]:+.2f}%</text>')
H = len(ind) * 22 + 8
svg_ind = (f'<svg viewBox="0 0 520 {H}" width="100%" role="img" aria-label="申万31行业周涨跌幅">'
           f'<line x1="250" y1="0" x2="250" y2="{H}" stroke="#1c1c1c" stroke-width="0.6" opacity="0.35"/>'
           + "".join(rows_svg) + "</svg>")
up_n = sum(1 for x in ind if x["weekPct"] > 0)
dn_n = sum(1 for x in ind if x["weekPct"] < 0)

# ---- 涨停/跌停每日 ----
ld = lm.get("daily") or []
mxz = max([max(d["zt"], d["dt"]) for d in ld] + [1])
ztbars = "".join(
    f'<div class="tbar"><div class="pair">'
    f'<div class="zcol" style="height:{d["zt"]/mxz*100:.1f}%"></div>'
    f'<div class="dcol" style="height:{d["dt"]/mxz*100:.1f}%"></div></div>'
    f'<div class="tval">{d["zt"]}/{d["dt"]}</div><div class="tday">{d["date"][5:]}</div></div>' for d in ld)

# ---- 资金与杠杆 ----
if ff.get("ok"):
    ff_html = f'<div class="kv"><span>主力周净额</span><span style="color:{col(ff["main"])}">{ff["main"]:+.2f}亿</span></div>'
    if "super" in ff:
        ff_html += (
            f'<div class="kv"><span>超大单 / 大单</span><span><span style="color:{col(ff["super"])}">{ff["super"]:+.2f}</span> / '
            f'<span style="color:{col(ff["big"])}">{ff["big"]:+.2f}</span> 亿</span></div>'
            f'<div class="kv"><span>中单 / 小单</span><span><span style="color:{col(ff["mid"])}">{ff["mid"]:+.2f}</span> / '
            f'<span style="color:{col(ff["small"])}">{ff["small"]:+.2f}</span> 亿</span></div>')
    else:
        ff_html += '<div class="kv"><span>五档拆分</span><span class="na">未取</span></div>'
else:
    ff_html = f'<div class="kv"><span>主力周净额</span><span class="na">未取</span></div><div class="note">{html.escape(ff.get("note",""))}</div>'

ww_html = (f'<div class="kv"><span>本周净申购（core 20只）</span><span style="color:{col(ww["core_yi"])}">{ww["core_yi"]:+.1f}亿</span></div>'
           f'<div class="kv"><span>全名单 24只</span><span style="color:{col(ww["all_yi"])}">{ww["all_yi"]:+.1f}亿</span></div>'
           f'<div class="kv"><span>对比基准</span><span>{ww["baseDate"]} → {ww["endDate"]}</span></div>'
           + "".join(f'<div class="fl"><span>{html.escape(t["name"])}</span><b style="color:{col(t["net"])}">{t["net"]:+.1f}亿</b></div>'
                     for t in ww["top"][:3]))

# ---- 归因表 ----
reg_html = "".join(
    f'<tr><td class="val">{html.escape(r["period"])}</td><td>{html.escape(str(r["title"]))}</td>'
    f'<td>{html.escape(str(r["who"])[:46])}</td><td class="tr">{html.escape(str(r.get("move",""))[:90])}</td></tr>'
    for r in att.get("regimes", []))
wk_rows = [r for r in att.get("weeks", [])][-12:]
wk_html = "".join(
    f'<tr><td class="val">{r["week"]}</td><td class="tr">{html.escape(r.get("period",""))}</td>'
    f'<td class="val" style="color:{col(r.get("indexPct") or 0)}">{sgn(r.get("indexPct"))}</td>'
    f'<td class="val" style="color:{col(r.get("mainWeek") or 0)}">{sgn(r.get("mainWeek"),1,"亿")}</td>'
    f'<td class="val">{sgn(r.get("turnAvg"),0,"亿") if r.get("turnAvg") is None else format(r["turnAvg"], ",.0f")+"亿"}</td>'
    f'<td class="val">{r.get("zt","—")}/{r.get("dt","—")}</td>'
    f'<td>{html.escape(str(r.get("title","")))}</td></tr>'
    for r in wk_rows)

concl = "".join(f"<li>{c}</li>" for c in (nv.get("conclusion") or ["（本期未写研判，见数据段）"]))
nextw = "".join(f"<li>{c}</li>" for c in (nv.get("nextWeek") or []))
verdict = nv.get("verdict") or "—"
chips = [
    f'{W["start"][5:]} ~ {W["end"][5:]} · 5 个交易日',
    f'上证周 {sgn(ix.get("上证指数",{}).get("weekPct"))} · 创业板周 {sgn(ix.get("创业板指",{}).get("weekPct"))}',
    f'日均成交 {tp.get("avg_yi",0)/1e4:.2f} 万亿（环比 {sgn(tp.get("vsPrevAvgPct"),1)}）',
    f'涨停 {lm["ztTotal"]} / 跌停 {lm["dtTotal"]}（周合计）· 最高 {lm["maxLb"]}板 {html.escape(str(lm.get("maxLbStock") or "—"))}',
]

HTML = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>A股周报 · {wid}（{W["start"]} ~ {W["end"]}）</title>
<style>
:root{{--ink:#1c1c1c;--paper:#fbfaf7;--red:#b4322b;--green:#2f6f52;--grey:#6b6b6b;--line:rgba(28,28,28,.14);}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:var(--paper);color:var(--ink);font:15px/1.78 "Source Han Sans SC","Noto Sans CJK SC","PingFang SC","Microsoft YaHei",sans-serif;-webkit-font-smoothing:antialiased;padding:46px 24px 80px}}
.wrap{{max-width:920px;margin:0 auto}}
h1,h2,.serif{{font-family:"Source Han Serif SC","Noto Serif CJK SC","Songti SC","SimSun",serif;font-weight:600}}
h1{{font-size:27px;letter-spacing:.04em}}
.sub{{color:var(--grey);font-size:13px;letter-spacing:.05em;margin-top:6px}}
.chips{{display:flex;flex-wrap:wrap;gap:10px;margin:20px 0 4px}}
.chip{{border-top:1px solid var(--line);padding-top:8px;font-size:12.5px;color:#43403b;flex:1 1 190px}}
.verdict{{margin:20px 0 0;padding:10px 0 10px 14px;border-left:2px solid var(--ink);font-size:16px;font-weight:600}}
section{{margin:42px 0 0;border-top:1px solid var(--ink);padding-top:14px}}
h2{{font-size:19px;margin-bottom:12px;letter-spacing:.05em}}
h2 em{{font-style:normal;font-size:11px;color:var(--grey);letter-spacing:.12em;margin-left:10px;font-weight:400}}
p{{margin:10px 0}}
table{{width:100%;border-collapse:collapse;font-size:13.5px}}
th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{font-weight:600;font-size:12px;letter-spacing:.08em;color:var(--grey)}}
tr:last-child td{{border-bottom:none}}
td.val{{white-space:nowrap;font-variant-numeric:tabular-nums}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:28px}}
.kv{{display:flex;justify-content:space-between;border-bottom:1px dotted var(--line);padding:6px 0;font-size:13.5px}}
.kv span:last-child{{font-variant-numeric:tabular-nums;font-weight:600}}
.fl{{display:flex;justify-content:space-between;border-bottom:1px dotted var(--line);padding:4px 0;font-size:13px}}
.na{{color:var(--grey);font-weight:400}}
.note{{font-size:12.5px;color:var(--grey);line-height:1.8}}
.lb{{font-size:12px;fill:#1c1c1c}} .vl{{font-size:11.5px;font-variant-numeric:tabular-nums}}
.tbars{{display:flex;gap:14px;align-items:flex-end;height:140px;margin:10px 0 4px}}
.tbar{{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%}}
.tcol{{width:60%;max-width:56px;background:#1c1c1c;opacity:.55}}
.tbar:last-child .tcol{{opacity:.95}}
.tval{{font-size:11.5px;margin-top:4px;font-variant-numeric:tabular-nums}}
.tday{{font-size:11px;color:var(--grey)}}
.pair{{display:flex;gap:3px;align-items:flex-end;height:100%;width:70%;justify-content:center}}
.zcol{{width:46%;background:#b4322b;opacity:.8}} .dcol{{width:46%;background:#2f6f52;opacity:.8}}
ul{{padding-left:18px}} li{{margin:6px 0}}
footer{{margin-top:50px;border-top:1px solid var(--line);padding-top:14px;font-size:12px;color:var(--grey);line-height:1.9}}
@media(max-width:720px){{.grid2{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>A股周报 · {wid}</h1>
<div class="sub">{W["start"]} ~ {W["end"]}（周一至周五交易日）· 生成 {W.get("generatedAt","")}</div>
<div class="chips">{"".join(f'<div class="chip">{c}</div>' for c in chips)}</div>
<div class="verdict">{html.escape(verdict)}</div>

<section><h2>① 一周市场<em>WEEKLY MARKET</em></h2>
<div class="grid2">
<div><table><tr><th>指数</th><th>周末收盘</th><th>周涨跌</th><th>上周末</th></tr>{idx_rows}</table></div>
<div>
<div class="kv"><span>周日均成交（沪深）</span><span>{tp.get("avg_yi",0):,.0f}亿 · 周合计 {tp.get("sum_yi",0)/1e4:.2f}万亿</span></div>
<div class="kv"><span>前周日均</span><span>{(format(tp["prevWeekAvg_yi"], ",.0f") + "亿") if tp.get("prevWeekAvg_yi") else "—"}</span></div>
<div class="kv"><span>环比</span><span style="color:{"#b4322b" if (tp.get("vsPrevAvgPct") or 0)>=0 else "#2f6f52"}">{sgn(tp.get("vsPrevAvgPct"),1)}</span></div>
<div class="tbars">{tbars}</div>
<div class="note">柱=每日两市成交额（万亿·交易所口径）</div>
</div></div>
</section>

<section><h2>② 申万31行业周度热力<em>SECTOR HEAT</em></h2>
<div class="note" style="margin-bottom:6px">本周 {up_n} 个行业上涨 / {dn_n} 个下跌（周涨跌幅·申万一级）</div>
{svg_ind}
</section>

<section><h2>③ 资金与杠杆<em>FLOW &amp; LEVERAGE</em></h2>
<div class="grid2">
<div>{ff_html}</div>
<div>{ww_html}</div>
</div>
<p class="note">{html.escape(ff.get("note",""))}｜{html.escape(ww.get("note",""))}</p>
<div class="note">两融（{mg.get("date","—")}）：融资余额 {mg.get("rzye","—"):,.1f}亿 · 两融余额 {mg.get("rzrqye","—"):,.1f}亿 · 周变化 <b style="color:{col(mg.get("delta_yi") or 0)}">{sgn(mg.get("delta_yi"),1,"亿")}</b>（对比 {mg.get("prevDate","—")}）</div>
</section>

<section><h2>④ 情绪与连板<em>EMOTION</em></h2>
<div class="tbars">{ztbars}</div>
<div class="note">柱对=涨停/跌停家数（东财池·每周逐日）；周合计涨停 {lm["ztTotal"]} / 跌停 {lm["dtTotal"]}；最高连板 <b>{lm["maxLb"]}板 · {html.escape(str(lm.get("maxLbStock") or "—"))}</b></div>
<div class="note" style="margin-top:8px">涨停行业分布（周内合计）：{" · ".join(f'{html.escape(k)}{v}' for k, v in (lm.get("ztIndustryTop") or {}).items()) or "—"}</div>
</section>

<section><h2>⑤ 近一年趋势归因（周度）<em>ATTRIBUTION</em></h2>
<div class="note" style="margin-bottom:6px">制度期骨架（长期结构不改写）</div>
<table><tr><th>区间</th><th>阶段</th><th>主导资金</th><th>走势特征</th></tr>{reg_html}</table>
<div class="note" style="margin:14px 0 6px">周度滚动（近 12 周）</div>
<table><tr><th>周</th><th>区间</th><th>上证周</th><th>主力周净额</th><th>日均成交</th><th>涨停/跌停</th><th>阶段判断</th></tr>{wk_html}</table>
</section>

<section><h2>⑥ 结论与下周观察<em>CONCLUSION</em></h2>
<ul>{concl}</ul>
{"<div class='note' style='margin-top:10px'>下周观察</div><ul>" + nextw + "</ul>" if nextw else ""}
</section>

<footer>
数据源：新浪指数日线 · 沪深交易所每日概况（成交额）· 申万行业指数历史 · 东财涨停/跌停池 · 东财两融（T+1·含北交所）· 腾讯 ETF 份额（汪汪队·「疑似」表述）· 东财大盘资金流（间歇可达，失败标未取）。<br>
口径：红涨绿跌；周涨跌=本周最后收盘/上周末收盘−1；成交额=沪市股票+深市股票成交金额；炸板/封板率周度未统计；周度研判为机器数据+人工规则判定，不构成投资建议。
</footer>
</div></body></html>"""

out_p = os.path.join(OUT, f"A股周报_{wid}.html")
open(out_p, "w", encoding="utf-8").write(HTML)
print("OK", out_p, os.path.getsize(out_p), "bytes | week rows", len(rows), "| attribution", row["title"])
