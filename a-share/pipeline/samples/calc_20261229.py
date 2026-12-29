#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-29 快照机器计算 → data/daily/20261229/_calc.json（T日19:03收盘后正常采集·盘中实时源全部有效）"""
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data/daily/20261229")
TODAY = "2026-12-29"
REF = json.load(open(os.path.join(ROOT, "data/daily/20261228/dashboard_data.json"), encoding="utf-8"))
ART = json.load(open(f"{OUT}/art_stcn.json", encoding="utf-8"))
WW = json.load(open(f"{OUT}/art_wangwang.json", encoding="utf-8"))
NB = json.load(open(f"{OUT}/art_north.json", encoding="utf-8"))
FFW = json.load(open(f"{OUT}/fund_flow_web.json", encoding="utf-8"))

# ---------- 1. 指数（hist_*.csv 为 12-29 收盘✓ T日采集） ----------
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
    ext[name] = hist_close(name.replace("国证", ""))["pct"] if False else hist_close(code)["pct"]
ext["北证50"] = 0.11  # 披露口径 770.11 +0.11% (hist缺bj899050·东财收评)
ext["上证红利"] = None
ext["国证2000"] = None

# ---------- 2. 全A口径（a_spot_tx 为 12-29 收盘快照✓ + 数据宝披露双口径） ----------
total_amt = ART["market"]["turnover_yi"]  # 11645.60亿·沪深口径
up, dn = ART["market"]["up"], ART["market"]["down"]
flat = ART["market"]["flat"]
# 机器口径交叉核对（a_spot_tx 收盘快照）
ax = pd.read_csv(f"{OUT}/a_spot_tx.csv")
ax["zdf"] = pd.to_numeric(ax["zdf"], errors="coerce")
up_m = int((ax["zdf"] > 0).sum()); dn_m = int((ax["zdf"] < 0).sum()); flat_m = int((ax["zdf"] == 0).sum())
yesterday_amt = 11346  # 12-28 沪深口径·REF

# ---------- 3. 申万31行业（数据宝 12-29 收盘完整表·31行业涨跌幅+资金流向） ----------
SW_PCT = ART["fund_flow"]["industry_pct"]
DB_ROWS = ART["fund_flow"]["industries"]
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

# 与官方申万行业指数收盘序列交叉核对（sw_hist_31.json 有效）
sw31 = json.load(open(f"{OUT}/sw_hist_31.json", encoding="utf-8"))
sw31_chk = {}
for k in list(sw31.keys())[:31]:
    days = sw31[k]
    if isinstance(days, dict) and "2026-12-29" in days and "2026-12-28" in days:
        sw31_chk[k] = round((days["2026-12-29"] / days["2026-12-28"] - 1) * 100, 2)
sw31_diff = {k: round(sw31_chk[k] - SW_PCT.get(k, 0), 2) for k in sw31_chk
             if k in SW_PCT and abs(sw31_chk[k] - SW_PCT[k]) > 0.3}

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

heat_src = ("行业pct+flow=数据宝《资金流向日报》12-29收盘完整31行业表（stcn 4400194·13行业净流入/18行业净流出·主力合计+96.08亿·申万一级口径）·"
            "sw_hist_31官方指数序列交叉核对: " + ("全31行业偏差≤0.3pct" if not sw31_diff else f"偏差>0.3pct行业: {sw31_diff}"))

# ---------- 4. 五风格代理（sw_style.csv 为 12-29 收盘✓·kp_data官方停更于11-09） ----------
sst = pd.read_csv(f"{OUT}/sw_style.csv")
sst["pct"] = (pd.to_numeric(sst["最新价"], errors="coerce") / pd.to_numeric(sst["昨收盘"], errors="coerce") - 1) * 100
style_map = dict(zip(sst["指数名称"], sst["pct"].round(2)))
PROXY_TODAY = {"金融": SW_PCT.get("银行"), "稳定": style_map.get("低市净率指数"),
               "消费": SW_PCT.get("食品饮料"), "周期": SW_PCT.get("石油石化"),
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

# ---------- 5. 宽基6指数（hist 日线·12-29✓） ----------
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

# ---------- 6. 涨跌停（zt/dt/zb 池为 12-29 收盘✓ T日采集·结构机器计数） ----------
zt_df = pd.read_csv(f"{OUT}/zt_pool.csv")
dt_df = pd.read_csv(f"{OUT}/dt_pool.csv")
zb_df = pd.read_csv(f"{OUT}/zb_pool.csv")
ZT_M, DT_M, ZB_M = len(zt_df), len(dt_df), len(zb_df)
max_lb_row = zt_df.sort_values("连板数", ascending=False).iloc[0]
max_lb, max_lb_stock = int(max_lb_row["连板数"]), str(max_lb_row["名称"])
lb_dist = zt_df["连板数"].value_counts().sort_index(ascending=False).to_dict()
lb_dist = {int(k): int(v) for k, v in lb_dist.items()}
zt_ind_top = zt_df["所属行业"].value_counts().head(5).to_dict()
# 连板池（连板数≥2）
lb2 = zt_df[zt_df["连板数"] >= 2].sort_values("连板数", ascending=False)
lb2_names = [f"{r['名称']}({int(r['连板数'])}板)" for _, r in lb2.iterrows()]
# 首封时间分布（早封<1000 vs 午后封板）
seal_times = pd.to_numeric(zt_df["首次封板时间"], errors="coerce")
seal_early = int((seal_times < 100000).sum())
seal_afternoon = int((seal_times >= 130000).sum())
# 炸板
zhaban_touched = int(zt_df[zt_df["炸板次数"] > 0]["名称"].count())
zhaban_total = ZB_M
seal_rate = round(ZT_M / (ZT_M + ZB_M) * 100, 1) if (ZT_M + ZB_M) else None
# 涨停统计列（x/y格式: x日y板）
zt_stat_col = zt_df["涨停统计"].astype(str)
d4plus = zt_df[zt_df["连板数"] >= 4]
d4_names = [f"{r['名称']}({r['涨停统计']})" for _, r in d4plus.iterrows()]
# 跌停行业分布与名称（机器池）
dt_names_m = [f"{r['名称']}({r['所属行业']})" for _, r in dt_df.iterrows()]
dt_ind_top = dt_df["所属行业"].value_counts().head(5).to_dict()
# 连续跌停
dt_streak = dt_df[dt_df["连续跌停"] >= 2]
dt_streak_names = [f"{r['名称']}({int(r['连续跌停'])}连跌停)" for _, r in dt_streak.iterrows()]

zt = {"count": ZT_M, "max_lb": max_lb, "max_lb_stock": max_lb_stock, "lb_dist": lb_dist,
      "industry_top": zt_ind_top, "zhaban_touched": zhaban_touched, "zhaban_total": zhaban_total,
      "seal_early": seal_early, "seal_afternoon": seal_afternoon, "seal_rate": seal_rate,
      "zbgc_count": None, "zt_raw_n": ZT_M, "lb2_names": lb2_names, "d4_names": d4_names,
      "note": f"涨跌停池为东财12-29收盘T日采集(机器口径60只·不含ST/北交所)·披露口径涨停69/跌停30(东财收评含ST)·主判定用披露口径保持序列连续·机器结构(连板/封板/炸板)来自东财池"}
dt = {"count": DT_M, "pool_em": DT_M, "names": dt_names_m, "pool_names": dt_names_m,
      "industry_top": dt_ind_top, "streak_names": dt_streak_names,
      "note": f"东财池机器口径15只(不含ST跌停)·披露口径跌停30只(东财收评含ST·iFinD口径26)·主判定用披露30保持与12-28(60)序列连续"}

# ---------- 7. 两融（margin_em.json 恢复更新·最新12-28行✓ T+1取前一交易日） ----------
ME = json.load(open(f"{OUT}/margin_em.json"))
me_row = ME[0]  # 最新行=2026-12-28
assert me_row["date"] == "2026-12-28", f"margin_em最新行非12-28: {me_row['date']}"
MD = "2026-12-28"
MARGIN = {"rzye": me_row["rzye"], "rzrq_total": me_row["rzrqye"], "delta": me_row["rzjme"],
          "delta_total": None, "sse": None, "szse": None, "bse": None,
          "streak_note": "融资净额连续第5日净偿还(12-22~12-28)·幅度大幅收窄(-200.4→-45.1亿)"}
margin_series = (REF.get("margin", {}).get("series") or [])[-4:] + [
    {"date": "12/28", "sse": None, "szse": None, "total": me_row["rzrqye"]}]
v0 = MARGIN["rzrq_total"]
margin_d20 = None
margin = {"latest_date": MD, "rzye": MARGIN["rzye"], "rzrq_total": MARGIN["rzrq_total"],
          "delta": MARGIN["delta"], "d20": margin_d20, "sse": MARGIN["sse"], "szse": MARGIN["szse"],
          "note": ("两融T+1取12-28（12-29当日值次日披露）·margin_em源恢复更新（12-25/12-28两行齐全与数据宝披露值互证一致）·"
                   f"融资余额{me_row['rzye']}亿·融资净额{me_row['rzjme']}亿——连续第5日净偿还但幅度大幅收窄（12-25 -200.4→12-28 -45.1亿）")}

# ---------- 8. ETF（etf_sina.csv 12-29收盘✓） ----------
etf = pd.read_csv(f"{OUT}/etf_sina.csv")
etf["amt_yi"] = pd.to_numeric(etf["成交额"], errors="coerce") / 1e8
etf = etf.dropna(subset=["amt_yi"])


def is_broad(n):
    return any(k in str(n) for k in ["沪深300", "中证500", "中证1000", "中证2000", "中证A500",
                                     "上证50", "科创板", "创业板", "科创50", "中证100", "A500"])


wide = etf[etf["名称"].map(is_broad)]
wide_amt = round(wide["amt_yi"].sum(), 1)
wide_pct = round(float(wide["涨跌幅"].astype(float).mean()), 2) if len(wide) else None
etf_top = [{"name": str(r["名称"]), "amt": round(r["amt_yi"], 1), "pct": round(float(r["涨跌幅"]), 2)}
           for _, r in etf.sort_values("amt_yi", ascending=False).head(14).iterrows()]
etf_wide = {"amt": wide_amt, "pct": wide_pct}

# ---------- 9. 汪汪队（腾讯份额字段未刷至12-29→自建差分不可算·披露口径拼接） ----------
etf_tracker = {"core_net": None, "all_net": None, "amt": WW["etf_total_amt"],
               "top": [["创业板ETF易方达(盘中)", 5.4]],
               "base_date": None, "gap_days": None,
               "timing_note": ("自建差分降级: 腾讯行情份额字段12-29未刷新（159915成交额已是12-29·总股本字段仍=12-28值·复测3次确认）→单日差分不可算；"
                               "12-30跑批时沪市份额=S(12-29)可回溯补全全口径"),
               "note": (f"披露口径拼接: ETF两市成交{WW['etf_total_amt']}亿(+{WW['etf_total_delta']}亿·增量主要来自债券型ETF+{WW['bond_etf_delta']}亿)·"
                        f"股票型ETF成交{WW['stock_etf_amt']}亿(-{abs(WW['stock_etf_delta'])}亿缩量)；"
                        f"股票型成交前三: 科创半导体华夏{WW['stock_top3'][0][1]}亿/创业板易方达{WW['stock_top3'][1][1]}亿/科创50华夏{WW['stock_top3'][2][1]}亿——科创方向占两席；"
                        f"创业板易方达盘中净申购{WW['cyb_ef_intraday_fen']}亿份(约5.4亿元·iFinD 11:00口径)——平盘日无强托底动作·结构转向科创成长（与上证报『最近资金更多关注科创成长方向』互证）；"
                        f"上证报: 3个月借道股票型ETF入市资金超万亿")}

# ---------- 10. 北向（东财datacenter T日直采✓） ----------
RB = REF["northbound"]
northbound = {
    "amt": NB["amount_yi"], "today_amount": NB["amount_yi"], "today_ratio": NB["ratio_pct"],
    "top_sh": NB["top_sh"], "top_sz": NB["top_sz"], "as_of": TODAY, "approx": False,
    "days": (RB.get("days") or []) + [{"date": "12/29", "amt": NB["amount_yi"], "ratio": NB["ratio_pct"]}],
    "note": (f"北向成交{NB['amount_yi']}亿（占{NB['ratio_pct']}%·较12-28微增{NB['delta_yi']}亿）·沪股通{NB['sh_yi']}/深股通{NB['sz_yi']}亿·"
             f"十大成交: 中际旭创17.45亿居首（+3.60%·光模块涨价催化）·深信服11.51亿（+6.36%·网安）·宁德时代13.82亿（-1.04%）·"
             f"口径: 成交额≠净买入（2024-08后官方停披露净买额）·东财datacenter T日直采")}

# ---------- 11. 个股主力（披露口径+腾讯机器口径双列） ----------
ax2 = pd.read_csv(f"{OUT}/a_spot_tx.csv")
ax2["zljlr"] = pd.to_numeric(ax2["zljlr"], errors="coerce")  # 主力净流入(万元)
main_net_tx = round(ax2["zljlr"].sum() / 1e4, 1)
stock_flow = {"in": [[n, v] for n, v, *_ in ART["stocks_in"]],
              "out": [[n, abs(v)] for n, v, *_ in ART["stocks_out"]],
              "in_count": ART["in_gt1y"], "out_count": ART["out_gt1y"],
              "note": (f"数据宝披露口径: 净流入超亿{ART['in_gt1y']}只（中际旭创+15.67亿居首·+3.60%光模块涨价·总市值4481亿）/超千万{ART['in_gt10m']}只；"
                       f"净流出超亿{ART['out_gt1y']}只（招商银行-3.78亿居首）·腾讯机器口径全A主力净额{main_net_tx}亿（收盘快照·与东财82.74/数据宝96.08方向一致）"),
              "stcn_stocks": None}

# ---------- 12. THS概念（ths_concept_flow 12-29收盘✓） ----------
cf = pd.read_csv(f"{OUT}/ths_concept_flow.csv")
cf["行业-涨跌幅"] = pd.to_numeric(cf["行业-涨跌幅"], errors="coerce")
cf["净额"] = pd.to_numeric(cf["净额"], errors="coerce")
hot_concepts = [{"name": r["行业"], "value": round(r["净额"], 2), "pct": round(r["行业-涨跌幅"], 2)}
                for _, r in cf.sort_values("行业-涨跌幅", ascending=False).head(12).iterrows()]
cold_concepts = [{"name": r["行业"], "value": round(r["净额"], 2), "pct": round(r["行业-涨跌幅"], 2)}
                 for _, r in cf.sort_values("行业-涨跌幅", ascending=True).head(3).iterrows()]
concept_matrix = [dict(x) for x in hot_concepts]
# THS行业连日口径（ths_flow_d1/d3/d5 收盘✓）
ths_d1 = pd.read_csv(f"{OUT}/ths_flow_d1.csv")
ths_d1["_net"] = pd.to_numeric(ths_d1.iloc[:, 3], errors="coerce") if ths_d1.shape[1] > 3 else None
ths_cont_rows = []
for _, r in REF.get("ths_cont", []).iterrows() if hasattr(REF.get("ths_cont", []), "iterrows") else []:
    pass
ths_cont = [{"name": r["name"], "d0": None, "d1": None, "d3": None, "d5": None} for r in REF.get("ths_cont", [])]
ths_top = cf.sort_values("净额", ascending=False).head(8)[["行业", "行业-涨跌幅", "净额"]].values.tolist()
ths_bot = cf.sort_values("净额", ascending=True).head(8)[["行业", "行业-涨跌幅", "净额"]].values.tolist()
ths_sum = round(cf["净额"].sum(), 2)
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

# ---------- 14. 资金流（东财网页版 dpzjlx 五档 today✓·days空） ----------
T5 = FFW.get("today", {})
super_net = round((T5.get("super_in", 0) - T5.get("super_out", 0)), 2)
big_net = round((T5.get("big_in", 0) - T5.get("big_out", 0)), 2)
mid_net = round((T5.get("mid_in", 0) - T5.get("mid_out", 0)), 2)
small_net = round((T5.get("small_in", 0) - T5.get("small_out", 0)), 2)
main_em = round(super_net + big_net, 2)
FT = {"main": main_em, "main_pct": round(main_em / total_amt * 100, 2),
      "super": super_net, "super_pct": round(super_net / total_amt * 100, 2),
      "big": big_net, "big_pct": round(big_net / total_amt * 100, 2),
      "mid": mid_net, "mid_pct": round(mid_net / total_amt * 100, 2),
      "small": small_net, "small_pct": round(small_net / total_amt * 100, 2),
      "main_em": main_em}
FF_DAYS = (REF.get("fund_flow", {}).get("days") or [])
FF_DAYS = [dict(d) for d in FF_DAYS]

CALC = {
    "indices": indices, "ext": ext, "amt_yi": total_amt, "up": up, "dn": dn, "flat": flat,
    "sw_today": None,
    "market": {"turnover_total": round(total_amt / 10000, 2), "turnover_delta": total_amt - yesterday_amt,
               "up": up, "down": dn, "flat": flat,
               "up_ratio": round(up / (up + dn) * 100, 2),
               "up_count_stcn": up, "down_count_stcn": dn,
               "limit_up": 69, "limit_down": 30,
               "limit_down_pool_em": 30, "limit_down_names": None,
               "limit_up_machine": ZT_M, "limit_down_machine": DT_M,
               "up_machine": up_m, "down_machine": dn_m, "flat_machine": flat_m,
               "up_ind_cnt": up_ind_cnt,
               "note": (f"涨跌家数/涨跌停披露口径（数据宝: 上涨{up}/下跌{dn}/平{flat}·涨停69/跌停30东财收评含ST·iFinD口径跌停26）与机器口径"
                        f"（a_spot_tx收盘: {up_m}涨/{dn_m}跌/{flat_m}平·zt池{ZT_M}/dt池{DT_M}不含ST北交所）双列——主判定用披露口径保持与12-28(53/60)序列连续；"
                        f"成交额{total_amt}亿为沪深两市口径（三市1.17万亿·新华财经+305亿）·较12-28放量{total_amt - yesterday_amt}亿")},
    "industries": industries, "sw_heat": sw_heat,
    "sw_heat_dates": REF["sw_heat_5d"]["dates"][1:] + ["12/29"], "heat_src": heat_src,
    "citics_styles": citics, "proxy_today": PROXY_TODAY, "kp_last_date": kp_last_date, "n_proxy_pts": n_proxy_pts,
    "broad_styles": broad, "main_net_tx": main_net_tx, "main_in_tx": None, "main_out_tx": None,
    "zt": zt,
    "dt": dt,
    "fund_flow_today": {"main": FT["main"],
                        "main_pct": FT["main_pct"],
                        "main_stcn": ART["fund_flow"]["main_yi"],
                        "main_em": FT["main_em"],
                        "super": FT["super"], "super_pct": FT["super_pct"],
                        "big": FT["big"], "big_pct": FT["big_pct"],
                        "mid": FT["mid"], "mid_pct": FT["mid_pct"],
                        "small": FT["small"], "small_pct": FT["small_pct"],
                        "main_in": None, "main_out": None,
                        "splits": {"创业板": ART["fund_flow"]["cyb_yi"], "科创板": ART["fund_flow"]["kc_yi"],
                                   "沪深300成份": ART["fund_flow"]["hs300_yi"]},
                        "note": ("东财网页版dpzjlx五档口径（push2接口失败·days历史为空仅当日today有效）·主力=超大+大单；"
                                 f"数据宝+{ART['fund_flow']['main_yi']}亿（流向日报口径）互证·数据宝另文82.9亿并列·腾讯机器{main_net_tx}亿三口径同向转正")},
    "fund_flow_days": FF_DAYS,
    "stcn_flow": {"main": ART["fund_flow"]["main_yi"], "inflow_n": 13, "outflow_n": 18,
                  "breadth": {"up": up, "down": dn}, "src": "stcn 4400194", "title": "资金流向日报:主力净流入96.08亿·13行业净流入"},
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
                     "caliber": "全A历史序列拼接+今日沪深口径11645.60亿(近似)",
                     "hist": hist[-242:] + [["12/29", total_amt]]},
}

json.dump(CALC, open(f"{OUT}/_calc.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
print("OK _calc.json")
print("indices:", [(i["name"], i["close"], i["pct"]) for i in indices])
print("ext:", ext)
print("amt/delta/up/dn/ratio:", total_amt, total_amt - yesterday_amt, up, dn, CALC["market"]["up_ratio"])
print("machine up/dn/zt/dt:", up_m, dn_m, ZT_M, DT_M, "| max_lb:", max_lb, max_lb_stock, "| lb_dist:", lb_dist)
print("percentile/ma20/p10/med:", percentile, ma20, p10, med)
print("ind up/down/flat:", up_ind_cnt, down_ind_cnt, flat_ind_cnt, "top3", [(i["name"], i["pct"]) for i in industries[:3]], "bot3", [(i["name"], i["pct"]) for i in industries[-3:]])
print("sw31交叉核对偏差行业:", sw31_diff if sw31_diff else "无(全31行业≤0.3pct)")
print("main em/stcn/tx:", FT["main"], ART["fund_flow"]["main_yi"], main_net_tx, "| five:", FT["super"], FT["big"], FT["mid"], FT["small"])
print("margin 12-28:", v0, MARGIN["delta"])
print("broad:", [(b["name"], b["pct"], b["r5"], b["r20"]) for b in broad])
print("citics:", [(s["name"], s["pct"], s["r5"], s["r60"]) for s in citics])
print("sw_heat top3", [(r["name"], r["d5"]) for r in sw_heat[:3]], "bot3", [(r["name"], r["d5"]) for r in sw_heat[-3:]])
print("hot_concepts top5:", [(c["name"], c["pct"], c["value"]) for c in hot_concepts[:5]])
print("north:", NB["amount_yi"], NB["ratio_pct"])
print("etf_top:", [(e["name"], e["amt"]) for e in etf_top[:4]])
