#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-28 assemble: _calc.json + REF(12-25) → _assembled_skeleton.json（12-29补跑·披露值拼接）"""
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data/daily/20261228")
C = json.load(open(f"{OUT}/_calc.json", encoding="utf-8"))
REF = json.load(open(os.path.join(ROOT, "data/daily/20261225/dashboard_data.json"), encoding="utf-8"))
EB = json.load(open(f"{OUT}/external_benchmarks.json", encoding="utf-8")) if os.path.exists(f"{OUT}/external_benchmarks.json") else {}

TP = C["turnover_pct"]
M = C["market"]
MG = C["margin"]
Z = C["zt"]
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
DIV20 = round(series["div_excess"][-1], 2)   # 8.07（12-28）
DIV60 = 14.59                                # collect_participants stdout 实测 div_excess_60d=14.59
US10Y = last_valid(series["us10y_level"])    # 5.04
USDC = round(last_valid(series["usdcny_chg"]), 2)
us_idx = max(i for i, v in enumerate(series["us10y_level"]) if v is not None)
US10Y_DATE = ds[us_idx]

FB_STR = "本期未取（三站403·节流不重试·继承前值参考）"
FB_DATE = "2026-12-25"

WW_TOP_STR = "/".join(f"{n}{v:+.1f}" for n, v in WW["top"][:5])

# 行业文本
IND_UP = "/".join(f"{i['name']}{i['pct']:+.2f}%" for i in C["industries"] if i["pct"] > 0.005)
IND_BOT = "/".join(f"{i['name']}{i['pct']:+.2f}%" for i in sorted(C["industries"], key=lambda z: z["pct"])[:8])
DB_IND = sorted([i for i in C["industries"] if i["flow"] is not None], key=lambda z: -z["flow"])
DB_IN_STR = "/".join(f"{i['name']}{i['flow']:+.2f}" for i in DB_IND if i["flow"] > 0)
DB_OUT_STR = "/".join(f"{i['name']}{i['flow']:+.2f}" for i in sorted(DB_IND, key=lambda z: z["flow"])[:7])

CUR_SH = C["indices"][0]["close"]
REF_SH = REF["indices"][0]["close"]
REF_UP_RATIO = REF["market"]["up_ratio"]
REF_AMT = REF["turnover_pct"]["today"]

HEAT_TOP = [(r["name"], r["d5"]) for r in C["sw_heat"][:4]]
HEAT_BOT = [(r["name"], r["d5"]) for r in C["sw_heat"][-3:]]

# ---------- 归因追加行 ----------
attribution = [dict(r) for r in REF["participants"]["attribution"]]
if not attribution or attribution[-1]["period"] != "2026-12-28":
    attribution.append({
        "period": "2026-12-28",
        "title": f"地量分化·光通信/军工/网安活跃·汪汪队尾盘天量扫货（四条件0/4·东财跌停{M['limit_down_pool_em']}只）",
        "who": (f"主力温和派发（东财{FT['main_em']}亿[超大{FT['super']}/大{FT['big']}·小单+{FT['small']}接盘] / 数据宝表{ST['main']}亿）"
                f"＋年末调仓（汽车/电子/计算机流出居前） vs 政府宽基ETF地量日扫货（披露口径ETF整体净申购238.80亿·核心池12只合计约+{WW['core_net']}亿·中证500嘉实+68.94亿创成交纪录）＋银行/红利防御（5日+3.43%居首·红利20日超额+{DIV20}%）"),
        "evidence": (f"沪指-0.11%（{CUR_SH}·假阳线）/深成-0.34%/创业板+0.23%独红/科创50-1.83%领跌/北证50微红 vs 国证价值+0.31%/国证成长-0.45%——「指数分化·价值防御」·"
                     f"全A {TP['today']}亿缩量{abs(delta_amt)}亿（{delta_pct}%）·分位{TP['percentile']}%（年内新低·p10 {TP['p10']}亿远未收复）·红盘率{M['up_ratio']}%（{M['up']}/{M['down']}）·"
                     f"申万{C['up_ind_cnt']}行业收涨（建筑材料+1.50/通信+1.34/钢铁+1.28领涨）·汽车-1.59%领跌·数据宝行业主力电子-36.53亿居首 vs 通信+19.51亿居首·东财涨停{M['limit_up']}跌停{M['limit_down_pool_em']}·"
                     f"两融12-25 {MG['delta']}亿（连续第4日减少·去杠杆加速）·红利20日超额+{DIV20}%（60日{DIV60}%）·北向1431.76亿放量14.62%"),
        "move": (f"<b>演化链: 12-24地量普涨(0/4)→12-25放量下跌科技退潮(0/4)→<b>12-28地量分化·光通信/军工活跃·汪汪队尾盘扫货(0/4)</b></b>·"
                 f"<b>结构定性: ①量能11346亿创年内新低（分位0.4%·连续第11日<10%）但指数仅微跌——缩量止跌 vs 缩量阴跌的分歧点 ②风格延续防御但幅度收敛: 国证价值+0.31% vs 国证成长-0.45%（较12-25的+0.46/-3.91大幅收敛），银行5日+3.43%仍居首但当日仅+0.20% ③局部题材活跃度回升: 光通信/CPO/光纤局部复苏（中际旭创+2.01%·北向成交15.47亿第2/新易盛+0.91%）、网安（天融信9日5板）、军工批量涨停（兰石重装/立航科技等）、工业母机（秦川机床3天2板）、一带一路——但电子行业整体仍净流出36.53亿居首，「板块内分化」而非主线回归 ④汪汪队「地量日扫货」: ETF整体净申购238.80亿（股票型188.61/宽基204.56）·中证500嘉实+68.94亿（份额+27.07亿份）·尾盘50分钟成交51.04亿/全天75.25亿创上市纪录·创业板易方达+55.31亿（成交122亿）——与前两日「沪深300单点托底」不同，本日转向中证500/创业板中小盘宽基定向承接 ⑤两融-89.58亿去杠杆加速（12-24仅-7.4亿）——杠杆资金年末撤退未止</b>·"
                 f"<b>后续观察（跨年周剩余3个交易日·1月1日元旦休市）：①量能能否止跌回升（连续11日<10%后地量是否意味着抛压衰竭）②汪汪队扫货能否带动量能分位回升至>10%开闸 ③跌停60只能否回落至<20只 ④美债5.04%（20日+11bp）外部压制与1月FOMC ⑤春季行情窗口（华泰: 1月下旬启动窗口·降准是关键信号）</b>"),
    })

# ---------- 昨日复核（12-25五卡预设 → 12-28收盘验证） ----------
yesterday_review = {
    "title": "昨日（12-25）研判复核",
    "source": "2026-12-25快照 calls + 预设触发器（12-29补跑机器复核·12-28收盘与已披露T+1数据）",
    "items": [
        {"cond": "① 总仓·强化防御信号（预设「跌停>20只=强化防御」）",
         "status": "✓ 规则延续：跌停60只仍远超20只线、量能0.4%新低、主力流出——强化防御信号维持，未出现解除条件",
         "evidence": f"<b>跌停{M['limit_down_pool_em']}只（12-25为66→小幅收敛但仍>20只线）·量能{TP['today']}亿分位{TP['percentile']}%（年内新低）·主力东财{FT['main_em']}/数据宝{ST['main']}亿双流出</b>"},
        {"cond": "② AI硬件回补关闭（预设「电子资金连续2日正+量能>10%才重启」）",
         "status": "✓ 规则验证成功（第14次验证）：电子数据宝-36.53亿连续第2日流出居首、量能0.4%未开闸 → 回补维持关闭；但光通信局部复苏单列观察",
         "evidence": f"<b>电子-36.53亿居行业流出首（12-25为-101.44亿·幅度收敛）·申万电子-0.97%；光通信/CPO局部复苏（中际旭创+2.01%/新易盛+0.91%）但属板块内分化非主线回归</b>"},
        {"cond": "③ AI应用观察不持仓（预设「软件开发资金连续第2日正+≥4板梯队」）",
         "status": "△ 维持观察：网安天融信9日5板持续活跃、但计算机行业-19.61亿流出第2·无≥4板AI应用主线梯队",
         "evidence": "<b>计算机-1.24%·数据宝主力-19.61亿居流出第2；网安（天融信5板/深信服北向成交9.01亿第3）为唯一持续题材活口</b>"},
        {"cond": "④ 汽车链观察不追（12-25退回后维持）",
         "status": "✓ 退回正确：汽车-1.59%领跌31行业、资金-11.87亿流出——板块确认退潮",
         "evidence": "<b>汽车行业291只个股227只下跌·5只跌停；比亚迪主力-1.11亿/江淮汽车-1.18亿流出居前</b>"},
        {"cond": "⑤ 金融红利底仓持有（预设「20日超额转负→恢复减配评估」）",
         "status": f"✓ 底仓逻辑延续：红利20日超额+{DIV20}%（12-25为+5.97%→继续走阔+2.10pct）·60日{DIV60}%·银行5日+3.43%居首——未触发减配",
         "evidence": f"<b>银行当日+0.20%（数据宝资金-7.79亿·价涨资金流出的小幅背离）·建筑材料+1.50%领涨（顺周期接力防御）·上证50仅-0.10%抗跌</b>"},
    ],
    "other_checks": [
        {"item": "12-25触发器「量能分位 + 两融12-25值」",
         "result": f"<b>✗ 量能分位{TP['percentile']}%（11346亿·年内新低·不升反降）</b>·"
                   f"<b>✗ 两融12-25融资净额 {MG['delta']}亿（12-24 -7.4→大幅恶化·连续第4日减少）——去杠杆加速，四条件④恶化</b>"},
        {"item": "12-25汪汪队托底延续性",
         "result": f"<b>✓ 延续且模式变化：ETF整体净申购238.80亿·核心池披露12只约+{WW['core_net']}亿（中证500嘉实+68.94/创业板易方达+55.31主导）——从「沪深300单点托底」转向「中小盘宽基定向扫货」·中证500嘉实尾盘50分钟51.04亿成交脉冲与净申购同向（区别于11-25「脉冲≠申购」模式）</b>"},
    ],
    "score_discipline": ("规则遵守总评: 防御框架完整延续（总仓未加·AI硬件未回补·AI应用未追·汽车链未重新试错·红利未减配）·5卡全部按规则运行·"
                         "<b>12-25预设项复核: ✓ 4项（强化防御延续/AI硬件关闭正确/汽车链退回正确/红利底仓走阔）；△ 1项（AI应用观察·网安活口延续但未达升级）</b>·"
                         "<b>本期为日更恢复首期（12-25~12-28跨周末·12-28周一）·补跑说明: 12-29日间补跑12-28全量链，盘中实时源弃用改披露值拼接，缺失值一律标注不估填</b>"),
    "verdict": (f"地量分化·光通信/军工/网安活跃·汪汪队尾盘天量扫货·四条件0/4（沪指-0.11%报{CUR_SH}/创业板+0.23%独红/科创50-1.83%领跌；"
                f"全A {TP['today']}亿缩量{abs(delta_amt)}亿·分位{TP['percentile']}%年内新低；{M['up']}涨/{M['down']}跌；涨停{M['limit_up']} vs 跌停{M['limit_down_pool_em']}；"
                f"主力双口径流出（东财{FT['main_em']}/数据宝{ST['main']}亿）；电子{ind_flow('电子')}亿连续第2日流出居首；两融12-25 {MG['delta']}亿去杠杆加速；"
                f"汪汪队披露口径整体净申购238.80亿（中证500嘉实+68.94创纪录）→ 强化防御维持·红利底仓走阔）"),
}

# ---------- 四条件 ----------
prev_seq = REF["four_conditions"]["count_note"].split("—— 序列:")[-1].strip()
four_conditions = {
    "asof": "2026-12-28",
    "rules": [
        {"id": 1, "rule": "量能分位>20%", "value": TP["percentile"], "threshold": 20, "met": False,
         "trend": f"<b>{TP['percentile']}%（全A {TP['today']}亿·较12-25缩量{abs(delta_amt)}亿/{delta_pct}%·沪深口径）——<b>年内新低</b>（连续第11日<10%·p10 {TP['p10']}亿/MA20 {TP['ma20']}亿远未收复）</b>·"
                  f"<b>性质: 「地量止跌」候选——量能创年内新低但指数仅微跌（沪指-0.11%），抛压衰竭迹象初现；但分位不升反降（0.8→0.4%），未确认反转</b>·"
                  f"<b>闸门: 量能<10%→AI硬件行业闸门维持关闭；距总仓>20%门槛极远 → 条件①✗</b>"},
        {"id": 2, "rule": "跌停<10家", "value": M["limit_down_pool_em"], "threshold": 10, "met": False,
         "trend": f"<b>{M['limit_down_pool_em']}只（收盘口径·12-25的66只→小幅收敛6只）仍远超10家线✗，维持「>20只=强化防御」阈值内</b>·"
                  f"<b>结构（盘中池12-29实时已弃用·明细本期未取）：跌停个股结构待日更恢复后东财池T日采集补全</b>"},
        {"id": 3, "rule": "电子资金连续2日以上转正", "value": f"{ind_flow('电子')}亿(数据宝口径·连续第2日流出)", "threshold": "≥2日", "met": False,
         "trend": f"<b>电子数据宝 {ind_flow('电子')}亿（12-25 -101.44→12-28 -36.53·流出幅度收敛68%但方向未转）——连续第2日流出居行业首位，「连续2日以上转正」计数为0</b>·"
                  f"<b>THS电子细分口径本期未取（盘中实时源弃用）·交叉印证: 申万电子-0.97%·光通信/CPO局部复苏（中际旭创+2.01%）为板块内分化而非整体转强</b>"},
        {"id": 4, "rule": "两融净额转正", "value": MG["delta"], "threshold": 0, "met": False,
         "trend": f"<b>12-24 -7.4→12-25 {MG['delta']}亿（T+1口径·今日揭晓12-25值）——去杠杆大幅加速（恶化82.2亿），连续第4日净流出，四条件④✗且恶化</b>·"
                  f"<b>融资余额{MG['rzye']}亿（沪{MG['sse']}/深{MG['szse']}/北71.52）·两融余额{MG['rzrq_total']}亿（较前周-212.78亿）</b>·"
                  f"<b>提示: 杠杆资金年末撤退加速——12-25大跌日融资净偿还89.58亿（电子融资-58.90亿居首行业），与「12-24收敛」判断反向，去杠杆未完成</b>"},
    ],
    "count": 0,
    "count_note": ("0/4（量能✗0.4%年内新低+跌停✗60只(>20强化线)+电子✗-36.53亿连续第2日流出+两融✗-89.58亿去杠杆加速）—— 序列: " + prev_seq + "→12-28的0/4"),
    "gate_scope": (f"分位>20%=总仓回补条件之一；分位>10%=行业仓(AI硬件链)加仓前置。今日分位{TP['percentile']}%——<b>连续第11日<10%→AI硬件行业闸门维持关闭</b>·"
                   f"<b>总仓第2批窗口三前置 0/3（量能✗{TP['percentile']}%<10%·跌停✗{M['limit_down_pool_em']}只≥10·主力转正✗[东财{FT['main_em']}/数据宝{ST['main']}亿]）——窗口关闭</b>·"
                   f"<b>退潮风控: 跌停{M['limit_down_pool_em']}只（>20只阈值）→ 「强化防御」信号维持</b>"),
    "met_count": 0, "total": 4,
}

# ---------- fund_flow days ----------
today_ff = {
    "date": "12/28", "main": FT["main"], "main_pct": FT["main_pct"],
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
    "tail_main": None, "tail_hs300": None,
    "main_in_note": "东财push2接口三次失败→降级东财网页版dpzjlx口径（五档完整）；main_stcn=数据宝表口径，两者不可混加",
    "note": (f"双口径并列（不可混加）: 数据宝《资金流向日报》31行业表 main={ST['main']}亿（11进/20出·创业板{DB_SP.get('创业板')}/科创板{DB_SP.get('科创板')}/沪深300成份{DB_SP.get('沪深300成份')}） / "
             f"东财网页版 main_em={FT['main']}亿（五档 超大{FT['super']}/大{FT['big']}/中{FT['mid']}/小+{FT['small']}）·腾讯个股口径为盘中实时已弃用。"),
}
ref_days = REF["fund_flow"]["days"]
ff_days = [today_ff] + [dict(d) for d in ref_days[:-1]]

# ---------- 组装 ----------
data = {}
data["date"] = "20261228"
data["date_display"] = "2026-12-28 · 周一 · 地量分化·光通信/军工活跃·汪汪队尾盘扫货（四条件0/4）"
data["generated_at"] = "2026-12-29 15:40（日间补跑12-28收盘数据）"
data["meta_chips"] = [
    "数据日期 2026-12-28 · 周一（日更恢复首期·12-29日间补跑）",
    f"全A成交 {TP['today']}亿 · 缩量{abs(delta_amt)}亿（{delta_pct}%）· 年内新低 · 分位<b>{TP['percentile']}%</b> · {M['up']}涨/{M['down']}跌（红盘率{M['up_ratio']}%） · <b>涨停{M['limit_up']} vs 跌停{M['limit_down_pool_em']}</b>",
    f"主力流出: 东财网页版 <b>{FT['main']}亿</b>（超大{FT['super']}/大{FT['big']}/中{FT['mid']}/小+{FT['small']}） · 数据宝表 {ST['main']}亿（11进/20出）",
    f"行业分化: 建筑材料+1.50/通信+1.34/钢铁+1.28领涨 vs 汽车-1.59%领跌 · 通信资金+19.51居首 vs 电子{ind_flow('电子')}亿居流出首",
    f"北向成交 <b>1431.76亿</b>（占12.62%·较12-24放量182.63亿） · 两融12-25 <b>{MG['delta']}亿</b>（连续第4日减少·去杠杆加速） · 汪汪队披露口径整体净申购<b>238.80亿</b>（中证500嘉实+68.94创纪录）",
    "【四条件<b>0/4</b>·量能✗0.4%年内新低+跌停✗60只+电子✗-36.53亿连续第2日+两融✗-89.58亿加速】【强化防御维持·红利20日超额+8.07%继续走阔】【光通信/网安/军工局部活跃·电子整体仍流出=板块内分化非主线回归】",
    "【补跑与口径说明】12-29日间补跑12-28全量链：盘中实时源（全A快照/涨停池/THS/ETF榜）全部弃用，改用数据宝/财联社/上证报披露值拼接；两融取12-25（T+1）；份额库断档期汪汪队改披露口径；缺失值一律标注不估填",
]
data["narrative"] = {}

TP["prev_amt"] = yesterday_amt
TP["extreme_note"] = (f"样本{TP['n']}日（中位{TP['median']:.0f}亿·p90 {TP['p90']}亿·p10 {TP['p10']}亿）——今日全A {TP['today']}亿（沪深口径）·分位{TP['percentile']}%，"
                      f"较12-25的{yesterday_amt}亿缩量{abs(delta_amt)}亿（{delta_pct}%）·<b>年内新低</b>；<b>&gt;10%=AI硬件闸门，&gt;20%=总仓第2批前置</b>")
data["turnover_pct"] = TP

M["note"] = (f"涨跌家数/涨跌停为披露收盘口径（数据宝：上涨{M['up']}只/下跌{M['down']}只·占比{M['up_ratio']}%；名禹/东财收评：涨停{M['limit_up']}跌停{M['limit_down']}）·"
             f"全A成交{TP['today']}亿为沪深两市口径（全A含北交所约1.14万亿）·较12-25缩量{abs(delta_amt)}亿——<b>年内新低量能</b>；"
             f"盘中实时源（a_spot_tx/zt_pool/dt_pool）采于12-29盘中已弃用，明细结构本期未取。")
data["market"] = M
data["indices"] = C["indices"]
data["ext"] = C["ext"]
data["fund_flow"] = {
    "days": ff_days, "today": today_ff,
    "splits": {"创业板": DB_SP.get("创业板"), "科创板": DB_SP.get("科创板"), "沪深300成份": DB_SP.get("沪深300成份"),
               "note": "数据宝《资金流向日报》12-28行业表口径（创业板-42.65/科创板-18.64/沪深300成份-31.85亿）"},
    "note_stcn": (f"<b>数据宝《资金流向日报》12-28行业表（stcn 4398501）</b>：主力全天净流出 <b>{ST['main']}亿</b>，"
                  f"<b>{ST['inflow_n']}个行业净流入 / {ST['outflow_n']}个行业净流出</b>（创业板{DB_SP.get('创业板')}亿/科创板{DB_SP.get('科创板')}亿/沪深300成份{DB_SP.get('沪深300成份')}亿）·"
                  f"<b>净流入行业</b>：{DB_IN_STR}；<b>净流出前列</b>：{DB_OUT_STR}。"
                  f"另有数据宝尾盘稿（4398881）报全天主力-109.32亿（尾盘-12.18亿），属另一统计时点口径，并列参考不混加。"),
    "seq": "→".join(f"{d['date']}/{d['main']:+.2f}" for d in C["fund_flow_days"][-6:]) + "（东财口径·12-28流出收敛）",
    "today_note": today_ff["note"],
}

data["margin"] = {
    "series": C["margin_series"], "today_total": MG["rzye"], "delta": MG["delta"],
    "rzye": MG["rzye"], "sse": MG["sse"], "szse": MG["szse"], "latest_date": MG["latest_date"],
    "rzrq_total": MG["rzrq_total"], "d20": MG["d20"], "streak": MG["streak"],
    "note": (f"两融T+1口径（12-25值·T-1）: 融资余额{MG['rzye']}亿（沪{MG['sse']}/深{MG['szse']}/北71.52）·净额<b>{MG['delta']}亿——连续第4日净流出且去杠杆加速（12-24 -7.4→12-25 -89.58），四条件④✗且恶化</b>·"
             f"两融余额{MG['rzrq_total']}亿（较前周-212.78亿）·<b>行业去向: 12-25融资余额减少最多行业为电子-58.90亿/计算机-16.92亿/通信-16.47亿——杠杆资金集中撤出科技成长</b>·"
             f"<b>数据源说明: margin_em.json停更（最新2026-08-17）→本日两融改用数据宝披露值，序列连续性以披露周表核对</b>"),
}
data["industries"] = C["industries"]
data["industries_note"] = (f"行业涨跌幅与资金列=数据宝12-28收盘完整31行业表（<b>{C['up_ind_cnt']}行业上涨/{C['down_ind_cnt']}行业下跌</b>）——"
                           f"<b>领涨: {IND_UP}</b>；<b>跌幅前列: {IND_BOT}</b>。"
                           f"<b>行业资金（{ST['inflow_n']}进/{ST['outflow_n']}出）: 净流入 {DB_IN_STR}亿 vs 净流出前列 {DB_OUT_STR}亿</b>——"
                           f"<b>结构解读: ①通信+1.34%与资金+19.51亿双居首（光通信/CPO/光纤局部复苏·中际旭创北向成交15.47亿第2）为当日最强主线 ②电子-0.97%但资金-36.53亿仍居流出首（流出较12-25的-101.44亿收敛68%）·电子内部「光模块强/半导体弱」分化 ③建筑材料+1.50%领涨（顺周期·稳增长预期）但资金仅+4.94亿·价涨量弱 ④汽车-1.59%领跌+资金-11.87亿流出（年末调仓撤离）</b>")
data["sw_heat_5d"] = {"dates": C["sw_heat_dates"], "rows": C["sw_heat"]}
data["heat_src"] = C["heat_src"]
data["sw_heat_note"] = (f"5日热力({C['sw_heat_dates'][0]}~{C['sw_heat_dates'][-1]})·d5=末5日涨跌幅复利。"
                        f"5日维度: <b>{HEAT_TOP[0][0]}+{HEAT_TOP[0][1]}%居首 / {HEAT_TOP[1][0]}+{HEAT_TOP[1][1]}% / {HEAT_TOP[2][0]}+{HEAT_TOP[2][1]}% / {HEAT_TOP[3][0]}+{HEAT_TOP[3][1]}%</b>——银行/交运/石油石化红利防御占据5日前列（防御主线周线级延续）；"
                        f"5日垫底: <b>{HEAT_BOT[2][0]}{HEAT_BOT[2][1]}% / {HEAT_BOT[1][0]}{HEAT_BOT[1][1]}% / {HEAT_BOT[0][0]}{HEAT_BOT[0][1]}%</b>——通信/电子/综合5日仍深跌（通信虽当日+1.34%反弹但5日-11.84%仍垫底·反弹仅一日未改周线弱势）。")
data["ths_cont"] = C["ths_cont"]
data["concept_matrix"] = C["concept_matrix"]
data["hot_concepts"] = C["hot_concepts"]
data["cold_concepts"] = C["cold_concepts"]

data["limit_pool"] = {
    "zt_count": Z["count"], "dt_count": C["dt"]["count"],
    "dt_pool_em": M["limit_down_pool_em"], "dt_count_machine": C["dt"]["count"],
    "max_lb": None, "max_lb_stock": None,
    "lb_dist": None, "zt_industry_top": None,
    "zhaban_touched": None, "zhaban_total": None,
    "seal_early": None, "seal_afternoon": None,
    "dt_names": None, "dt_names_machine": None, "zbgc_count": None, "seal_rate_real": None,
    "note": (f"涨停{Z['count']}家/跌停{C['dt']['count']}只（收盘披露口径·名禹/东财收评）——<b>结构明细本期未取</b>："
             f"涨跌停池接口采于12-29盘中（实时·非12-28收盘）已弃用，连板梯队/封板率/炸板/跌停行业分布待日更恢复后按T日采集补全；"
             f"媒体披露的当日活跃线索: 军工批量涨停（兰石重装/永鼎股份/立航科技/中京电子）、一带一路（秦川机床3天2板/远信工业20cm/天融信3连板·实为网安主线9日5板）、网安（通鼎互联/榕基软件涨停）。"),
}

data["northbound"] = {
    "amt": NB["amt"], "today_amount": NB["today_amount"], "today_ratio": NB["today_ratio"],
    "top_sh": NB["top_sh"], "top_sz": NB["top_sz"], "as_of": "2026-12-28", "approx": False,
    "days": NB["days"], "note": NB["note"],
}
data["north"] = {
    "amt": NB["amt"],
    "sub": (f"<b>北向成交1431.76亿（占两市12.62%·较12-24放量182.63亿/+14.62%·结束连续缩量）——沪股通691.78/深股通739.97亿</b>·"
            f"<b>十大成交: 深市宁德时代19.52亿居首（+1.20%）、中际旭创15.47亿（+2.01%·光模块复苏印证）、深信服9.01亿（+1.82%·网安）；沪市贵州茅台10.04亿（-0.23%）、药明康德9.03亿（+0.32%）、寒武纪7.33亿（-1.64%）——20只中12涨8跌</b>·"
            f"<b>成交结构指向: 外资活跃度回升但方向分化（新能源/光模块/网安买入 vs 半导体/白酒兑现）·北向ETF成交38.21亿（+15.69亿）</b>·"
            f"<b>宏观外盘: US10Y {US10Y}%（{US10Y_DATE}值·20日+11bp·压制高估值）·USDCNY中间价6.7017（20日{USDC}%）·期指贴水三站403本期未取</b>"),
}
data["stock_flow"] = C["stock_flow"]
data["stock_flow"]["stcn_stocks"] = {"in_total": None, "in_gt10m": 363, "in_gt1y": C["stock_flow"]["in_count"],
                                     "in_top": [{"name": n, "flow": v, "pct": None} for n, v in C["stock_flow"]["in"][:3]],
                                     "out_gt1y": C["stock_flow"]["out_count"],
                                     "out_top": [{"name": n, "flow": v} for n, v in C["stock_flow"]["out"][:3]],
                                     "note": "数据宝披露口径（净流入超千万363只/超亿41只·净流出超亿52只）"}
data["etf_top"] = C["etf_top"]
data["etf_note"] = (f"【汪汪队判定·披露口径（份额库12-15~12-25断档·单日差分不可算）】: ETF整体净申购<b>238.80亿</b>（股票型188.61/宽基型204.56）·"
                    f"<b>已披露核心池12只合计约+{WW['core_net']}亿: 中证500ETF嘉实+68.94亿（份额+27.07亿份）居首 / 创业板ETF易方达+55.31亿 / 沪深300ETF易方达+14.72 / 科创50ETF华夏+10.63 / 沪深300ETF华泰柏瑞+9.51（连续3日净申购·近5日165.13亿）</b>·"
                    f"<b>成交脉冲同向印证（区别于11-25「脉冲≠申购」模式）: 中证500ETF嘉实全天成交75.25亿（近30倍·上市以来历史纪录）·最后50分钟集中成交51.04亿；创业板ETF易方达成交122亿——「尾盘放量+份额大增」同步，属疑似政策资金定向扫货</b>·"
                    f"<b>结构变化: 由12-25「科创50+沪深300双线托底」转向「中证500+创业板中小盘宽基定向承接」——与当日创业板指+0.23%独红、中证500/1000资金流出形成「指数托底·个股自然出清」组合</b>·"
                    f"<b>判定: 「地量日结构化扫货」（疑似·名单为2025年报历史标签）——连续承接延续（上周股票ETF净流入800.08亿·9-28以来累计1.03万亿）·净赎回端: 半导体材料设备ETF三只合计-16.71亿（科技行业ETF遭兑现）</b>")

data["citics_styles"] = C["citics_styles"]
CIT = {s["name"]: s for s in C["citics_styles"]}
fin1, stab1, cons1, cyc1, grow1 = CIT["金融"]["pct"], CIT["稳定"]["pct"], CIT["消费"]["pct"], CIT["周期"]["pct"], CIT["成长"]["pct"]
cons5, grow5, cyc5, fin5, stb5 = CIT["消费"]["r5"], CIT["成长"]["r5"], CIT["周期"]["r5"], CIT["金融"]["r5"], CIT["稳定"]["r5"]
cons60, grow60 = CIT["消费"]["r60"], CIT["成长"]["r60"]

data["citics_note"] = (f"kp_data官方hist停更于{C['kp_last_date']}——申万风格代理（当日点本期未取·沿用12-25代理序列）；"
                       f"5日排序: 金融+{fin5}% > 稳定+{stb5}% > 周期{cyc5}% > 消费{cons5}% > 成长{grow5}%——防御风格5日全面领先·成长5日深跌。"
                       f"期指年化贴水: {FB_STR}。")
data["broad_styles"] = C["broad_styles"]
data["broad_range"] = "2025-10 → 2026-12-28"
data["style_regime"] = {
    "regime": "价值防御延续·成长内部分化·地量日风格收敛（四条件0/4）",
    "report": [{"body": "窗口=30/60日"},
               {"body": (f"更新至2026-12-28（kp官方hist停更于{C['kp_last_date']}·当日点未取）·"
                         f"5日: 金融+{fin5}% > 稳定+{stb5}% > 周期{cyc5}% > 消费{cons5}% > 成长{grow5}%·"
                         f"60日: 消费+{cons60}% vs 成长{grow60}%·红利20日超额+{DIV20}%/60日+{DIV60}%·期指贴水本期未取·代理口径仅作参考")}],
    "conclusion": (f"当日宽基: 国证价值{C['ext']['国证价值']}%/上证50{C['ext']['上证50']}%/沪深300{C['ext']['沪深300']}% vs 国证成长{C['ext']['国证成长']}%/中证500{C['ext']['中证500']}%/中证1000{C['ext']['中证1000']}%——价值微绿·成长微跌·<b>风格差异较12-25（+0.46/-3.91）大幅收敛</b>·"
                   f"5日: <b>金融+{fin5}%/稳定+{stb5}%/周期{cyc5}% vs 成长{grow5}%——成长5日累计深跌未修复</b>·"
                   f"<b>红利: 20日超额+{DIV20}%（12-25 +5.97→继续走阔）·60日超额{DIV60}%——红利防御主线延续且加强</b>·"
                   f"<b>观察: 银行5日+3.43%居首但当日仅+0.20%（数据宝资金-7.79亿流出）——防御主线「价滞量缩」初现·若红利超额后续转弱需重估拥挤度</b>"),
}
data["turnover_note"] = (f"全A成交{TP['today']}亿·{TP['n']}日样本分位<b>{TP['percentile']}%</b>——12-25的{REF_AMT}亿→今日{TP['today']}亿<b>缩量{abs(delta_amt)}亿（{delta_pct}%）</b>，"
                         f"创年内新低。p10（{TP['p10']}亿）与MA20（{TP['ma20']}亿）均远未收复。"
                         f"<b>关键定性: 「地量微跌」——量能年内新低+指数仅微跌（沪指-0.11%·假阳线）·抛压衰竭迹象初现但未确认（需后续放量方向验证）；AI硬件闸门（>10%）与总仓回补条件（>20%）均维持关闭</b>。")
data["four_conditions"] = four_conditions
data["yesterday_review"] = yesterday_review
data["participants"] = {
    "as_of": "2026-12-28", "cards": [], "chart": chart, "external": external,
    "attribution": attribution,
    "attribution_note": (f"结构: 宏观制度期 + 月度汇总 + 日度rolling（末行更新至2026-12-28·日更恢复首期）·"
                         f"<b>模式说明: 12-25曾标注日更暂停转周报·12-29起恢复日更（周报链路并行维护）</b>"),
    "conclusion": "",
}
data["calls"] = {"cards": [], "sig": {}, "participant_impact": {}}
data["ext_benchmarks"] = REF.get("ext_benchmarks")  # patch_daily 会覆盖为当日注入版
data["cross_resonance"] = REF.get("cross_resonance")

json.dump(data, open(f"{OUT}/_assembled_skeleton.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
print("骨架已保存·字段:", len(data.keys()))
print("attribution行数:", len(attribution), "| tail:", attribution[-1]["period"])
print("四条件:", [(r["id"], r["met"]) for r in four_conditions["rules"]], "count", four_conditions["count"])
