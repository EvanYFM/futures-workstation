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
EB = json.load(open(os.path.join(OUT, "external_benchmarks.json"), encoding="utf-8")) if os.path.exists(os.path.join(OUT, "external_benchmarks.json")) else {}

DATE_DASH = f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}"

# ---------------- 1. ext_benchmarks ----------------
P = EB.get("percentile_stats", {})
EO = (EB.get("sources") or {}).get("etf_official", {})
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
        "official_net_yi": round(sz_net + sh_net, 2),
        "summary_site_net_yi": round((EO.get("summary") or {}).get("all_net_yi") or 0, 2),
        "sz_net_yi": sz_net,
        "sh_net_yi": sh_net,
        "official_trade_date": DATE,
        "coverage": (EO.get("summary") or {}).get("coverage"),
        "ratio": round((EO.get("summary") or {}).get("ratio") or 0, 2),
        "top": [{"name": x.get("name"), "net": round(x["net_yi"], 2),
                 "tail_ratio": round(x.get("tail_ratio") or 0, 3),
                 "ratio": round(x.get("ratio") or 0, 3), "huijin_yi": x.get("huijin_yi")} for x in top],
        "days30": EO.get("days30", []),
        "note": "",
    },
}
# 按实际 prev_share_date 判定沪市是否已披露 T 日份额（避免补跑/次日跑时误写「沪市为T-1」）
_sh_all_t = bool(sh) and all(str(x.get("prev_share_date")) in (PREV, DATE) for x in sh if x.get("net_yi") is not None)
if _sh_all_t:
    ext["etf_official"]["note"] = (
        "官方披露份额差分·逐项加总：沪深 items 的 prev_share_date 均为 %s（即 T-1 基准日），对应 基准→%s 单日差分，属当日 T 日全口径——"
        "沪%d只%+.2f亿 + 深%d只%+.2f亿 = 合计%+.2f亿（逐项加总覆盖%d只）。"
        "站方 summary.all_net_yi=%.2f亿仅覆盖其口径内%d只，两者覆盖范围不同，并列展示不混加。"
        % (PREV, DATE, len(sh), sh_net, len(sz), sz_net, sz_net + sh_net, len(sh) + len(sz),
           (EO.get("summary") or {}).get("all_net_yi") or 0, (EO.get("summary") or {}).get("coverage") or 0))
else:
    ext["etf_official"]["note"] = (
        "官方披露份额差分·逐项加总。深市%d只基准为前一交易日→T日加总%+.2f亿；沪市部分 prev_share_date 早于前一交易日（含 T-1 份额），"
        "故 official_net_yi 仅计可确认的深市当日口径；全量差分参考（沪%+.2f+深%+.2f=%+.2f亿）含沪市滞后项，不单独作为当日全口径。站方 summary.all_net_yi=%.2f亿（覆盖%d只）。"
        % (len(sz), sz_net, sh_net, sz_net, sz_net + sh_net,
           (EO.get("summary") or {}).get("all_net_yi") or 0, (EO.get("summary") or {}).get("coverage") or 0))
FB = ext["futures_basis"]
if FB:
    ext["futures_basis"]["note"] = (
        "年化贴水率%%（正=贴水·负=升水）·主力合约（站方口径244交易日年化）·260日序列分位——"
        + " / ".join("%s %.2f%%(%.1f分位)" % (k, v.get("today", 0), v.get("rank_pct", 0)) for k, v in FB.items() if isinstance(v, dict)))

# 外部三站全失败保护（2026-12-29）：无官方明细且无期指贴水时继承前值并标注，避免空结构破坏键契约
if not items and not P.get("basis"):
    ext = dict(REF.get("ext_benchmarks") or {})
    ext["asof"] = DATE_DASH
    ext["note"] = "本期未取：外部三站（涨跌停分位/期指贴水/ETF官方明细）403·按节流规则不重试·继承前一交易日值，仅作参考不作当日判定依据"
    print("NOTE: 外部三站全失败·ext_benchmarks 继承 %s 值并标注" % PREV)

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

# 行业字段（flow 仅数据宝口径；pct 为申万官网口径）
_st = C.get("stcn_flow") or {}
_db_main = _st.get("main")
_db_in_n = _st.get("inflow_n")
_db_out_n = _st.get("outflow_n")
if _db_main is not None:
    FLOW_SRC = "数据宝《资金流向日报》%s（%s行业净流入/%s行业净流出·申万一级flow）" % (
        DATE[4:6] + "-" + DATE[6:], _db_in_n, _db_out_n)
    for r in data.get("industries", []):
        r["src"] = "数据宝"
        r["pct_src"] = "申万官网"
        r["flow_src"] = FLOW_SRC
else:
    FLOW_SRC = "数据宝《资金流向日报》当日未发布或限流未取得（flow=—不估填）·涨跌pct为申万官网口径"
    for r in data.get("industries", []):
        r["src"] = "申万官网(涨跌)"
        r["pct_src"] = "申万官网"
        r["flow_src"] = FLOW_SRC

# 两融
mg = data.setdefault("margin", {})
cm = C.get("margin", {})
mem_path = os.path.join(OUT, "margin_em.json")
if os.path.exists(mem_path):
    me = json.load(open(mem_path, encoding="utf-8"))
    # 口径修正（2026-12-29）：两融固定 T+1 取前一交易日行（TA规则2026-10-19确认），不得用当日已披露行覆盖
    import datetime as _dt
    _want_day = _dt.date.fromisoformat(DATE[:4] + "-" + DATE[4:6] + "-" + DATE[6:])
    _cand = _want_day - _dt.timedelta(days=1)
    _t1 = None
    while _cand >= _want_day - _dt.timedelta(days=10):
        _ds = _cand.isoformat()
        _t1 = next((r for r in me if (r.get("date") or "")[:10] == _ds and r.get("rzye") is not None), None)
        if _t1:
            break
        _cand -= _dt.timedelta(days=1)
    _today_row = next((r for r in me if (r.get("date") or "")[:10] == _want_day.isoformat() and r.get("rzye") is not None), None)
    if _t1:
        mg["latest_date"] = _t1["date"]
        mg["rzye"] = _t1["rzye"]
        mg["today_note"] = ("融资余额%.1f亿（T+1·%s值·含北交所）·当日净额%+.1f亿·两融余额%.1f亿·d20 %.2f%%"
                            % (_t1["rzye"], _t1["date"], _t1["rzjme"], _t1["rzrqye"], cm.get("d20") or 0))
        if _today_row:
            mg["t0_disclosed"] = {"date": _today_row["date"], "rzye": _today_row["rzye"],
                                  "rzjme": _today_row["rzjme"], "rzrq_total": _today_row.get("rzrqye")}
            print("NOTE: 两融T+1取%s（%.1f亿）·当日%s已披露值单列t0_disclosed（净额%+.1f亿）"
                  % (_t1["date"], _t1["rzjme"], _today_row["date"], _today_row["rzjme"]))
    else:
        print("NOTE: margin_em 无T-1行·保留 assemble 披露值")

# 市场
mk = data.setdefault("market", {})
mk["total_amt"] = mk.get("turnover_total", C.get("amt_yi"))
up, dn, fl = mk.get("up", 0), mk.get("down", 0), mk.get("flat", 0)
if up + dn + fl:
    mk["flat_ratio"] = round(fl / (up + dn + fl) * 100, 2)
    mk["narrative"] = ("涨跌家数%d/%d（红盘率%.2f%%）·全A成交%s亿·涨停%d（东财池）/跌停%d（东财池）·上涨行业%d/31"
                       % (up, dn, round(up / (up + dn + fl) * 100, 2), mk.get("total_amt"),
                          mk.get("limit_up", 0), mk.get("limit_down_pool_em", 0), mk.get("up_ind_cnt", 0)))

# 风格制度（申万代理口径）：仅当 assemble 未写入时兜底生成，禁止覆盖 assemble 的当日结论
CIT = {s["name"]: s for s in C.get("citics_styles", [])}
sr = data.setdefault("style_regime", {})
if CIT:
    order = sorted(CIT.items(), key=lambda kv: -(kv[1].get("pct") or -99))
    sr.setdefault("regime", "风格当日排序: " + " > ".join("%s%+.2f%%" % (k, v.get("pct") or 0) for k, v in order))
    sr.setdefault("conclusion", ("申万风格代理当日：%s；60日维度 %s"
                                 % (" / ".join("%s%+.2f%%" % (k, v.get("pct") or 0) for k, v in CIT.items()),
                                    " / ".join("%s%+.2f%%" % (k, v.get("r60") or 0) for k, v in CIT.items()))))
sr.setdefault("note", "风格判定基于当日宽基/风格指数与申万风格指数代理；中信五风格官方序列停更后由代理点替代")
if not sr.get("report") or len(sr.get("report")) < 2:
    sr["report"] = [{"body": "窗口=30/60日"},
                    {"body": ("更新至%s（kp官方hist仍停更·当日为申万风格代理点：%s）"
                              % (DATE_DASH, " / ".join("%s→%+.2f%%" % (k, (v.get("pct") or 0)) for k, v in CIT.items())))}]

# 量能极值说明
tp_ = data.setdefault("turnover_pct", {})
if "extreme_note" not in tp_:
    tp_["extreme_note"] = ("样本%s日（中位%s亿·p90 %s亿）——今日%s亿·分位%s%%，较昨%s亿；>10%%=AI硬件闸门，>20%%=总仓第2批前置"
                           % (tp_.get("n"), tp_.get("median"), tp_.get("p90"), tp_.get("today"),
                              tp_.get("percentile"), (tp_.get("today") or 0) - (tp_.get("prev_amt") or 0)))

# 个股主力（腾讯 zljlr 汇总口径与数据宝个股段分开标注，严禁混写来源）
csf = C.get("stock_flow", {})
sf = data.setdefault("stock_flow", {})
_stk_db = (csf.get("stcn_stocks") or {}) if csf else {}
if csf:
    sf["in_gt1y"] = csf.get("in_count")
    sf["out_gt1y"] = csf.get("out_count")
    if _stk_db.get("in_total") is not None:
        sf["src"] = ("in/out榜=腾讯个股主力净额(zljlr)汇总（净流入超亿%s只/净流出超亿%s只）；"
                     "数据宝个股段并列：净流入%d只/超亿%d只、净流出超亿%d只（口径不同不可混加）"
                     % (csf.get("in_count"), csf.get("out_count"),
                        _stk_db.get("in_total"), _stk_db.get("in_gt1y"), _stk_db.get("out_gt1y")))
    else:
        sf["src"] = ("in/out榜=腾讯个股主力净额(zljlr)汇总（净流入超亿%s只/净流出超亿%s只）；数据宝个股段当日未取得"
                     % (csf.get("in_count"), csf.get("out_count")))

# 资金流 today 补充字段
fft = data.get("fund_flow", {}).get("today", {})
if fft:
    fft.setdefault("main_stcn2", fft.get("main_stcn", fft.get("main")))
    fft.setdefault("main_stcn_pct", fft.get("main_pct"))
    fft.setdefault("tail_main", None)
    fft.setdefault("tail_hs300", None)
    fft.setdefault("main_in_note", "main_in/out=腾讯个股口径汇总；东财五档见 fetch_fund_flow_ak.py")

# ---------------- 2b. 渲染契约数据增强（2026-12-23 B组） ----------------
import pandas as _pd2

# 宽基补 r30（模板展示 30D）
for _b in data.get("broad_styles", []):
    _h = _b.get("hist") or []
    if len(_h) >= 31 and _h[0][1]:
        _c0, _c1 = float(_h[-1][1]), float(_h[-31][1])
        if _c1:
            _b["r30"] = round((_c0 / _c1 - 1) * 100, 2)

# fund_flow.days 统一补 main_em（东财全A口径），供近5日柱图同口径使用
_em_map = {}
_ff_em_p = os.path.join(OUT, "fund_flow_em.json")
if os.path.exists(_ff_em_p):
    try:
        _fe = json.load(open(_ff_em_p, encoding="utf-8"))
        for _d in (_fe.get("days") or []):
            if _d.get("date") is not None and _d.get("main") is not None:
                _em_map[_d["date"]] = _d["main"]
    except Exception:
        pass
for _d in (data.get("fund_flow") or {}).get("days", []):
    if _d.get("main_em") is None and _d.get("date") in _em_map:
        _d["main_em"] = _em_map[_d["date"]]
    _d.setdefault("main_em", None)

# ths_cont 全量行业（原代码只取流入前24且把5日均除以3、缺 d3/d5）
_t1p, _t3p, _t5p = (os.path.join(OUT, f"ths_flow_d{k}.csv") for k in (1, 3, 5))
if all(os.path.exists(x) for x in (_t1p, _t3p, _t5p)):
    _t1 = _pd2.read_csv(_t1p)
    _t3 = _pd2.read_csv(_t3p)
    _t5 = _pd2.read_csv(_t5p)
    _m3 = dict(zip(_t3["行业"], _pd2.to_numeric(_t3["净额"], errors="coerce")))
    _m5 = dict(zip(_t5["行业"], _pd2.to_numeric(_t5["净额"], errors="coerce")))
    _cont = []
    for _, _r in _t1.iterrows():
        _nm = _r["行业"]
        _v0 = _pd2.to_numeric(_pd2.Series([_r["净额"]]), errors="coerce").iloc[0]
        _v3, _v5 = _m3.get(_nm), _m5.get(_nm)
        if _v3 is None or _v5 is None or any(_pd2.isna(x) for x in (_v0, _v3, _v5)):
            continue
        _d0, _d3, _d5 = round(float(_v0), 2), round(float(_v3) / 3, 2), round(float(_v5) / 5, 2)
        _st_val = 3 if (_d0 > 0 and _d3 > 0 and _d5 > 0) else (-3 if (_d0 < 0 and _d3 < 0 and _d5 < 0) else 0)
        _cont.append({"name": _nm, "d0": _d0, "d1": _d0, "d3": _d3, "d5": _d5, "streak": _st_val})
    data["ths_cont"] = _cont

# limit_pool：跌停展示统一东财池口径，机器口径并列；附真封板率字段
# ETF 成交榜剔除货币型后重取 TOP14（与榜名口径一致）
_etf_p = os.path.join(OUT, "etf_sina.csv")
if os.path.exists(_etf_p):
    try:
        _et = _pd2.read_csv(_etf_p)
        _et["_amt"] = _pd2.to_numeric(_et["成交额"], errors="coerce") / 1e8
        _mw = ("货币", "日利", "添益", "保证金")
        _et = _et[~_et["名称"].astype(str).apply(lambda _n: any(k in _n for k in _mw))].dropna(subset=["_amt"])
        data["etf_top"] = [{"name": r["名称"], "amt": round(float(r["_amt"]), 1), "pct": round(float(r["涨跌幅"]), 2)}
                            for _, r in _et.sort_values("_amt", ascending=False).head(14).iterrows()]
    except Exception:
        pass

LPd = data.setdefault("limit_pool", {})
_lp_em_n = (data.get("market") or {}).get("limit_down_pool_em")
if _lp_em_n is not None:
    LPd["dt_pool_em"] = int(_lp_em_n)
    LPd["dt_count"] = int(_lp_em_n)
LPd["dt_count_machine"] = int(C.get("dt", {}).get("count") or LPd.get("dt_count") or 0)
_pool_np = []
for _row in (C.get("dt", {}).get("pool_names") or []):
    try:
        _pool_np.append("%s(%.2f%%)" % (_row[0], float(_row[1])))
    except Exception:
        continue
if _pool_np:
    LPd["dt_names_machine"] = LPd.get("dt_names") or []
    LPd["dt_names"] = _pool_np
_zb_p = os.path.join(OUT, "zb_pool.csv")
if os.path.exists(_zb_p):
    try:
        _zbgc_n = int(len(_pd2.read_csv(_zb_p)))
        LPd["zbgc_count"] = _zbgc_n
        _ztc = LPd.get("zt_count") or 0
        if _ztc + _zbgc_n > 0:
            LPd["seal_rate_real"] = round(_ztc / (_ztc + _zbgc_n) * 100, 1)
    except Exception:
        pass

# ---------------- 2c. 跨市场自动排雷与共振评分（2026-12-24 起每日自动执行） ----------------
_cr_script = os.path.join(HERE, "cross_resonance.py")
_cr_json = os.path.join(OUT, "cross_resonance.json")
if os.path.exists(_cr_script):
    import subprocess as _sp, sys as _sys
    try:
        _cp = _sp.run([_sys.executable, _cr_script, DATE], capture_output=True, text=True,
                      timeout=300, encoding="utf-8", errors="replace")
        print((_cp.stdout or "").strip())
        if _cp.returncode != 0:
            print("WARN cross_resonance 非0退出: " + (_cp.stderr or "")[-200:])
    except Exception as _e:
        print("WARN cross_resonance 调用异常: %s" % _e)
if os.path.exists(_cr_json):
    try:
        data["cross_resonance"] = json.load(open(_cr_json, encoding="utf-8"))
    except Exception as _e:
        print("WARN cross_resonance.json 读取失败: %s" % _e)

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
        for _it in o:
            s |= keys_of(_it, pre + "[]")
    return s


DYN = ("industries[].name", "zt_industry_top", "lb_dist", "hot_concepts", "cold_concepts",
       "concept_matrix", "ths_cont", "attribution", "days30", "hist")
kc, kr = keys_of(data), keys_of(REF)
missing = [m for m in sorted(kr - kc) if not any(x in m for x in DYN)]
print("patch %s | 参照 %s | 字段 CUR=%d REF=%d | 结构性缺失=%d" % (DATE, PREV, len(kc), len(kr), len(missing)))
for m in missing[:20]:
    print("   MISS", m)
print("ext_benchmarks: asof=%s 官方逐项: 深%.2f/沪%+.2f" % (ext["asof"], sz_net, sh_net))
if missing:
    sys.exit(1)
