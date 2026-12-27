#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-25 快照机器计算 → data/daily/20261225/_calc.json（12-27 事后补跑，全口径校验）"""
import csv
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data/daily/20261225")
TODAY = "2026-12-25"
MD = "2026-12-24"  # 两融 T+1 固定取前一交易日（12-24）
REF = json.load(open(os.path.join(ROOT, "data/daily/20261224/dashboard_data.json"), encoding="utf-8"))

# ---------- 1. 指数（腾讯备源构建的 index_spot_sina.csv，已核对 3557.74 / 3600.39 / 3555.59） ----------
isi = pd.read_csv(f"{OUT}/index_spot_sina.csv").set_index("代码")
CODE_MAP = {"sh000001": "上证指数", "sz399001": "深证成指", "sz399006": "创业板指", "sh000688": "科创50"}


def ipct(code):
    r = isi.loc[code]
    return round((float(r["最新价"]) / float(r["昨收"]) - 1) * 100, 2)


indices = []
for code, name in CODE_MAP.items():
    r = isi.loc[code]
    indices.append({"name": name, "close": round(float(r["最新价"]), 2), "pct": ipct(code),
                    "high": round(float(r["最高"]), 2), "low": round(float(r["最低"]), 2)})

ext = {"上证50": ipct("sh000016"), "沪深300": ipct("sh000300"), "中证500": ipct("sh000905"),
       "中证1000": ipct("sh000852"), "国证成长": ipct("sz399370"), "国证价值": ipct("sz399371"),
       "上证红利": ipct("sh000015"), "国证2000": ipct("sz399303")}
ext["北证50"] = ipct("bj899050") if "bj899050" in isi.index else None

# ---------- 2. 全A快照（腾讯·含北交所） ----------
a = pd.read_csv(f"{OUT}/a_spot_tx.csv")
total_amt = round(a["turnover"].sum() / 1e4)
up, dn, flat = int((a["zdf"] > 0).sum()), int((a["zdf"] < 0).sum()), int((a["zdf"] == 0).sum())
sw_today = int(round(isi[isi.index.isin(["sh000001", "sz399001"])]["成交额"].astype(float).sum() / 1e8))
dt_count_machine = int((a["zdf"] <= -9.9).sum())
lu_machine = int(((a["zdf"] >= 9.9) & (a["stock_type"].isin(["GP-A", "GP"]))).sum()) + int((a["zdf"] >= 19.9).sum())
_zljlr = pd.to_numeric(a["zljlr"], errors="coerce")
main_net_tx = round(_zljlr.sum() / 1e4, 2)
main_in_tx = round(pd.to_numeric(a["zllr"], errors="coerce").sum() / 1e4, 1)
main_out_tx = round(pd.to_numeric(a["zllc"], errors="coerce").sum() / 1e4, 1)
yesterday_amt = REF["turnover_pct"]["today"]


def spot(nm):
    r = a[a["name"] == nm]
    if not len(r):
        return None
    return (round(float(r["zdf"].iloc[0]), 2),
            round(float(pd.to_numeric(r["zljlr"], errors="coerce").iloc[0]) / 1e4, 2))


SPOT_NAMES = ["广东鸿图", "双环传动", "三花智控", "万向钱潮", "天融信", "恒宝股份", "格尔软件", "盛和资源",
              "北方稀土", "启明星辰", "科恒股份", "龙蟠科技", "华宏科技", "中芯国际", "中际旭创", "新易盛",
              "寒武纪", "宇信科技", "蓝色光标", "瑞芯微", "常山北明", "九安医疗", "农业银行", "工商银行",
              "招商银行", "贵州茅台", "长江电力", "中国石油", "中远海控", "东方财富", "汇源通信", "立讯精密",
              "天孚通信", "N羲禾", "英洛华", "浙江东方"]
NAMES = {nm: spot(nm) for nm in SPOT_NAMES}

# ---------- 3. 申万31行业 + 数据宝31行业资金表（已入库 databao_stcn.json） ----------
DBP = f"{OUT}/databao_stcn.json"
DB = json.load(open(DBP, encoding="utf-8")) if os.path.exists(DBP) else {}
DB_ROWS = {r["name"]: r["flow"] for r in DB.get("industries", [])}
DB_MAIN = DB.get("main_net")
DB_IN_N = DB.get("inflow_industries")
DB_OUT_N = DB.get("outflow_industries")
DB_BREADTH = DB.get("breadth") or {}
DB_SPLITS = DB.get("splits") or {}

swi = pd.read_csv(f"{OUT}/sw_industry.csv")
swi["pct"] = ((pd.to_numeric(swi["最新价"], errors="coerce") / pd.to_numeric(swi["昨收盘"], errors="coerce")) - 1) * 100
ind_pct = dict(zip(swi["指数名称"], swi["pct"].round(2)))
up_ind_cnt = int((swi["pct"] > 0.005).sum())
down_ind_cnt = int((swi["pct"] < -0.005).sum())
flat_ind_cnt = int(len(swi) - up_ind_cnt - down_ind_cnt)
REF_IND = {r["name"]: r for r in REF["industries"]}
industries = []
for _, r in swi.iterrows():
    name = r["指数名称"]
    pct = round(r["pct"], 2)
    ri = REF_IND.get(name)

    def roll(old, pct=pct):
        return None if old is None else round(((1 + old / 100) * (1 + pct / 100) - 1) * 100, 2)

    industries.append({"name": name, "pct": pct,
                       "r5": roll(ri.get("r5")) if ri else None, "r10": roll(ri.get("r10")) if ri else None,
                       "r20": roll(ri.get("r20")) if ri else None, "r60": roll(ri.get("r60")) if ri else None,
                       "r120": roll(ri.get("r120")) if ri else None, "r250": roll(ri.get("r250")) if ri else None,
                       "flow": DB_ROWS.get(name)})
industries = sorted(industries, key=lambda x: -x["pct"])

heat_rows = {r["name"]: r for r in REF["sw_heat_5d"]["rows"]}
sw_heat = []
for name in [r["name"] for r in REF["sw_heat_5d"]["rows"]]:
    hr = heat_rows[name]
    old_days = hr["days"]
    today_pct = ind_pct.get(name)
    if today_pct is None or old_days is None:
        sw_heat.append({"name": name, "days": None, "sum5": None, "d5": None})
        continue
    new_days = old_days[1:] + [today_pct]
    v = 1.0
    for d in new_days[-5:]:
        v *= (1 + d / 100)
    d5 = round((v - 1) * 100, 2)
    sw_heat.append({"name": name, "days": new_days, "sum5": d5, "d5": d5})
sw_heat = sorted(sw_heat, key=lambda x: -(x["d5"] if x["d5"] is not None else -999))

heat_src = (f"sw_hist_31正常链(REF六日序列+当日申万官网拼接)·行业pct=申万官网当日收盘；行业flow=数据宝《资金流向日报》12-25行业表"
            f"（stcn 4396317·{DB_IN_N}行业净流入/{DB_OUT_N}行业净流出·主力合计{DB_MAIN}亿·申万一级口径，与东财/THS口径不同不可混加）")

# ---------- 4. 五风格代理 ----------
sst = pd.read_csv(f"{OUT}/sw_style.csv")
sst["pct"] = (pd.to_numeric(sst["最新价"], errors="coerce") / pd.to_numeric(sst["昨收盘"], errors="coerce") - 1) * 100
style_map = dict(zip(sst["指数名称"], sst["pct"].round(2)))
PROXY_TODAY = {"金融": ind_pct.get("银行"), "稳定": style_map.get("低市净率指数"),
               "消费": ind_pct.get("食品饮料"), "周期": ind_pct.get("石油石化"),
               "成长": style_map.get("高市盈率指数")}
REF_STYLE = {s["name"]: s for s in REF.get("citics_styles", [])}
citics = []
for style_name in ["金融", "稳定", "消费", "周期", "成长"]:
    rs = REF_STYLE.get(style_name)
    hist = rs["hist"][:] if rs else []
    if PROXY_TODAY.get(style_name) is not None and hist:
        hist = hist + [[TODAY, round(hist[-1][1] * (1 + PROXY_TODAY[style_name] / 100), 4)]]
    closes = [v for _, v in hist]

    def ret(n, closes=closes):
        i = max(len(closes) - 1 - n, 0)
        return round((closes[-1] / closes[i] - 1) * 100, 2)

    citics.append({"name": style_name, "code": rs.get("code", "") if rs else "",
                   "r5": ret(5), "r30": ret(30), "r60": ret(60), "r250": ret(250),
                   "hist": hist[-250:], "pct": round((closes[-1] / closes[-2] - 1) * 100, 2),
                   "proxy": hist[-1][0] == TODAY})
kp_last_date = "2026-11-09"
n_proxy_pts = sum(1 for s in citics if s["hist"][-1][0] > kp_last_date)

# ---------- 5. 宽基6指数 ----------
BROAD = [("sh000016", "上证50"), ("sh000300", "沪深300"), ("sh000905", "中证500"),
         ("sz399371", "国证价值"), ("sz399370", "国证成长"), ("sh000852", "中证1000")]
broad = []
for code, nm in BROAD:
    h = pd.read_csv(f"{OUT}/hist_{code}.csv")
    h["close"] = pd.to_numeric(h["close"], errors="coerce")
    h2 = h.dropna(subset=["close"]).tail(251)
    hist = [[str(d)[:10], float(c)] for d, c in zip(h2["date"], h2["close"])]
    closes = h2["close"].tolist()

    def ret(n, closes=closes):
        i = max(len(closes) - 1 - n, 0)
        return round((closes[-1] / closes[i] - 1) * 100, 2)

    broad.append({"name": nm, "pct": round((closes[-1] / closes[-2] - 1) * 100, 2),
                  "r5": ret(5), "r20": ret(20), "r60": ret(60), "r250": ret(250), "hist": hist[-250:]})

# ---------- 6. 涨跌停池 ----------
zt_raw = pd.read_csv(f"{OUT}/zt_pool.csv")
zt = zt_raw[zt_raw["涨跌幅"] > 0].copy()
ZT_RAW_N = int(len(zt_raw))
zt["lb"] = pd.to_numeric(zt["连板数"], errors="coerce")
lb_max = int(zt["lb"].max())
lb_stocks = zt[zt["lb"] == lb_max]["名称"].tolist()
lb_dist = {str(lv): int((zt["lb"] == lv).sum()) for lv in range(1, 12) if int((zt["lb"] == lv).sum()) > 0}
ind_top = zt["所属行业"].value_counts().head(8).to_dict()
zhaban_touched = int((pd.to_numeric(zt["炸板次数"], errors="coerce") > 0).sum())
zhaban_total = int(pd.to_numeric(zt["炸板次数"], errors="coerce").fillna(0).sum())
seal_early = int(pd.to_numeric(zt["首次封板时间"], errors="coerce").apply(lambda t: pd.notna(t) and t < 100000).sum())
seal_afternoon = int(pd.to_numeric(zt["首次封板时间"], errors="coerce").apply(lambda t: pd.notna(t) and t >= 130000).sum())
zbgc_cnt = int(len(pd.read_csv(f"{OUT}/zb_pool.csv")))
seal_rate = round(len(zt) / (len(zt) + zbgc_cnt) * 100, 1)

# ---------- 7. 两融（T+1 固定取 12-24） ----------
me = json.load(open(f"{OUT}/margin_em.json", encoding="utf-8"))
me_sorted = sorted([r for r in me if r["date"] <= MD], key=lambda r: r["date"])
me_map = {m["date"]: m for m in me_sorted}
sse_rows = list(csv.reader(open(f"{OUT}/margin_sse.csv")))[1:]
sse_map = {str(r[0]).zfill(8): round(int(r[1]) / 1e8, 1) for r in sse_rows if len(r) > 1 and str(r[1]).isdigit()}
sse_map = {f"{k[:4]}-{k[4:6]}-{k[6:]}": v for k, v in sse_map.items()}

margin_dates = [r["date"] for r in me_sorted[-5:]]
margin_series = []
for dd in margin_dates:
    tot = me_map[dd]["rzye"]
    sv = sse_map.get(dd)
    margin_series.append({"date": dd[5:].replace("-", "/"), "sse": sv,
                          "szse": round(tot - sv, 1) if sv else None, "total": round(tot, 1)})
margin_delta = round(me_map[MD]["rzjme"], 1)
v0 = me_map[MD]["rzye"]
idx_md = [i for i, r in enumerate(me_sorted) if r["date"] == MD][0]
v20 = me_sorted[max(0, idx_md - 20)]["rzye"]
margin_d20 = round((v0 / v20 - 1) * 100, 2)
margin_streak = [(r["date"][5:], r["rzjme"]) for r in me_sorted if r["date"] >= "2026-12-01"]
rzrq_total = me_map[MD]["rzrqye"]
sse_md = sse_map.get(MD)
szse_md = round(v0 - sse_md, 1) if sse_md else None

# ---------- 8. ETF ----------
etf = pd.read_csv(f"{OUT}/etf_sina.csv")
etf["amt_yi"] = pd.to_numeric(etf["成交额"], errors="coerce") / 1e8
etf = etf.dropna(subset=["amt_yi"])


def is_broad(n):
    return any(k in str(n) for k in ["沪深300", "中证500", "中证1000", "中证2000", "中证A500",
                                     "上证50", "科创板", "创业板", "科创50", "中证100"])


wide = etf[etf["名称"].apply(is_broad)]
wide_amt = round(wide["amt_yi"].sum(), 0)
wide_pct = round(wide_amt / total_amt * 100, 2)
etf_top = [{"name": r["名称"], "amt": round(r["amt_yi"], 1), "pct": round(float(r["涨跌幅"]), 2)}
           for _, r in etf.sort_values("amt_yi", ascending=False).head(14).iterrows()]

# ---------- 9. 汪汪队（12-27 补跑·沪深份额均已至 12-25，全口径单日） ----------
ww = json.load(open(f"{OUT}/etf_wangwang.json", encoding="utf-8"))
wwt = ww["today"]
etf_tracker = {"core_net": wwt["net_subscription_core_yi"], "all_net": wwt["net_subscription_all_yi"],
               "amt": wwt["turnover_yi"],
               "top": [[e["name"], e["net"]] for e in wwt["top_subscription"][:6]],
               "base_date": ww.get("base_date"), "gap_days": ww.get("base_gap_trading_days"),
               "timing_note": "T+1补跑全口径（12-27采集时沪深ETF份额均已更新至12-25，基准20261224→20261225单日差分）",
               "note": ""}

# ---------- 10. 北向（12-25 圣诞节港股休市·沪深股通暂停交易） ----------
RB = REF["northbound"]
northbound = {
    "amt": RB.get("amt"), "today_amount": 0, "today_ratio": 0.0,
    "top_sh": [], "top_sz": [], "as_of": TODAY, "approx": False,
    "days": (RB.get("days") or []),
    "note": ("2026-12-25为圣诞节，港股休市，沪深股通（北向）暂停交易，当日北向成交额为0（通道关闭，非净卖出信号），"
             "A股为纯内资博弈；日度曲线保留至最近交易日12-24（成交额1249.13亿）以避免休市0值扭曲刻度。"
             "口径: 北向『成交净买额』2024-08后官方停披露→成交额≠净买入。")
}

# ---------- 11. 个股主力（腾讯口径） ----------
stock_flow = {"in": [], "out": [], "in_count": int((_zljlr > 1e4).sum()),
              "out_count": int((_zljlr < -1e4).sum()),
              "note": ("腾讯个股口径主力净额(zljlr·单笔大单以上汇总)机器排序。数据宝31行业表口径全市场主力-375.97亿（5进/26出）；"
                       "另数据宝Wind口径《主力资金》稿（4396817）称净流入超1亿33只（N羲禾13.21亿/盛和资源7.05/启明星辰6.99居首）、"
                       "净流出超1亿逾100只（东方海洋/蓝色光标/中际旭创净流出均超5亿）——与腾讯/数据宝表口径不同，不混加"),
              "stcn_stocks": None}
_rank = a.assign(m=_zljlr)
for _, r in _rank.nlargest(6, "m")[["name", "m"]].iterrows():
    stock_flow["in"].append([r["name"], round(float(r["m"]) / 1e4, 2)])
for _, r in _rank.nsmallest(6, "m")[["name", "m"]].iterrows():
    stock_flow["out"].append([r["name"], round(float(r["m"]) / 1e4, 2)])

# ---------- 12. THS行业口径 ----------
t1 = pd.read_csv(f"{OUT}/ths_flow_d1.csv")
t3 = pd.read_csv(f"{OUT}/ths_flow_d3.csv")
t5 = pd.read_csv(f"{OUT}/ths_flow_d5.csv")
t1["n1"] = pd.to_numeric(t1["净额"], errors="coerce")
ELE = ["半导体", "元件", "消费电子", "光学光电子", "电子化学品", "其他电子"]
ele_today = round(t1[t1["行业"].isin(ELE)]["n1"].sum(), 2)
ele_detail = {r["行业"]: round(float(r["n1"]), 2) for _, r in t1[t1["行业"].isin(ELE)].iterrows()}
ths_top = t1.sort_values("n1", ascending=False)[["行业", "n1"]].head(8).values.tolist()
ths_bot = t1.sort_values("n1")[["行业", "n1"]].head(8).values.tolist()
ths_cont = []
for _, r in t1.iterrows():
    nm = r["行业"]
    r3 = t3[t3["行业"] == nm]
    r5 = t5[t5["行业"] == nm]
    if len(r3) and len(r5):
        ths_cont.append({"name": nm, "d0": round(r["n1"], 2),
                         "d1": round(r["n1"], 2),
                         "d3": round(float(pd.to_numeric(r3["净额"], errors="coerce").iloc[0]) / 3, 2),
                         "d5": round(float(pd.to_numeric(r5["净额"], errors="coerce").iloc[0]) / 5, 2)})
ths_sum = round(t1["n1"].sum(), 2)

# ---------- 13. 概念 ----------
tc = pd.read_csv(f"{OUT}/ths_concept_flow.csv")
tc["n1"] = pd.to_numeric(tc["净额"], errors="coerce")
hot_concepts = [{"name": r["行业"], "value": round(r["n1"], 2)} for _, r in tc.sort_values("n1", ascending=False).head(10).iterrows()]
cold_concepts = [{"name": r["行业"], "value": round(r["n1"], 2)} for _, r in tc.sort_values("n1").head(3).iterrows()]
concept_matrix = [dict(x) for x in hot_concepts]

# ---------- 14. 量能分位 ----------
hist = REF.get("turnover_pct", {}).get("hist", [])
hist_val = [v for _, v in hist if v]
allv = hist_val + [total_amt]
n = len(allv)
percentile = round(sum(1 for v in allv if v <= total_amt) / n * 100, 1)
ma20 = round(sum(allv[-20:]) / min(20, len(allv)))
p90 = sorted(allv)[int(n * 0.9)]
p10 = sorted(allv)[int(n * 0.1)]
med = sorted(allv)[n // 2]
lt10_days = sum(1 for _, v in (hist[-9:] + [["12/25", total_amt]]) if v and v < 14990)  # 粗略由分位文本另述

FF = json.load(open(f"{OUT}/fund_flow_em.json", encoding="utf-8"))
FT = FF.get("today") or {}
FF_DAYS = FF.get("days") or []
FF_MAIN = FT.get("main")

CALC = {
    "indices": indices, "ext": ext, "amt_yi": total_amt, "up": up, "dn": dn, "flat": flat,
    "sw_today": sw_today,
    "market": {"turnover_total": round(total_amt / 10000, 2), "turnover_delta": total_amt - yesterday_amt,
               "up": up, "down": dn, "flat": flat, "up_ratio": round(up / (up + dn + flat) * 100, 2),
               "up_count_stcn": DB_BREADTH.get("up"), "down_count_stcn": DB_BREADTH.get("down"),
               "limit_up": int(len(zt)), "limit_down": int(len(pd.read_csv(f"{OUT}/dt_pool.csv"))),
               "limit_down_pool_em": len(pd.read_csv(f"{OUT}/dt_pool.csv")),
               "limit_down_names": [f"{x['名称']}({round(float(x['涨跌幅']), 2)}%)" for _, x in pd.read_csv(f"{OUT}/dt_pool.csv").head(30).iterrows()],
               "limit_up_machine": lu_machine, "up_ind_cnt": up_ind_cnt,
               "note": ""},
    "industries": industries, "sw_heat": sw_heat,
    "sw_heat_dates": REF["sw_heat_5d"]["dates"][1:] + ["12/25"], "heat_src": heat_src,
    "citics_styles": citics, "proxy_today": PROXY_TODAY, "kp_last_date": kp_last_date, "n_proxy_pts": n_proxy_pts,
    "broad_styles": broad, "main_net_tx": main_net_tx, "main_in_tx": main_in_tx, "main_out_tx": main_out_tx,
    "zt": {"count": int(len(zt)), "max_lb": lb_max, "max_lb_stock": "、".join(lb_stocks), "lb_dist": lb_dist,
           "industry_top": ind_top, "zhaban_touched": zhaban_touched, "zhaban_total": zhaban_total,
           "seal_early": seal_early, "seal_afternoon": seal_afternoon, "seal_rate": seal_rate,
           "zbgc_count": zbgc_cnt, "zt_raw_n": ZT_RAW_N,
           "lb6": zt[zt["lb"] == 6]["名称"].tolist(), "lb4": zt[zt["lb"] == 4]["名称"].tolist(),
           "lb3": zt[zt["lb"] == 3]["名称"].tolist(), "lb2": zt[zt["lb"] == 2]["名称"].tolist()},
    "dt": {"count": dt_count_machine, "pool_em": len(pd.read_csv(f"{OUT}/dt_pool.csv")),
           "names": [f"{n_}({p}%)" for n_, p in a[a["zdf"] <= -9.9].sort_values("zdf")[["name", "zdf"]].values.tolist()][:25],
           "pool_names": pd.read_csv(f"{OUT}/dt_pool.csv")[["名称", "涨跌幅", "所属行业", "连续跌停"]].values.tolist()},
    "fund_flow_today": {"main": DB_MAIN if DB_MAIN is not None else main_net_tx,
                        "main_pct": round((DB_MAIN if DB_MAIN is not None else main_net_tx) / total_amt * 100, 2),
                        "main_stcn": DB_MAIN, "main_em": FF_MAIN, "main_em_pct": FT.get("main_pct"),
                        "super": FT.get("super"), "super_pct": FT.get("super_pct"),
                        "big": FT.get("big"), "big_pct": FT.get("big_pct"),
                        "mid": FT.get("mid"), "mid_pct": FT.get("mid_pct"),
                        "small": FT.get("small"), "small_pct": FT.get("small_pct"),
                        "main_in": main_in_tx, "main_out": -main_out_tx, "splits": DB_SPLITS},
    "fund_flow_days": FF_DAYS,
    "stcn_flow": {"main": DB_MAIN, "inflow_n": DB_IN_N, "outflow_n": DB_OUT_N, "breadth": DB_BREADTH,
                  "splits": DB_SPLITS, "src": DB.get("source"), "title": DB.get("title")},
    "margin": {"latest_date": MD, "rzye": v0, "rzrq_total": rzrq_total, "delta": margin_delta,
               "d20": margin_d20, "streak": margin_streak, "sse": sse_md, "szse": szse_md},
    "margin_series": margin_series,
    "etf_top": etf_top, "etf_wide": {"amt": wide_amt, "pct": wide_pct},
    "etf_tracker": etf_tracker, "northbound": northbound, "stock_flow": stock_flow,
    "hot_concepts": hot_concepts, "cold_concepts": cold_concepts, "concept_matrix": concept_matrix,
    "ths_cont": ths_cont, "ths_top": ths_top, "ths_bot": ths_bot, "ths_sum": ths_sum,
    "ele_ths": ele_today, "ele_detail": ele_detail, "up_ind_cnt": up_ind_cnt,
    "down_ind_cnt": down_ind_cnt, "flat_ind_cnt": flat_ind_cnt,
    "names": NAMES,
    "turnover_pct": {"today": total_amt, "today_sw": sw_today, "percentile": percentile,
                     "median": med, "p90": p90, "p10": p10, "ma20": ma20, "n": n,
                     "caliber": "全A(含北交所), 样本与页面hist序列同源(REF拼接+今日)",
                     "hist": hist[-242:] + [["12/25", total_amt]]},
}

json.dump(CALC, open(f"{OUT}/_calc.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
print("OK _calc.json")
print("indices:", [(i["name"], i["close"], i["pct"]) for i in indices])
print("ext:", ext)
print("amt total/sw/delta/up/dn/flat/ratio:", total_amt, sw_today, total_amt - yesterday_amt, up, dn, flat, CALC["market"]["up_ratio"])
print("percentile/ma20/p10/med:", percentile, ma20, p10, med)
print("industry up/down/flat:", up_ind_cnt, down_ind_cnt, flat_ind_cnt, "top5", [(i["name"], i["pct"]) for i in industries[:5]], "bot5", [(i["name"], i["pct"]) for i in industries[-5:]])
print("main em/tx/stcn:", FF_MAIN, main_net_tx, DB_MAIN, "five:", FT.get("super"), FT.get("big"), FT.get("mid"), FT.get("small"))
print("margin 12-24:", v0, margin_delta, rzrq_total, margin_d20, "sse/szse", sse_md, szse_md, "series", margin_series)
print("citics:", [(s["name"], s["pct"], s["r5"], s["r60"], s["r250"]) for s in citics])
print("broad:", [(b["name"], b["pct"], b["r5"], b["r20"]) for b in broad])
print("zt max/lb2/lb3:", lb_max, lb_stocks, "seal", seal_rate, "sw_heat top3", [(r["name"], r["d5"]) for r in sw_heat[:3]], "bot3", [(r["name"], r["d5"]) for r in sw_heat[-3:]])
