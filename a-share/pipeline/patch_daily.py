#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用 patch：ext_benchmarks 注入 + 结构性字段补齐 + deep_keys 断言（参数化版）

用法: python patch_daily.py YYYYMMDD
输入: data/daily/<date>/{dashboard_data.json, _calc.json, external_benchmarks.json, index_spot_sina.csv, margin_em.json}
      data/daily/<prev>/dashboard_data.json（上一交易日，作字段契约参照）
输出: 原地更新 data/daily/<date>/dashboard_data.json，并要求「结构性缺失 = 0」
"""
import json, os, sys, glob

HERE = os.path.dirname(os.path.abspath(__file__))
DATE = sys.argv[1] if len(sys.argv) > 1 else None
if not DATE:
    raise SystemExit("用法: python patch_daily.py YYYYMMDD")

OUT = os.path.join(HERE, "data", "daily", DATE)
if not os.path.exists(os.path.join(OUT, "dashboard_data.json")):
    raise SystemExit(f"缺少 {DATE} 的 dashboard_data.json —— 请先跑 assemble2")

prevs = sorted(d for d in glob.glob(os.path.join(HERE, "data", "daily", "[0-9]" * 8)) if os.path.basename(d) < DATE)
PREV = os.path.basename(prevs[-1])

data = json.load(open(os.path.join(OUT, "dashboard_data.json"), encoding="utf-8"))
C = json.load(open(os.path.join(OUT, "_calc.json"), encoding="utf-8"))
REF = json.load(open(os.path.join(HERE, "data", "daily", PREV, "dashboard_data.json"), encoding="utf-8"))
EB = json.load(open(os.path.join(OUT, "external_benchmarks.json"), encoding="utf-8"))

DATE_DASH = f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}"

# ---------------- 1. ext_benchmarks ----------------
P = EB.get("percentile_stats", {})
EO = EB["sources"].get("etf_official", {})
items = EO.get("items", [])
sz = [x for x in items if str(x.get("code", "")).startswith("159")]
sh = [x for x in items if not str(x.get("code", "")).startswith("159")]
sz_net = round(sum((x.get("net_yi") or 0) for x in sz), 2)
sh_net = round(sum((x.get("net_yi") or 0) for x in sh), 2)
top = sorted([x for x in items if x.get("net_yi") is not None], key=lambda z: -abs(z["net_yi"]))[:5]

ext = {
    "asof": DATE_DASH,
    "fetched_at": EB.get("fetched_at") or "",
    "limit_stats": {
        "limit_up": dict(P.get("limit_up", {})),
        "limit_down": dict(P.get("limit_down", {})),
        "note": "分位=站方%d日序列(2021-11起)·涨停%d/跌停%d（站方口径·与东财池差异在ST与20cm边界）"
                % (P.get("limit_up", {}).get("n", 0), P.get("limit_up", {}).get("today", 0),
                   P.get("limit_down", {}).get("today", 0)),
    },
    "margin_percentile": dict(P.get("margin_balance", {})),
    "futures_basis": {k: dict(v) for k, v in P.get("basis", {}).items() if isinstance(v, dict)},
    "etf_official": {
        "official_net_yi": sz_net,
        "summary_site_net_yi": round((EO.get("summary") or {}).get("all_net_yi") or 0, 2),
        "sz_net_yi": sz_net,
        "official_trade_date": DATE,
        "coverage": (EO.get("summary") or {}).get("coverage"),
        "ratio": round((EO.get("summary") or {}).get("ratio") or 0, 2),
        "top": [{"name": x.get("name"), "net": round(x["net_yi"], 2),
                 "tail_ratio": round(x.get("tail_ratio") or 0, 3),
                 "ratio": round(x.get("ratio") or 0, 3), "huijin_yi": x.get("huijin_yi")} for x in top],
        "days30": EO.get("days30", []),
        "note": ("官方披露份额差分·逐项加总。当日可确认部分=深市%d只逐项加总%.2f亿；沪市为T-1口径（当日T日未披露）。"
                 "站方summary.all_net_yi=%.2f含沪市，引用须逐项加总。沪市T日官方值于次一交易日补记："
                 "若届时沪市合计为%+.2f亿，则全口径=%.2f亿"
                 % (len(sz), sz_net, (EO.get("summary") or {}).get("all_net_yi") or 0, sh_net, sz_net + sh_net)),
    },
}
FB = ext["futures_basis"]
if FB:
    ext["futures_basis"]["note"] = (
        "年化贴水率%%（正=贴水·负=升水）·主力合约（站方口径244交易日年化）·260日序列分位——"
        + " / ".join("%s %.2f%%(%.1f分位)" % (k, v.get("today", 0), v.get("rank_pct", 0)) for k, v in FB.items() if isinstance(v, dict)))

data["ext_benchmarks"] = ext

# ---------------- 2. 结构性字段补齐 ----------------
try:
    import pandas as pd
    isi = pd.read_csv(os.path.join(OUT, "index_spot_sina.csv")).set_index("代码")
    CMAP = {"上证指数": "sh000001", "深证成指": "sz399001", "创业板指": "sz399006", "科创50": "sh000688"}
    for r in data.get("indices", []):
        code = CMAP.get(r.get("name"))
        if code and code in isi.index:
            row = isi.loc[code]
            r["prev"] = round(float(row["昨收"]), 2)
            r["turnover"] = round(float(row["成交额"]) / 1e8, 1)
except Exception as e:
    print("WARN indices prev/turnover:", str(e)[:80])

# 行业字段
FLOW_SRC = "数据宝《主力资金流向日报》%s（%s行业净流入/%s行业净流出）" % (
    DATE[4:6] + "-" + DATE[6:],
    sum(1 for x in C.get("industries", []) if (x.get("flow") or 0) > 0),
    sum(1 for x in C.get("industries", []) if (x.get("flow") or 0) < 0))
for r in data.get("industries", []):
    r.setdefault("src", "数据宝")
    r.setdefault("pct_src", "申万官网")
    r.setdefault("flow_src", FLOW_SRC)

# 两融
mg = data.setdefault("margin", {})
cm = C.get("margin", {})
mem_path = os.path.join(OUT, "margin_em.json")
if os.path.exists(mem_path):
    me = json.load(open(mem_path, encoding="utf-8"))
    if me:
        mg["latest_date"] = me[0]["date"]
        mg["rzye"] = me[0]["rzye"]
        mg["today_note"] = ("融资余额%.1f亿（T+1·%s值·含北交所）·当日净额%+.1f亿·两融余额%.1f亿·d20 %.2f%%"
                            % (me[0]["rzye"], me[0]["date"], me[0]["rzjme"], me[0]["rzrqye"], cm.get("d20", 0)))
        mg.setdefault("note", mg["today_note"])

# 市场
mk = data.setdefault("market", {})
mk["total_amt"] = mk.get("turnover_total", C.get("amt_yi"))
up, dn, fl = mk.get("up", 0), mk.get("down", 0), mk.get("flat", 0)
if up + dn + fl:
    mk["flat_ratio"] = round(fl / (up + dn + fl) * 100, 2)
    mk["narrative"] = ("涨跌家数%d/%d（红盘率%.2f%%）·全A成交%s亿·涨停%d（东财池）/跌停%d（东财池）·上涨行业%d/31"
                       % (up, dn, round(up / (up + dn + fl) * 100, 2), mk.get("total_amt"),
                          mk.get("limit_up", 0), mk.get("limit_down_pool_em", 0), mk.get("up_ind_cnt", 0)))

# 风格制度（申万代理口径）
CIT = {s["name"]: s for s in C.get("citics_styles", [])}
sr = data.setdefault("style_regime", {})
if CIT:
    order = sorted(CIT.items(), key=lambda kv: -(kv[1].get("pct") or -99))
    sr["regime"] = "风格当日排序: " + " > ".join("%s%+.2f%%" % (k, v.get("pct") or 0) for k, v in order)
    sr["conclusion"] = ("申万风格代理当日：%s；60日维度 %s"
                        % (" / ".join("%s%+.2f%%" % (k, v.get("pct") or 0) for k, v in CIT.items()),
                           " / ".join("%s%+.2f%%" % (k, v.get("r60") or 0) for k, v in CIT.items())))
sr.setdefault("note", "风格判定基于当日宽基/风格指数与申万风格指数代理；中信五风格官方序列停更后由代理点替代")
sr.setdefault("report", REF.get("style_regime", {}).get("report", []))

# 量能极值说明
tp_ = data.setdefault("turnover_pct", {})
if "extreme_note" not in tp_:
    tp_["extreme_note"] = ("样本%s日（中位%s亿·p90 %s亿）——今日%s亿·分位%s%%，较昨%s亿；>10%%=AI硬件闸门，>20%%=总仓第2批前置"
                           % (tp_.get("n"), tp_.get("median"), tp_.get("p90"), tp_.get("today"),
                              tp_.get("percentile"), (tp_.get("today") or 0) - (tp_.get("prev_amt") or 0)))

# 个股主力
csf = C.get("stock_flow", {})
sf = data.setdefault("stock_flow", {})
if csf:
    sf["in_gt1y"] = csf.get("in_count")
    sf["out_gt1y"] = csf.get("out_count")
    sf["src"] = "数据宝个股主力榜（净流入超亿%s只/净流出超亿%s只）" % (csf.get("in_count"), csf.get("out_count"))
sf.setdefault("src", "数据宝个股主力榜")

# 资金流 today 补充字段
fft = data.get("fund_flow", {}).get("today", {})
if fft:
    fft.setdefault("main_stcn2", fft.get("main_stcn", fft.get("main")))
    fft.setdefault("main_stcn_pct", fft.get("main_pct"))
    fft.setdefault("tail_main", None)
    fft.setdefault("tail_hs300", None)
    fft.setdefault("main_in_note", "main_in/out=腾讯个股口径汇总；东财五档见 fetch_fund_flow_ak.py")

json.dump(data, open(os.path.join(OUT, "dashboard_data.json"), "w", encoding="utf-8"),
          ensure_ascii=False, default=str)

# ---------------- 3. deep_keys 断言 ----------------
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
kc, kr = keys_of(data), keys_of(REF)
missing = [m for m in sorted(kr - kc) if not any(x in m for x in DYN)]
print("patch %s | 参照 %s | 字段 CUR=%d REF=%d | 结构性缺失=%d" % (DATE, PREV, len(kc), len(kr), len(missing)))
for m in missing[:20]:
    print("   MISS", m)
print("ext_benchmarks: asof=%s 官方深市%.2f/沪市(T-1)%+.2f" % (ext["asof"], sz_net, sh_net))
if missing:
    sys.exit(1)
