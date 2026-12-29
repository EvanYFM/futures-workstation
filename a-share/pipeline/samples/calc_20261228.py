#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-28 快照机器计算 → data/daily/20261228/_calc.json（12-29 日间补跑·盘中实时源弃用·披露值拼接）"""
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data/daily/20261228")
TODAY = "2026-12-28"
REF = json.load(open(os.path.join(ROOT, "data/daily/20261225/dashboard_data.json"), encoding="utf-8"))
ART = json.load(open(f"{OUT}/art_stcn.json", encoding="utf-8"))
WW = json.load(open(f"{OUT}/art_wangwang.json", encoding="utf-8"))
NB = json.load(open(f"{OUT}/art_north.json", encoding="utf-8"))
FFW = json.load(open(f"{OUT}/fund_flow_web.json", encoding="utf-8"))

# ---------- 1. 指数（hist_*.csv 历史日线·12-28 收盘✓；index_spot_sina 为 12-29 盘中实时→弃用） ----------
def hist_close(code):
    h = pd.read_csv(f"{OUT}/hist_{code}.csv")
    h["close"] = pd.to_numeric(h["close"], errors="coerce")
    h = h.dropna(subset=["close"])
    r = h.iloc[-1]
    p = h.iloc[-2]
    return {"close": round(float(r["close"]), 2), "pct": round((float(r["close"]) / float(p["close"]) - 1) * 100, 2),
            "high": round(float(r["high"]), 2), "low": round(float(r["low"]), 2),
            "prev": round(float(p["close"]), 2)}

indices = []
for code, name in [("sh000001", "上证指数"), ("sz399001", "深证成指"), ("sz399006", "创业板指"), ("sh000688", "科创50")]:
    d = hist_close(code)
    indices.append({"name": name, **d})
ext = {}
for code, name in [("sh000016", "上证50"), ("sh000300", "沪深300"), ("sh000905", "中证500"),
                   ("sh000852", "中证1000"), ("sz399370", "国证成长"), ("sz399371", "国证价值")]:
    ext[name] = hist_close(code)["pct"]
ext["北证50"] = None  # hist_bj899050 缺失·本期未取
ext["上证红利"] = None
ext["国证2000"] = None

# ---------- 2. 全A口径（a_spot_tx 为 12-29 盘中实时→弃用·改数据宝披露） ----------
total_amt = ART["market"]["turnover_yi"]  # 11346亿·沪深口径
up, dn = ART["market"]["up"], ART["market"]["down"]
flat = 0
yesterday_amt = 12350  # 12-25 全A(含北交所)·REF口径

# ---------- 3. 申万31行业（数据宝 12-28 收盘完整表·31行业涨跌幅+资金流向） ----------
DB_ROWS = ART["fund_flow"]["industries"]
SW_PCT = {"通信": 1.34, "公用事业": 0.69, "电力设备": 0.57, "商贸零售": -0.55, "建筑材料": 1.50, "食品饮料": -0.53,
          "机械设备": 0.22, "煤炭": 0.32, "美容护理": 0.05, "房地产": -0.88, "环保": 0.19, "社会服务": -1.37,
          "建筑装饰": 0.44, "农林牧渔": -1.37, "钢铁": 1.28, "非银金融": 0.06, "交通运输": 0.57, "银行": 0.20,
          "基础化工": -0.09, "医药生物": -0.68, "综合": -0.15, "汽车": -1.59, "石油石化": 0.49, "传媒": -1.34,
          "国防军工": 0.72, "有色金属": -0.94, "纺织服饰": -1.08, "计算机": -1.24, "轻工制造": -0.45,
          "电子": -0.97, "家用电器": -0.86}
REF_IND = {r["name"]: r for r in REF["industries"]}
industries = []
for name, pct in SW_PCT.items():
    ri = REF_IND.get(name)

    def roll(old, pct=pct):
        return None if old is None else round(((1 + old / 100) * (1 + pct / 100) - 1) * 100, 2)

    industries.append({"name": name, "pct": pct,
                       "r5": roll(ri.get("r5")) if ri else None, "r10": roll(ri.get("r10")) if ri else None,
                       "r20": roll(ri.get("r20")) if ri else None, "r60": roll(ri.get("r60")) if ri else None,
                       "r120": roll(ri.get("r120")) if ri else None, "r250": roll(ri.get("r250")) if ri else None,
                       "flow": DB_ROWS.get(name)})
industries = sorted(industries, key=lambda x: -x["pct"])
up_ind_cnt = sum(1 for v in SW_PCT.values() if v > 0.005)
down_ind_cnt = sum(1 for v in SW_PCT.values() if v < -0.005)
flat_ind_cnt = 31 - up_ind_cnt - down_ind_cnt

heat_rows = {r["name"]: r for r in REF["sw_heat_5d"]["rows"]}
sw_heat = []
for name in [r["name"] for r in REF["sw_heat_5d"]["rows"]]:
    hr = heat_rows[name]
    old_days = hr["days"]
    today_pct = SW_PCT.get(name)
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

heat_src = ("行业pct+flow=数据宝《资金流向日报》12-28收盘完整31行业表（stcn 4398501·11行业净流入/20行业净流出·主力合计-97.49亿·申万一级口径）·"
            "sw_industry.csv为12-29盘中实时已弃用")

# ---------- 4. 五风格代理（申万风格指数 sw_style.csv 为盘中实时→今日点缺·沿用REF序列） ----------
citics = [dict(s) for s in REF["citics_styles"]]
PROXY_TODAY = {s["name"]: None for s in citics}
kp_last_date = "2026-11-09"
n_proxy_pts = 0

# ---------- 5. 宽基6指数（hist 日线·12-28✓） ----------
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

# ---------- 6. 涨跌停（zt/dt 池为 12-29 盘中→弃用·收盘值用披露口径） ----------
ZT_N, DT_N = 53, 60  # 名禹资产/东财收评口径·收盘
zt = {"count": ZT_N, "max_lb": None, "max_lb_stock": None, "lb_dist": None,
      "industry_top": None, "zhaban_touched": None, "zhaban_total": None,
      "seal_early": None, "seal_afternoon": None, "seal_rate": None, "zbgc_count": None, "zt_raw_n": ZT_N,
      "note": "涨跌停池接口采于12-29盘中(实时)→结构明细本期未取·收盘家数用披露口径(涨停53/跌停60)"}
dt = {"count": DT_N, "pool_em": DT_N, "names": None, "pool_names": None,
      "note": "同上·东财池收盘口径跌停60只"}

# ---------- 7. 两融（margin_em.json 源停更于08-17→弃用·12-25值用数据宝披露） ----------
MD = "2026-12-25"
MARGIN = {"rzye": 21755.94, "rzrq_total": 22047.62, "delta": -89.58, "delta_total": -89.82,
          "sse": 11650.63, "szse": 10325.48, "bse": 71.52, "streak_note": "融资余额连续4日减少"}
margin_series = (REF.get("margin", {}).get("series") or [])[-4:] + [
    {"date": "12/25", "sse": 11650.63, "szse": 10325.48, "total": 22047.62}]
v0 = MARGIN["rzrq_total"]
margin_d20 = None  # 20日序列含缺失日·不强行计算
margin = {"latest_date": MD, "rzye": MARGIN["rzye"], "rzrq_total": MARGIN["rzrq_total"],
          "delta": MARGIN["delta"], "d20": margin_d20, "sse": MARGIN["sse"], "szse": MARGIN["szse"],
          "note": ("两融T+1取12-25（12-28为周一·当日两融次日披露）·margin_em源停更→改用数据宝披露值"
                   "（两融余额22047.62亿·融资净额-89.58亿·连续第4日减少）")}

# ---------- 8. ETF（etf_sina 盘中→弃用·披露值） ----------
etf_top = [{"name": "创业板ETF易方达", "amt": 122.0, "pct": 0.23},
           {"name": "中证500ETF嘉实", "amt": 75.25, "pct": 0.42},
           {"name": "科创半导体ETF华夏", "amt": None, "pct": None},
           {"name": "科创50ETF华夏", "amt": None, "pct": None}]
etf_wide = {"amt": None, "pct": None}

# ---------- 9. 汪汪队（份额库 12-15~12-25 断档·单日差分不可算→披露值拼接） ----------
ITEMS = [i for i in WW["items"] if i[1] is not None]
disclosed_sum = round(sum(i[1] for i in ITEMS), 1)
etf_tracker = {"core_net": disclosed_sum, "all_net": None,
               "amt": None,
               "top": [[i[0], i[1]] for i in sorted(ITEMS, key=lambda x: -x[1])[:6]],
               "base_date": None, "gap_days": None,
               "timing_note": "披露值拼接口径（财联社/新浪基金/上证报）·非自建差分",
               "cum_1211_1228": 1424.7,
               "note": (f"自建份额库12-15~12-25断档（接手期数据在另一工作区）·12-28单日差分不可算；"
                        f"改用披露口径：ETF整体净申购238.80亿（股票型188.61/宽基型204.56）·"
                        f"已披露核心池12只合计约+{disclosed_sum}亿（中证500嘉实+68.94亿居首·份额+27.07亿份）；"
                        f"自建跨期差分12-11→12-28累计+1424.7亿与Choice「9-28以来净流入1.03万亿」方向互证")}

# ---------- 10. 北向（东财披露·12-28 完整） ----------
RB = REF["northbound"]
northbound = {
    "amt": NB["amount_yi"], "today_amount": NB["amount_yi"], "today_ratio": NB["ratio_pct"],
    "top_sh": NB["top_sh"], "top_sz": NB["top_sz"], "as_of": TODAY, "approx": False,
    "days": (RB.get("days") or []) + [{"date": "12/28", "amt": NB["amount_yi"], "ratio": NB["ratio_pct"]}],
    "note": ("北向成交1431.76亿（占12.62%·较12-24放量182.63亿）·沪股通691.78/深股通739.97·"
             "宁德时代19.52亿居首·口径: 成交额≠净买入（2024-08后官方停披露净买额）")}

# ---------- 11. 个股主力（披露口径） ----------
stock_flow = {"in": [[n, v] for n, v, *_ in ART["stocks_in"]],
              "out": [[n, abs(v)] for n, v in ART["stocks_out"]],
              "in_count": 41, "out_count": 52,
              "note": ("数据宝披露口径：净流入超亿元41只（神州信息+8.34亿居首·涨停10.04%）；"
                       "净流出超亿元52只（招商银行-4.66亿居首）·腾讯个股口径为盘中实时已弃用"),
              "stcn_stocks": None}

# ---------- 12. THS/概念（盘中实时→本期未取） ----------
ths_cont = [{"name": r["name"], "d0": None, "d1": None, "d3": None, "d5": None} for r in REF.get("ths_cont", [])]
ths_top, ths_bot, ths_sum = None, None, None
hot_concepts = [{"name": r["name"], "value": None} for r in REF.get("hot_concepts", [])[:10]]
cold_concepts = [{"name": r["name"], "value": None} for r in REF.get("cold_concepts", [])[:3]]
concept_matrix = [dict(x) for x in hot_concepts]
ele_ths, ele_detail = None, {}

# ---------- 13. 量能分位 ----------
hist = REF.get("turnover_pct", {}).get("hist", [])
hist_val = [v for _, v in hist if v]
allv = hist_val + [total_amt]
n = len(allv)
percentile = round(sum(1 for v in allv if v <= total_amt) / n * 100, 1)
ma20 = round(sum(allv[-20:]) / min(20, len(allv)))
p90 = sorted(allv)[int(n * 0.9)]
p10 = sorted(allv)[int(n * 0.1)]
med = sorted(allv)[n // 2]

# ---------- 14. 资金流（东财网页版 dpzjlx·12-28 五档完整） ----------
days_web = FFW.get("days", [])
FT = next((d for d in days_web if d.get("date") == "12/28"), {})
FF_DAYS = (REF.get("fund_flow", {}).get("days") or []) + [
    {"date": "20261228", "main": FT.get("main"), "super": FT.get("super"), "big": FT.get("big")}]

CALC = {
    "indices": indices, "ext": ext, "amt_yi": total_amt, "up": up, "dn": dn, "flat": flat,
    "sw_today": None,
    "market": {"turnover_total": round(total_amt / 10000, 2), "turnover_delta": total_amt - yesterday_amt,
               "up": up, "down": dn, "flat": flat,
               "up_ratio": round(up / (up + dn) * 100, 2),
               "up_count_stcn": up, "down_count_stcn": dn,
               "limit_up": ZT_N, "limit_down": DT_N,
               "limit_down_pool_em": DT_N, "limit_down_names": None,
               "limit_up_machine": None, "up_ind_cnt": up_ind_cnt,
               "note": ("全A涨跌家数/涨跌停为披露收盘口径（a_spot_tx/zt_pool/dt_pool 采于12-29盘中实时→弃用）；"
                        "成交额11346亿为沪深口径（全A含北交所约1.14万亿·与历史全A口径基本一致）")},
    "industries": industries, "sw_heat": sw_heat,
    "sw_heat_dates": REF["sw_heat_5d"]["dates"][1:] + ["12/28"], "heat_src": heat_src,
    "citics_styles": citics, "proxy_today": PROXY_TODAY, "kp_last_date": kp_last_date, "n_proxy_pts": n_proxy_pts,
    "broad_styles": broad, "main_net_tx": None, "main_in_tx": None, "main_out_tx": None,
    "zt": zt,
    "dt": dt,
    "fund_flow_today": {"main": FT.get("main"),
                        "main_pct": FT.get("main_pct"),
                        "main_stcn": ART["fund_flow"]["main_yi"],
                        "main_em": FT.get("main"),
                        "super": FT.get("super"), "super_pct": FT.get("super_pct"),
                        "big": FT.get("big"), "big_pct": FT.get("big_pct"),
                        "mid": FT.get("mid"), "mid_pct": FT.get("mid_pct"),
                        "small": FT.get("small"), "small_pct": FT.get("small_pct"),
                        "main_in": None, "main_out": None,
                        "splits": {"创业板": ART["fund_flow"]["cyb_yi"], "科创板": ART["fund_flow"]["kc_yi"],
                                   "沪深300成份": ART["fund_flow"]["hs300_yi"]},
                        "note": "东财网页版dpzjlx口径（push2接口三次失败降级）·数据宝-97.49亿互证（口径不同不混加）"},
    "fund_flow_days": FF_DAYS,
    "stcn_flow": {"main": ART["fund_flow"]["main_yi"], "inflow_n": 11, "outflow_n": 20,
                  "breadth": {"up": up, "down": dn}, "src": "stcn 4398501", "title": "资金流向日报:20个行业资金呈净流出"},
    "margin": {"latest_date": MD, "rzye": v0, "rzrq_total": v0, "delta": MARGIN["delta"],
               "d20": margin_d20, "streak": margin.get("streak_note"), "sse": MARGIN["sse"], "szse": MARGIN["szse"],
               "note": margin["note"]},
    "margin_series": margin_series,
    "etf_top": etf_top, "etf_wide": etf_wide,
    "etf_tracker": etf_tracker, "northbound": northbound, "stock_flow": stock_flow,
    "hot_concepts": hot_concepts, "cold_concepts": cold_concepts, "concept_matrix": concept_matrix,
    "ths_cont": ths_cont, "ths_top": ths_top, "ths_bot": ths_bot, "ths_sum": ths_sum,
    "ele_ths": ele_ths, "ele_detail": ele_detail, "up_ind_cnt": up_ind_cnt,
    "down_ind_cnt": down_ind_cnt, "flat_ind_cnt": flat_ind_cnt,
    "names": {},
    "turnover_pct": {"today": total_amt, "today_sw": None, "percentile": percentile,
                     "median": med, "p90": p90, "p10": p10, "ma20": ma20, "n": n,
                     "caliber": "全A(含北交所)历史序列拼接+今日沪深口径11346亿(近似)",
                     "hist": hist[-242:] + [["12/28", total_amt]]},
}

json.dump(CALC, open(f"{OUT}/_calc.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
print("OK _calc.json")
print("indices:", [(i["name"], i["close"], i["pct"]) for i in indices])
print("ext:", ext)
print("amt/delta/up/dn/ratio:", total_amt, total_amt - yesterday_amt, up, dn, CALC["market"]["up_ratio"])
print("percentile/ma20/p10/med:", percentile, ma20, p10, med)
print("ind up/down/flat:", up_ind_cnt, down_ind_cnt, flat_ind_cnt, "top3", [(i["name"], i["pct"]) for i in industries[:3]], "bot3", [(i["name"], i["pct"]) for i in industries[-3:]])
print("main web/stcn:", FT.get("main"), ART["fund_flow"]["main_yi"], "five:", FT.get("super"), FT.get("big"), FT.get("mid"), FT.get("small"))
print("margin 12-25:", v0, MARGIN["delta"], MARGIN["sse"], MARGIN["szse"])
print("broad:", [(b["name"], b["pct"], b["r5"], b["r20"]) for b in broad])
print("sw_heat top3", [(r["name"], r["d5"]) for r in sw_heat[:3]], "bot3", [(r["name"], r["d5"]) for r in sw_heat[-3:]])
print("etf_tracker top:", etf_tracker["top"][:3], "disclosed_sum:", disclosed_sum)
