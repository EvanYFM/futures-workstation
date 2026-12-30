#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-29 assemble: _calc.json + REF(12-28) → _assembled_skeleton.json（T日正常采集·机器结构有效）"""
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data/daily/20261229")
C = json.load(open(f"{OUT}/_calc.json", encoding="utf-8"))
REF = json.load(open(os.path.join(ROOT, "data/daily/20261228/dashboard_data.json"), encoding="utf-8"))

TP = C["turnover_pct"]
M = C["market"]
MG = C["margin"]
Z = C["zt"]
DT = C["dt"]
FT = C["fund_flow_today"]
ST = C["stcn_flow"]
WW = C["etf_tracker"]
NB = C["northbound"]
DB_SP = ST.get("splits") or {}

yesterday_amt = REF["turnover_pct"]["today"]
delta_amt = M["turnover_delta"]
delta_pct = round(delta_amt / yesterday_amt * 100, 2)

IND_FLOW_MAP = {i["name"]: i["flow"] for i in C["industries"]}


def ind_flow(k):
    v = IND_FLOW_MAP.get(k)
    return f"{v:+.2f}" if v is not None else "—"


series = json.load(open(os.path.join(ROOT, "data/participants/participant_series.json"), encoding="utf-8"))
ds = series["dates"]


def tail(a, n):
    a = list(a or [])
    return a[-n:] if len(a) >= n else [None] * (n - len(a)) + a


def last_valid(a, default=None):
    for v in reversed(list(a or [])):
        if v is not None:
            return v
    return default


chart = {"dates": ds[-60:], "div_excess": tail(series.get("div_excess"), 60),
         "small_excess": tail(series.get("small_excess"), 60),
         "margin_chg": tail(series.get("margin_chg"), 60), "market": tail(series.get("market"), 60)}
external = {"dates": ds[-90:], "us10y": tail(series.get("us10y_level"), 90),
            "usdcny_chg": tail(series.get("usdcny_chg"), 90)}
DIV20 = round(series["div_excess"][-1], 2)   # 6.32（12-29·回落）
DIV60 = 14.53                                # collect_participants stdout 实测 div_excess_60d=14.53
US10Y = last_valid(series["us10y_level"])    # 5.04
USDC = round(last_valid(series["usdcny_chg"]), 2)
us_idx = max(i for i, v in enumerate(series["us10y_level"]) if v is not None)
US10Y_DATE = ds[us_idx]

FB_STR = "本期未取（三站403·节流不重试·继承前值参考）"
FB_DATE = "2026-12-25"

# 行业文本
IND_UP = "/".join(f"{i['name']}{i['pct']:+.2f}%" for i in C["industries"] if i["pct"] > 0.005)
IND_BOT = "/".join(f"{i['name']}{i['pct']:+.2f}%" for i in sorted(C["industries"], key=lambda z: z["pct"])[:8])
DB_IND = sorted([i for i in C["industries"] if i["flow"] is not None], key=lambda z: -z["flow"])
DB_IN_STR = "/".join(f"{i['name']}{i['flow']:+.2f}" for i in DB_IND if i["flow"] > 0)
DB_OUT_STR = "/".join(f"{i['name']}{i['flow']:+.2f}" for i in sorted(DB_IND, key=lambda z: z["flow"])[:7])

CUR_SH = C["indices"][0]["close"]
REF_UP_RATIO = REF["market"]["up_ratio"]
REF_AMT = REF["turnover_pct"]["today"]

HEAT_TOP = [(r["name"], r["d5"]) for r in C["sw_heat"][:4]]
HEAT_BOT = [(r["name"], r["d5"]) for r in C["sw_heat"][-3:]]

# ---------- 归因追加行 ----------
# ---------- 归因表（2026-12-30月度化改造·TA确认: 制度期保持+每月1行当月滚动更新+日度存档不渲染） ----------
# 当月(12月)月度累计统计——月度口径对趋势交易者有研判价值
_dec_days = [x for x in REF["fund_flow"]["days"] if x["date"].startswith("12/")]
C["dec_main_em_sum"] = round(sum(x["main"] for x in _dec_days), 1)
C["dec_main_stcn_sum"] = round(sum(x["main_stcn"] for x in _dec_days if x.get("main_stcn") is not None), 1)
_me = json.load(open(os.path.join(OUT, "margin_em.json"), encoding="utf-8"))
C["dec_margin_sum"] = round(sum(r["rzjme"] for r in _me if r["date"] >= "2026-12-01"), 1)
_dec_tp = [x[1] for x in REF["turnover_pct"]["hist"] if x[0].startswith("12/")] + [TP["today"]]
C["dec_amt_min"], C["dec_amt_max"] = min(_dec_tp), max(_dec_tp)
import pandas as _pd
def _m_pct(code):
    h = _pd.read_csv(os.path.join(OUT, f"hist_{code}.csv"))
    h["close"] = _pd.to_numeric(h["close"], errors="coerce")
    nov = h[h["date"] <= "2026-11-30"].iloc[-1]["close"]
    return round((h.iloc[-1]["close"] / nov - 1) * 100, 2)
C["dec_sh_pct"], C["dec_cyb_pct"], C["dec_kc50_pct"] = _m_pct("sh000001"), _m_pct("sz399006"), _m_pct("sh000688")
# 结构: 宏观制度期5行 + 月度行(2026-11已定稿/2026-12进行中每日重写) —— 日度行移入 attribution_daily 存档
_old_attr = [dict(r) for r in REF["participants"]["attribution"]]
def _is_daily(p):
    return len(p) == 10 and p[4] == "-" and p[7] == "-"  # YYYY-MM-DD
attr_base = [r for r in _old_attr if not _is_daily(r["period"])]          # 制度期+已定稿月度行
attr_daily = [r for r in _old_attr if _is_daily(r["period"])]             # 历史日度行→存档
# 当日日度行也存档(保留完整日度明细供回查·不渲染)
_today_daily = {
    "period": "2026-12-29",
    "title": f"微涨普涨·主力转正·网安主线爆发（四条件0/4·边际三改善·东财跌停{M['limit_down']}只披露口径）",
    "who": f"超大单进场（东财+{FT['main_em']}亿·超大+{FT['super']}主导/数据宝+{ST['main']}亿/腾讯+{C['main_net_tx']}亿三口径转正——12月以来首次）·政策资金结构转向科创成长 vs 中单-95.42亿撤出·杠杆净偿还收窄",
    "evidence": f"沪指+0.25%·量能{TP['today']}亿分位{TP['percentile']}%·红盘率{M['up_ratio']}%·计算机+52.21亿双居首·涨停{M['limit_up']}/跌停{M['limit_down']}·北向1439.37亿",
    "move": "主力三口径转正(2日确认纪律第1日)·网安板块级爆发(天融信4连板·政策三连击)·电子+22.20亿转正第1日·汪汪队结构转向科创成长",
}
attr_daily.append(_today_daily)
# 当月(12月)月度行——每日重写: 月度累计统计对趋势交易者有研判价值
attribution = attr_base + [{
    "period": "2026-12（进行中·更新至12-29）",
    "title": "12月主线：科技重挫→防御抱团→地量磨底·月末主力转正（月线待收官）",
    "who": (f"<b>超大单月累计净流出{C['dec_main_em_sum']}亿（东财口径21日）/数据宝口径{C['dec_main_stcn_sum']}亿（13日覆盖）——月度级别撤退·但12-29单日转正+82.74亿</b>·"
            f"<b>杠杆温和去化: 两融月净额{C['dec_margin_sum']}亿·融资余额21870.3→21600.1亿</b>·"
            f"<b>政策资金月末连续承接: 12-25周800亿+12-28披露净申购238.80亿·结构从沪深300转向科创成长</b>·"
            f"<b>防御主导: 食品饮料月+4.58%/银行+2.62%领涨=红利与消费抱团</b>"),
    "evidence": (f"<b>指数月度: 上证{C['dec_sh_pct']}%·创业板{C['dec_cyb_pct']}%·科创50{C['dec_kc50_pct']}%——成长月线重挫·权重相对抗跌</b>·"
                 f"<b>行业月度: 食品饮料+4.58%/交通运输+2.86%/银行+2.62%领涨 vs 通信-17.06%/电子-15.60%/综合-9.81%垫底——科技月度双杀·高低切换完成</b>·"
                 f"<b>量能: 月内区间{C['dec_amt_min']}~{C['dec_amt_max']}亿·下半月连续地量（分位0.4%~2.5%为主·12-29为0.8%）</b>·"
                 f"<b>四条件: 月内0/4~2/4震荡·12-21以来持续0/4·月末三个「第1日」计数（主力/电子/计算机转正）</b>"),
    "move": (f"<b>月内剧本: 12-01~02普涨修复→12-04放量下跌防御抱团→12-07~25地量锯齿（四条件持续0/4·AI硬件三段撤退执行完毕）→12-28地量汪汪队扫货→12-29主力转正·网安爆发</b>·"
             f"<b>趋势判断（对中长期趋势交易者）: ①月线级别「成长退潮·防御接管」确认——通信/电子月跌15%+与食品饮料/银行月涨=年内最剧烈的高低切换 ②主力月净流出3182亿但月末单日转正·杠杆去化收窄——出清尾声候选·待2027-01验证「主力回+杠杆稳」组合 ③月末网安主线板块级爆发（政策催化明确）为跨年主线候选 ④12-31收官定稿后月度行冻结·1月开新行</b>"),
}]

# ---------- 昨日复核（12-28五卡预设 → 12-29收盘验证） ----------
yesterday_review = {
    "title": "昨日（12-28）研判复核",
    "source": "2026-12-28快照 calls + 预设触发器（12-29 T日收盘数据机器复核）",
    "items": [
        {"cond": "① 总仓·强化防御信号维持（预设「跌停<20+量能>10%+主力转正三者齐备才评估降级」）",
         "status": f"△ 维持但改善显著：三前置达成1/3——主力转正✓（三口径+82.74/96.08/78.9亿·12月以来首次）·跌停✗（30只·60→30收敛一半但仍>20线）·量能✗（0.8%·连续第12日<10%）——强化防御维持·「空方动能衰减」由12-28候选转为准确认",
         "evidence": f"<b>跌停{M['limit_down']}只（12-28为60→收敛30只）·涨停{M['limit_up']}家（53→69）·红盘率{REF_UP_RATIO}%→{M['up_ratio']}%·量能{TP['today']}亿分位{TP['percentile']}%（止跌回升+{delta_amt}亿）</b>"},
        {"cond": "② AI硬件回补关闭·第15次验证（预设「电子资金连续2日正+量能>10%才重启」）",
         "status": "✓ 关闭正确但出现拐点信号：电子+22.20亿转正第1日（12-28为-36.53亿）·量能0.8%未开闸→回补维持关闭；「电子转正+主力转正」双信号12月以来首次同现——计数开始·若12-30电子再正且量能开闸→回补评估重启",
         "evidence": f"<b>电子数据宝{ind_flow('电子')}亿（-36.53→+22.20·由流出首转为流入第3）·申万电子+0.92%·中际旭创+15.67亿居个股流入首（+3.60%·800G光模块现货涨价10%/1.6T涨25-30%催化）·但量能分位{TP['percentile']}%远低于10%闸门</b>"},
        {"cond": "③ AI应用/网安观察（预设「计算机资金连续第2日正+≥4板梯队」升级条件）",
         "status": "△ 升级条件计数第1日：计算机+52.21亿转正（12-28为-19.61亿流出第2→今日流入第1）·天融信4连板（10天6板·≥4板梯队达成）·网安板块级爆发（奇安信/启明星辰/中新赛克/盛邦安全等20+股涨停·THS网络安全概念资金+52.93亿）——「计算机资金连续2日正」计数第1日·12-30若再正→试错评估条件达成",
         "evidence": "<b>计算机行业+2.45%双居首（31行业第1）·数据宝资金+52.21亿居首·THS后量子密码+7.55%/网络安全+4.86%（概念资金+52.93亿）·政策催化: 工行/农行/建行2027网安支出+10~15%+银企直连遭AI入侵事件+《人工智能法(草案)》初审</b>"},
        {"cond": "④ 汽车链·维持观察不追（12-28判定「退潮确认」）",
         "status": "✗ 部分证伪：汽车+1.17%·资金+12.96亿转正（12-28为-11.87亿流出）——「退潮确认」被当日反弹质疑·但单日转正无连续性（12-24曾试错失败）→维持观察·待连续性验证",
         "evidence": "<b>汽车行业+1.17%（31行业第6）·数据宝资金+12.96亿（流入第5）·机器人概念活跃（日发精机2连板/光洋股份/南方精工涨停）为板块内新催化</b>"},
        {"cond": "⑤ 金融红利底仓·价滞量缩警示（预设「20日超额回落至+5%以下→恢复减配评估」）",
         "status": "△ 警示路径兑现中：红利20日超额8.07%→6.32%（回落1.75pct·未破+5%线）·但银行当日+0.93%价涨·资金+1.08亿转正（12-28价滞量缩）——底仓延续·拥挤度回落进行时·若破+5%触发减配评估",
         "evidence": f"<b>红利20日超额+{DIV20}%（12-28 +8.07→回落1.75pct）·60日{DIV60}%·银行+0.93%（5日仍+2.95%居热力首）·数据宝银行资金+1.08亿（-7.79→转正）·招商银行主力-3.78亿居个股流出首（连续2日遭兑现）</b>"},
    ],
    "other_checks": [
        {"item": "12-28预设「量能回升+主力转正」组合观察",
         "result": f"<b>✓ 双兑现: 量能{TP['today']}亿（+{delta_amt}亿·+{delta_pct}%·分位0.4%→{TP['percentile']}%止跌回升）·主力三口径转正（东财+{FT['main_em']}/数据宝+{ST['main']}/腾讯+{C['main_net_tx']}亿）——但量能仍<10%未开闸·主力转正按2日确认纪律待验证</b>"},
        {"item": "12-28汪汪队「地量日结构化扫货」延续性",
         "result": "<b>△ 观望日: 自建差分不可算（腾讯份额字段12-29未刷新·159915盘中真实+2.43亿份）→披露口径: ETF整体成交4626.26亿（+114.09亿·增量主要来自债券型ETF+156.17亿）·股票型ETF成交缩量-94.17亿·无整体大额净申购披露·科创类成交居前（科创半导体华夏74.27/科创50华夏64.31亿）——「无强托底动作·结构转向科创成长」·12-30跑批回溯补全全口径</b>"},
    ],
    "score_discipline": ("规则遵守总评: 防御框架延续（总仓未加·AI硬件未回补·AI应用未追·汽车未追·红利未减配）·5卡全部按规则运行·"
                         "<b>12-28预设项复核: ✓ 2项（AI硬件关闭正确[但拐点信号首现]/红利警示路径兑现中）；△ 3项（总仓三前置1/3·AI应用升级计数第1日·汽车链退潮被部分证伪）</b>·"
                         "<b>纪律要点: 主力转正+电子转正+计算机转正三个「第1日」同日出现——全部按连续2日确认纪律处理·不因单日信号升级仓位动作</b>"),
    "verdict": (f"微涨普涨·主力转正·网安主线爆发·四条件0/4但边际三改善（沪指+0.25%报{CUR_SH}/深成+0.42%/创业板+0.23%/科创50+0.38%·冲高回落；"
                f"全A {TP['today']}亿放量{delta_amt}亿·分位{TP['percentile']}%；{M['up']}涨/{M['down']}跌·红盘率{M['up_ratio']}%；涨停{M['limit_up']} vs 跌停{M['limit_down']}（收敛一半）；"
                f"主力三口径转正（东财+{FT['main_em']}/数据宝+{ST['main']}亿·12月以来首次·超大单+{FT['super']}亿主导）；电子{ind_flow('电子')}亿转正第1日·计算机+52.21亿双居首（网安主线爆发）；"
                f"两融12-28 {MG['delta']}亿收窄；汪汪队披露口径观望·结构转向科创成长 → 强化防御维持·三前置1/3·三个「第1日」计数开始）"),
}

# ---------- 四条件 ----------
prev_seq = REF["four_conditions"]["count_note"].split("—— 序列:")[-1].strip()
four_conditions = {
    "asof": "2026-12-29",
    "rules": [
        {"id": 1, "rule": "量能分位>20%", "value": TP["percentile"], "threshold": 20, "met": False,
         "trend": f"<b>{TP['percentile']}%（全A {TP['today']}亿·较12-28放量{delta_amt}亿/+{delta_pct}%·沪深口径）——连续第12日<10%但<b>止跌回升</b>（0.4%→0.8%·结束连续缩量）</b>·"
                  f"<b>性质: 地量区弱修复——量能止跌+主力转正+红盘率62%同现，但分位绝对值仍极低（p10 {TP['p10']}亿/MA20 {TP['ma20']}亿远未收复）</b>·"
                  f"<b>闸门: 量能<10%→AI硬件行业闸门维持关闭；距总仓>20%门槛极远 → 条件①✗</b>"},
        {"id": 2, "rule": "跌停<10家", "value": M["limit_down"], "threshold": 10, "met": False,
         "trend": f"<b>{M['limit_down']}只（披露口径·12-28的60只→大幅收敛30只·连续第2日收敛[66→60→30]）仍超10家线✗，仍处「>20只=强化防御」阈值内但已接近边界</b>·"
                  f"<b>机器结构（东财池15只·不含ST）: 房地产开发2只（深深房A 2连跌停/南山控股）·电池2只（野马电池/蔚蓝锂芯链）·中公教育一字跌停——跌停结构由「普跌踩踏」转向「个股暴雷/退潮尾部」</b>·"
                  f"<b>若12-30跌停<20只→「强化防御」降级评估条件之一达成（当前三前置: 主力✓·跌停✗·量能✗→1/3）</b>"},
        {"id": 3, "rule": "电子资金连续2日以上转正", "value": f"{ind_flow('电子')}亿(数据宝口径·转正第1日)", "threshold": "≥2日", "met": False,
         "trend": f"<b>电子数据宝 {ind_flow('电子')}亿（12-28 -36.53→12-29 +22.20·由流出首转为流入第3）——<b>转正第1日·计数开始</b>（「连续2日以上」要求未达）</b>·"
                  f"<b>结构: 中际旭创+15.67亿居个股流入首（+3.60%·800G光模块现货涨价约10%/1.6T涨25-30%·台积电明年涨价5-10%）·新易盛+5亿级·光模块方向领涨 vs 蔚蓝锂芯-6.82%电池链走弱——「AI硬件内部: 算力光模块强·新能源电池弱」</b>·"
                  f"<b>若12-30电子再转正+量能>10%开闸→AI硬件回补评估重启（双条件）</b>"},
        {"id": 4, "rule": "两融净额转正", "value": MG["delta"], "threshold": 0, "met": False,
         "trend": f"<b>12-25 -200.4→12-28 {MG['delta']}亿（T+1口径·今日揭晓12-28值）——连续第5日净偿还但<b>幅度大幅收窄78%</b>（-200.4→-45.1）·去杠杆接近尾声候选</b>·"
                  f"<b>融资余额{MG['rzye']}亿·两融余额{MG['rzrq_total']}亿（较12-25的21938.4亿减44亿）</b>·"
                  f"<b>与主力转正组合判读: 「主力回+杠杆撤收尾」结构（对照12-01「主力兑现+散户/杠杆接棒」的反向）——若12-30两融转正+主力再正=「共振修复」组合</b>"},
    ],
    "count": 0,
    "count_note": ("0/4（量能✗0.8%连续第12日<10%但止跌回升+跌停✗30只[收敛一半]+电子✗+22.20亿转正第1日[需连续2日]+两融✗-45.1亿[收窄78%]）——但边际三改善: 主力三口径转正+电子/计算机双转正计数+红盘率62% → 序列: " + prev_seq + "→12-29的0/4"),
    "gate_scope": (f"分位>20%=总仓回补条件之一；分位>10%=行业仓(AI硬件链)加仓前置。今日分位{TP['percentile']}%——<b>连续第12日<10%→AI硬件行业闸门维持关闭</b>·"
                   f"<b>总仓第2批窗口三前置 1/3（量能✗{TP['percentile']}%<10%·跌停✗{M['limit_down']}只≥10·主力✓三口径转正[第1日·按2日确认纪律]）——窗口关闭但改善路径明确</b>·"
                   f"<b>退潮风控: 跌停{M['limit_down']}只（>20只阈值）→ 「强化防御」信号维持·但连续2日收敛（60→30）·若<20只→降级评估</b>"),
    "met_count": 0, "total": 4,
}

# ---------- fund_flow days（降序·最新在前） ----------
today_ff = {
    "date": "12/29", "main": FT["main"], "main_pct": FT["main_pct"],
    "super": FT["super"], "super_pct": FT["super_pct"],
    "big": FT["big"], "big_pct": FT["big_pct"],
    "mid": FT["mid"], "mid_pct": FT["mid_pct"],
    "small": FT["small"], "small_pct": FT["small_pct"],
    "super_in": None, "super_out": None, "big_in": None, "big_out": None,
    "mid_in": None, "mid_out": None, "small_in": None, "small_out": None,
    "main_stcn": ST["main"], "super_stcn": None,
    "main_em": FT["main_em"], "main_em_pct": FT["main_pct"],
    "main_in": None, "main_out": None,
    "main_stcn2": ST["main"], "main_stcn_pct": FT["main_pct"],
    "tail_main": 7.8, "tail_hs300": 0.58,
    "main_in_note": "东财push2接口失败→网页版dpzjlx当日五档（days历史为空仅today有效）；main_stcn=数据宝表口径，两者不可混加",
    "note": (f"三口径并列（不可混加）: 东财网页版 main_em=+{FT['main']}亿（五档 超大+{FT['super']}/大{FT['big']}/中{FT['mid']}/小+{FT['small']}） / "
             f"数据宝《资金流向日报》31行业表 main=+{ST['main']}亿（13进/18出·创业板{DB_SP.get('创业板')}/科创板{DB_SP.get('科创板')}/沪深300成份{DB_SP.get('沪深300成份')}） / "
             f"腾讯机器口径+{C['main_net_tx']}亿——三口径同向转正（12月以来首次·上一次为12-08 +372.22亿）·数据宝另文(4400359)82.9亿并列参考"),
}
ref_days = REF["fund_flow"]["days"]
ff_days = [today_ff] + [dict(d) for d in ref_days]

# ---------- 组装 ----------
data = {}
data["date"] = "20261229"
data["date_display"] = "2026-12-29 · 周二 · 微涨普涨·主力转正·网安主线爆发（四条件0/4·边际三改善）"
data["generated_at"] = "2026-12-29 19:35（T日收盘后正常采集）"
data["meta_chips"] = [
    "数据日期 2026-12-29 · 周二（日更恢复第2期）",
    f"全A成交 {TP['today']}亿 · 放量{delta_amt}亿（+{delta_pct}%）· 分位<b>{TP['percentile']}%</b>（连续第12日<10%·止跌回升） · {M['up']}涨/{M['down']}跌（红盘率{M['up_ratio']}%） · <b>涨停{M['limit_up']} vs 跌停{M['limit_down']}</b>（收敛一半）",
    f"主力转正: 东财网页版 <b>+{FT['main']}亿</b>（超大+{FT['super']}/大+{FT['big']}/中{FT['mid']}/小+{FT['small']}） · 数据宝表 +{ST['main']}亿（13进/18出）· 腾讯+{C['main_net_tx']}亿——<b>三口径12月以来首次转正</b>",
    f"行业主线: 计算机+2.45%/<b>资金+52.21亿双居首</b>（网安爆发·天融信4连板） · 通信+1.87%/+49.70亿第2 · 电力设备-1.25%/-20.75亿流出首",
    f"北向成交 <b>1439.37亿</b>（占12.36%·+7.61亿·中际旭创17.45亿居首） · 两融12-28 <b>{MG['delta']}亿</b>（连续第5日净偿还·收窄78%） · 汪汪队披露口径观望·结构转向科创成长",
    "【四条件<b>0/4</b>·量能✗0.8%+跌停✗30只+电子✗转正第1日+两融✗收窄】【强化防御维持·三前置1/3（主力✓）】【三个「第1日」计数: 主力转正/电子转正/计算机转正——全部按2日确认纪律处理】",
    "【口径说明】T日19:03收盘后正常采集（盘中实时源全部有效）·涨跌停主判定披露口径（涨停69/跌停30·含ST）与机器口径（东财池60/15不含ST）双列·汪汪队自建差分降级（腾讯份额字段未刷至12-29）→披露口径拼接·12-30回溯补全",
]
data["narrative"] = {}

TP["prev_amt"] = yesterday_amt
TP["extreme_note"] = (f"样本{TP['n']}日（中位{TP['median']:.0f}亿·p90 {TP['p90']}亿·p10 {TP['p10']}亿）——今日全A {TP['today']}亿（沪深口径）·分位{TP['percentile']}%，"
                      f"较12-28的{yesterday_amt}亿放量{delta_amt}亿（+{delta_pct}%）·止跌回升（0.4%→0.8%·结束连续缩量但仍连续第12日<10%）；<b>&gt;10%=AI硬件闸门，&gt;20%=总仓第2批前置</b>")
data["turnover_pct"] = TP

M["note"] = (f"涨跌家数披露口径（数据宝: 上涨{M['up']}/下跌{M['down']}/平{M['flat']}·占比{M['up_ratio']}%）与机器口径（a_spot_tx收盘快照: {M['up_machine']}涨/{M['down_machine']}跌——完全一致）·"
             f"涨跌停披露口径涨停{M['limit_up']}/跌停{M['limit_down']}（东财收评含ST·iFinD口径跌停26）vs 机器东财池{M['limit_up_machine']}/{M['limit_down_machine']}（不含ST/北交所）——主判定用披露口径保持与12-28(53/60)序列连续·"
             f"全A成交{TP['today']}亿为沪深两市口径（三市1.17万亿·新华财经+305亿）·较12-28放量{delta_amt}亿")
data["market"] = M
data["indices"] = C["indices"]
data["ext"] = C["ext"]
data["fund_flow"] = {
    "days": ff_days, "today": today_ff,
    "splits": {"创业板": DB_SP.get("创业板"), "科创板": DB_SP.get("科创板"), "沪深300成份": DB_SP.get("沪深300成份"),
               "note": "数据宝《资金流向日报》12-29行业表口径（创业板+21.41/科创板+8.95/沪深300成份+41.58亿）"},
    "note_stcn": (f"<b>数据宝《资金流向日报》12-29行业表（stcn 4400194）</b>：主力全天净流入 <b>+{ST['main']}亿</b>（12月以来首次转正·12-28为-97.49亿），"
                  f"<b>{ST['inflow_n']}个行业净流入 / {ST['outflow_n']}个行业净流出</b>（创业板+21.41亿/科创板+8.95亿/沪深300成份+41.58亿）·"
                  f"<b>净流入行业</b>：{DB_IN_STR}；<b>净流出前列</b>：{DB_OUT_STR}。"
                  f"另有数据宝另文（4400359）报全天主力+82.9亿（与东财五档+82.74亿接近·属不同统计口径），并列参考不混加。"),
    "seq": "→".join(f"{d['date']}/{d['main']:+.2f}" for d in ff_days[:6]) + "（东财口径·12-29转正）",
    "today_note": today_ff["note"],
}

data["margin"] = {
    "series": C["margin_series"], "today_total": MG["rzye"], "delta": MG["delta"],
    "rzye": MG["rzye"], "sse": MG["sse"], "szse": MG["szse"], "latest_date": MG["latest_date"],
    "rzrq_total": MG["rzrq_total"], "d20": MG["d20"], "streak": MG["streak"],
    # t0_disclosed: 当日已披露两融值单列(T+1规则主口径取前一日·当日值次日跑批时由patch_daily回填)
    "t0_disclosed": {"date": None, "rzye": None, "rzjme": None, "rzrq_total": None,
                     "note": "当日两融值按T+1规则次日披露·次日跑批时自动回填"},
    "note": (f"两融T+1口径（12-28值·T-1）: 融资余额{MG['rzye']}亿（东财margin_em源恢复更新·12-25/12-28两行与数据宝披露值互证一致）·净额<b>{MG['delta']}亿——连续第5日净偿还但幅度大幅收窄（12-25 -200.4→12-28 -45.1·收窄78%），四条件④✗但接近尾声候选</b>·"
             f"两融余额{MG['rzrq_total']}亿·<b>与主力转正组合: 「主力回+杠杆撤收尾」结构——若12-30两融转正+主力再正=「共振修复」组合（对照12-01反向结构）</b>"),
}
data["industries"] = C["industries"]
data["industries_note"] = (f"行业涨跌幅与资金列=数据宝12-29收盘完整31行业表（<b>{C['up_ind_cnt']}行业上涨/{C['down_ind_cnt']}行业下跌</b>·sw_hist_31官方指数序列交叉核对零偏差）——"
                           f"<b>领涨: {IND_UP}</b>；<b>跌幅前列: {IND_BOT}</b>。"
                           f"<b>行业资金（{ST['inflow_n']}进/{ST['outflow_n']}出）: 净流入 {DB_IN_STR}亿 vs 净流出前列 {DB_OUT_STR}亿</b>——"
                           f"<b>结构解读: ①计算机「价+2.45%·资金+52.21亿」双居首——网安/信创/数字货币全面爆发（THS网络安全概念资金+52.93亿·后量子密码+7.55%），政策催化明确（大行2027网安支出+10~15%/银企直连遭AI攻击/《人工智能法》草案初审） ②通信+1.87%/+49.70亿第2——中际旭创获主力+15.67亿居个股首（800G现货涨价10%/1.6T涨25-30%）·光模块量价齐升 ③电力设备-1.25%/-20.75亿流出居首+电池-1.75%——新能源链遭兑现（蔚蓝锂芯-6.82%）·碳酸锂回落+中游材料供给压力 ④有色-8.73/医药-8.00/基础化工-6.99亿——机构重仓方向继续流出·年末调仓未止</b>")
data["sw_heat_5d"] = {"dates": C["sw_heat_dates"], "rows": C["sw_heat"]}
data["heat_src"] = C["heat_src"]
data["sw_heat_note"] = (f"5日热力({C['sw_heat_dates'][0]}~{C['sw_heat_dates'][-1]})·d5=末5日涨跌幅复利。"
                        f"5日维度: <b>{HEAT_TOP[0][0]}+{HEAT_TOP[0][1]}%居首 / {HEAT_TOP[1][0]}+{HEAT_TOP[1][1]}% / {HEAT_TOP[2][0]}+{HEAT_TOP[2][1]}% / {HEAT_TOP[3][0]}+{HEAT_TOP[3][1]}%</b>——银行/非银/交运防御仍居5日前列（防御主线周线级延续）；"
                        f"5日垫底: <b>{HEAT_BOT[2][0]}{HEAT_BOT[2][1]}% / {HEAT_BOT[1][0]}{HEAT_BOT[1][1]}% / {HEAT_BOT[0][0]}{HEAT_BOT[0][1]}%</b>——电子/房地产/综合5日仍深垫底（电子虽当日+0.92%·5日-6.04%仍弱·单日反弹未改周线弱势）。")
data["ths_cont"] = C["ths_cont"]
data["concept_matrix"] = C["concept_matrix"]
data["hot_concepts"] = C["hot_concepts"]
data["cold_concepts"] = C["cold_concepts"]

data["limit_pool"] = {
    "zt_count": Z["count"], "dt_count": DT["count"],
    "dt_pool_em": M["limit_down"], "dt_count_machine": DT["count"],
    "max_lb": Z["max_lb"], "max_lb_stock": Z["max_lb_stock"],
    "lb_dist": Z["lb_dist"], "zt_industry_top": Z["industry_top"],
    "zhaban_touched": Z["zhaban_touched"], "zhaban_total": Z["zhaban_total"],
    "seal_early": Z["seal_early"], "seal_afternoon": Z["seal_afternoon"],
    "dt_names": DT["names"], "dt_names_machine": DT["pool_names"], "zbgc_count": None,
    "seal_rate_real": Z["seal_rate"],
    "note": (f"涨停披露口径{M['limit_up']}家（东财收评含ST）/机器东财池{Z['count']}只（T日收盘采集·不含ST/北交所）·跌停披露{M['limit_down']}只/机器{DT['count']}只·"
             f"<b>机器结构: 最高连板{Z['max_lb_stock']}{Z['max_lb']}连板（10天6板·网安）·2板梯队{'/'.join(Z['lb2_names'][:6])}·首封<10:00共{Z['seal_early']}只（占比{round(Z['seal_early']/Z['count']*100)}%·封板质量高）·炸板{Z['zhaban_total']}次·封板率{Z['seal_rate']}%</b>·"
             f"涨停行业分布前5: {Z['industry_top']}——计算机/通信设备主导（网安链占高度+广度）·跌停行业: 房地产/电池/光伏为主（机器池{DT['count']}只中{DT['industry_top']}）"),
}

data["northbound"] = {
    "amt": NB["amt"], "today_amount": NB["today_amount"], "today_ratio": NB["today_ratio"],
    "top_sh": NB["top_sh"], "top_sz": NB["top_sz"], "as_of": "2026-12-29", "approx": False,
    "days": NB["days"], "note": NB["note"],
}
data["north"] = {
    "amt": NB["amt"],
    "sub": (f"<b>北向成交1439.37亿（占两市12.36%）——较12-28微增7.61亿·连续第2日保持1400亿+高活跃·沪股通692.58/深股通746.79亿</b>·"
            f"<b>十大成交: 中际旭创17.45亿居首（+3.60%·光模块涨价）、深信服11.51亿（+6.36%·网安）、宁德时代13.82亿（-1.04%）、药明康德10.67/贵州茅台10.24亿——方向与当日主线（网安/光模块）同向·外资参与主线反弹</b>·"
            f"<b>龙虎榜北向席位: 北向资金8.52亿扫涨停（中国长城/秦川机床/通鼎互联获北向净买居前）——外资短线参与题材意愿回升</b>·"
            f"<b>宏观外盘: US10Y {US10Y}%（{US10Y_DATE}值·20日-2bp回落·压制缓解）·美国商品贸易逆差1627亿美元创纪录（AI资本开支镜像）·台积电明年涨价5-10%·期指贴水三站403本期未取</b>"),
}
data["stock_flow"] = C["stock_flow"]
data["stock_flow"]["stcn_stocks"] = {"in_total": None, "in_gt10m": 468, "in_gt1y": C["stock_flow"]["in_count"],
                                     "in_top": [{"name": n, "flow": v, "pct": None} for n, v in C["stock_flow"]["in"][:3]],
                                     "out_gt1y": C["stock_flow"]["out_count"],
                                     "out_top": [{"name": n, "flow": v} for n, v in C["stock_flow"]["out"][:3]],
                                     "note": "数据宝披露口径（净流入超千万468只/超亿73只·净流出超亿37只）"}
data["etf_top"] = C["etf_top"]
data["etf_note"] = (f"【汪汪队判定·披露口径（自建差分降级: 腾讯份额字段12-29未刷新——159915成交额已是12-29但总股本字段仍=12-28值·复测3次确认·按节流规则停止重试）】: "
                    f"ETF两市成交4626.26亿（+114.09亿·增量主要来自债券型ETF+156.17亿）·<b>股票型ETF成交1212.36亿（-94.17亿缩量）</b>·"
                    f"<b>股票型成交前三: 科创半导体ETF华夏74.27亿/创业板ETF易方达69.21亿/科创50ETF华夏64.31亿——科创方向占两席·与上证报「最近资金更多关注科创成长方向」互证</b>·"
                    f"<b>创业板ETF易方达盘中净申购+2.43亿份（约5.4亿元·iFinD 11:00口径）·半日+2.75亿份——平盘日无大额整体净申购披露·判定「无强托底动作·结构转向科创成长」</b>·"
                    f"<b>上证报: 过去3个月借道股票型ETF入市资金已超万亿·节奏演变「尾盘集中放量→盘中大单承接→关注科创成长」</b>·"
                    f"<b>12-30跑批时沪市份额=S(12-29)可回溯补全12-29全口径·深市真实份额待腾讯字段刷新或深交所官网补采</b>")

data["citics_styles"] = C["citics_styles"]
CIT = {s["name"]: s for s in C["citics_styles"]}
fin1, stab1, cons1, cyc1, grow1 = CIT["金融"]["pct"], CIT["稳定"]["pct"], CIT["消费"]["pct"], CIT["周期"]["pct"], CIT["成长"]["pct"]
cons5, grow5, cyc5, fin5, stb5 = CIT["消费"]["r5"], CIT["成长"]["r5"], CIT["周期"]["r5"], CIT["金融"]["r5"], CIT["稳定"]["r5"]
cons60, grow60 = CIT["消费"]["r60"], CIT["成长"]["r60"]

data["citics_note"] = (f"kp_data官方hist停更于{C['kp_last_date']}——申万风格代理（第{C['n_proxy_pts']}组代理点·当日映射: 金融=银行({fin1}%)/稳定=低市净率({stab1}%)/消费=食品饮料({cons1}%)/周期=石油石化({cyc1}%)/成长=高市盈率({grow1}%·当日代理最强)）；"
                       f"5日排序: 金融+{fin5}% > 稳定+{stb5}% > 消费+{cons5}% > 周期{cyc5}% > 成长{grow5}%——防御5日仍全面领先但成长当日反弹。"
                       f"期指年化贴水: {FB_STR}。")
data["broad_styles"] = C["broad_styles"]
data["broad_range"] = "2025-10 → 2026-12-29"
data["style_regime"] = {
    "regime": "价值防御延续·成长单日反弹·主力转正拐点候选（四条件0/4·边际三改善）",
    "report": [{"body": "窗口=30/60日"},
               {"body": (f"更新至2026-12-29（kp官方hist停更于{C['kp_last_date']}·申万风格代理点）·"
                         f"5日: 金融+{fin5}% > 稳定+{stb5}% > 消费+{cons5}% > 周期{cyc5}% > 成长{grow5}%·"
                         f"60日: 消费+{cons60}% vs 成长{grow60}%·红利20日超额+{DIV20}%（8.07→回落）/60日+{DIV60}%·期指贴水本期未取")}],
    "conclusion": (f"当日宽基: 上证50{C['ext']['上证50']}%/沪深300{C['ext']['沪深300']}%/国证价值{C['ext']['国证价值']}% vs 国证成长{C['ext']['国证成长']}%/中证1000{C['ext']['中证1000']}%——成长>价值·中证1000+0.61%占优·<b>成长风格单日反弹（高市盈率代理+1.34%当日最强）</b>·"
                   f"5日: <b>金融+{fin5}%/稳定+{stb5}%仍领先 vs 成长{grow5}%——5日维度防御未破</b>·"
                   f"<b>红利: 20日超额+{DIV20}%（12-28 +8.07→回落1.75pct·未破+5%线）·60日+{DIV60}%——红利拥挤度回落进行时·底仓延续但「价滞量缩→超额回落」路径兑现中</b>·"
                   f"<b>风格拐点候选: 主力转正+成长单日占优+网安/光模块主线爆发——若12-30延续（成长再强+量能回升），风格从「单边防御」切换「防御+成长双轨」评估开启</b>"),
}
data["turnover_note"] = (f"全A成交{TP['today']}亿·{TP['n']}日样本分位<b>{TP['percentile']}%</b>——12-28的{REF_AMT}亿→今日{TP['today']}亿<b>放量{delta_amt}亿（+{delta_pct}%）</b>·止跌回升（0.4%→0.8%）但连续第12日<10%地量区。"
                         f"p10（{TP['p10']}亿）与MA20（{TP['ma20']}亿）均远未收复。"
                         f"<b>关键定性: 「地量弱修复」——量能止跌+主力三口径转正+红盘率62%+涨停69家同现·空方动能持续衰减（跌停60→30·连续2日收敛）；但AI硬件闸门（>10%）与总仓回补条件（>20%）均维持关闭——反弹为存量结构切换（网安/光模块承接新能源/医药流出）非增量驱动</b>。")
data["four_conditions"] = four_conditions
data["yesterday_review"] = yesterday_review
data["participants"] = {
    "as_of": "2026-12-29", "cards": [], "chart": chart, "external": external,
    "attribution": attribution,
    "attribution_daily": attr_daily,
    "attribution_note": ("结构（2026-12-30月度化改造·TA确认）: 宏观制度期 + 月度行（每月1行·当月行每日滚动更新·月末收官冻结）·"
                         "<b>日度明细已存档于 attribution_daily 字段（数据可追溯·不渲染）——对中长期趋势交易者只保留趋势级判断</b>"),
    "conclusion": "",
}
data["calls"] = {"cards": [], "sig": {}, "participant_impact": {}}
data["ext_benchmarks"] = REF.get("ext_benchmarks")  # patch_daily 会覆盖为当日注入版
data["cross_resonance"] = REF.get("cross_resonance")

json.dump(data, open(f"{OUT}/_assembled_skeleton.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
print("骨架已保存·字段:", len(data.keys()))
print("attribution行数:", len(attribution), "| tail:", attribution[-1]["period"])
print("四条件:", [(r["id"], r["met"]) for r in four_conditions["rules"]], "count", four_conditions["count"])
print("昨日复核items:", len(yesterday_review["items"]))
