#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-25 assemble: _calc.json + REF(12-24) → _assembled_skeleton.json"""
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data/daily/20261225")
C = json.load(open(f"{OUT}/_calc.json", encoding="utf-8"))
REF = json.load(open(os.path.join(ROOT, "data/daily/20261224/dashboard_data.json"), encoding="utf-8"))
EB = json.load(open(f"{OUT}/external_benchmarks.json", encoding="utf-8"))

TP = C["turnover_pct"]
M = C["market"]
MG = C["margin"]
Z = C["zt"]
FT = C["fund_flow_today"]
ST = C["stcn_flow"]
WW = C["etf_tracker"]
NB = C["northbound"]
DB_B = ST.get("breadth") or {}
DB_SP = ST.get("splits") or {}

yesterday_amt = REF["turnover_pct"]["today"]
delta_amt = M["turnover_delta"]
delta_pct = round(delta_amt / yesterday_amt * 100, 2)


def ele_d(k):
    v = C["ele_detail"].get(k)
    return f"{v:+.2f}" if v is not None else "—"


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
DIV20 = round(series["div_excess"][-1], 2)   # 5.97
DIV60 = 16.08                                # collect_participants stdout 实测 div_excess_60d=16.08
US10Y = last_valid(series["us10y_level"])    # 5.04（12-25 美债现货圣诞休市 → 最近有效 12-24）
USDC = round(last_valid(series["usdcny_chg"]), 2)  # -0.11
us_idx = max(i for i, v in enumerate(series["us10y_level"]) if v is not None)
US10Y_DATE = ds[us_idx]

PB = EB.get("percentile_stats", {}).get("basis", {})


def _fb_date():
    try:
        s = EB["sources"]["futures_basis"]["series"]["IH"]
        arr = s["data"] if isinstance(s, dict) and "data" in s else s
        return str(arr[-1][0])[:10]
    except Exception:
        return "2026-12-25"


FB_DATE = _fb_date()
FB_STR = "/".join(f"{k} {PB[k]['today']:.2f}%({PB[k]['rank_pct']:.1f}分位)" for k in ("IH", "IF", "IC", "IM") if k in PB)

EO = EB["sources"]["etf_official"]
EOS = EO.get("summary", {})
_eo_items = [x for x in EO.get("items", []) if x.get("net_yi") is not None]
_eo_sz = [x for x in _eo_items if str(x.get("code", "")).startswith("159")]
_eo_sh = [x for x in _eo_items if not str(x.get("code", "")).startswith("159")]
_sz_net = round(sum(x["net_yi"] for x in _eo_sz), 2)
_sh_net = round(sum(x["net_yi"] for x in _eo_sh), 2)
_eo_all = round(_sz_net + _sh_net, 2)
_eo_top_str = "/".join(f"{x['name']}{x['net_yi']:+.1f}" for x in sorted(_eo_items, key=lambda z: -z["net_yi"])[:5])

WW_TOP_STR = "/".join(f"{n}{v:+.1f}" for n, v in WW["top"][:5])

# 涨停/连板/跌停结构机算
zt_df = pd.read_csv(f"{OUT}/zt_pool.csv")
zt_df["lb"] = pd.to_numeric(zt_df["连板数"], errors="coerce")
lb_dist = C["zt"]["lb_dist"]
lb_dist_str = " / ".join(f"{k}板{v}家" for k, v in sorted(lb_dist.items(), key=lambda kv: -int(kv[0])))
lb_ge2 = zt_df[zt_df["lb"] >= 2].sort_values("lb", ascending=False)
lb_ge2_str = "/".join(f"{r['名称']}{int(r['lb'])}板({r['所属行业']})" for _, r in lb_ge2.iterrows())
lb2_today = set(zt_df[zt_df["lb"] == 2]["名称"])
lb3_today = set(zt_df[zt_df["lb"] == 3]["名称"])
zt_prev_df = pd.read_csv(os.path.join(ROOT, "data/daily/20261224/zt_pool.csv"))
zt_prev_df["lb"] = pd.to_numeric(zt_prev_df["连板数"], errors="coerce")
prev_lb2 = zt_prev_df[zt_prev_df["lb"] == 2]["名称"].tolist()
prev_lb2_promoted = [n for n in prev_lb2 if n in lb3_today]
prev_lb2_rate = round(len(prev_lb2_promoted) / len(prev_lb2) * 100, 1) if prev_lb2 else 0

dt_ind_vc = pd.Series([r[2] for r in C["dt"]["pool_names"]]).value_counts()
DT_IND_STR = "、".join(f"{k}{v}家" for k, v in dt_ind_vc.head(8).items())
dt_rep = pd.read_csv(f"{OUT}/dt_pool.csv")
dt_multi = dt_rep[dt_rep["连续跌停"] >= 2].sort_values("连续跌停", ascending=False)
DT_MULTI_STR = "/".join(f"{r['名称']}{int(r['连续跌停'])}连" for _, r in dt_multi.head(8).iterrows())

# 行业涨跌文本
IND_UP = "/".join(f"{i['name']}{i['pct']:+.2f}%" for i in C["industries"] if i["pct"] > 0.005)
IND_BOT = "/".join(f"{i['name']}{i['pct']:+.2f}%" for i in sorted(C["industries"], key=lambda z: z["pct"])[:8])

# 数据宝资金文本
DB_IND = sorted([i for i in C["industries"] if i["flow"] is not None], key=lambda z: -z["flow"])
DB_IN_STR = "/".join(f"{i['name']}{i['flow']:+.2f}" for i in DB_IND if i["flow"] > 0)
DB_OUT_STR = "/".join(f"{i['name']}{i['flow']:+.2f}" for i in sorted(DB_IND, key=lambda z: z["flow"])[:7])

_t1 = pd.read_csv(f"{OUT}/ths_flow_d1.csv")
_t1["n1"] = pd.to_numeric(_t1["净额"], errors="coerce")
THS_ALL = dict(zip(_t1["行业"], _t1["n1"]))


def ths(k):
    v = THS_ALL.get(k)
    return f"{v:+.2f}" if v is not None else "—"


THS_TOP_STR = "/".join(f"{k}{v:+.2f}" for k, v in C["ths_top"][:6])
THS_BOT_STR = "/".join(f"{k}{v:+.2f}" for k, v in C["ths_bot"][:6])
ELE_DETAIL_STR = "/".join(f"{k}{v:+.2f}" for k, v in sorted(C["ele_detail"].items(), key=lambda kv: -kv[1]))
ELE_SEQ = f"12-22 -318.82→12-23 -148.51→12-24 +25.38→<b>12-25 {C['ele_ths']:+.2f}</b>"
CONCEPT_TOP_STR = "/".join(f"{x['name']}{x['value']:+.2f}" for x in C["hot_concepts"][:8])
_tc = pd.read_csv(f"{OUT}/ths_concept_flow.csv")
_tc["n1"] = pd.to_numeric(_tc["净额"], errors="coerce")
CONCEPT_BOT_STR = "/".join(f"{r['行业']}{r['n1']:+.2f}" for _, r in _tc.sort_values("n1").head(8).iterrows())

CUR_SH = C["indices"][0]["close"]
REF_SH = REF["indices"][0]["close"]
REF_UP_RATIO = REF["market"]["up_ratio"]
REF_AMT = REF["turnover_pct"]["today"]
WW_STREAK = 11  # 12-24 快照记录连续第10日净申购 → 12-25 为第11日

HEAT_TOP = [(r["name"], r["d5"]) for r in C["sw_heat"][:4]]
HEAT_BOT = [(r["name"], r["d5"]) for r in C["sw_heat"][-3:]]

# ---------- 归因追加行 ----------
attribution = [dict(r) for r in REF["participants"]["attribution"]]
if not attribution or attribution[-1]["period"] != "2026-12-25":
    attribution.append({
        "period": "2026-12-25",
        "title": f"放量下跌·科技/机器人退潮·红利与汪汪队逆势托底（四条件0/4·东财跌停{M['limit_down_pool_em']}只）",
        "who": (f"主力/机构大幅派发（东财{FT['main_em']}亿[超大{FT['super']}/大{FT['big']}·小单+{FT['small']}接盘] / 数据宝表{ST['main']}亿 / 腾讯{C['main_net_tx']}亿）"
                f"＋高位题材资金踩踏（机器人概念THS -300.67亿·人形机器人-201.20亿·跌停66只） vs 政府/国家队宽基ETF逆势大额承接（自建core+{WW['core_net']}亿/all+{WW['all_net']}亿·站方官方24只逐项+{_eo_all}亿）＋银行/保险/红利防御抱团（THS银行+28.50/保险+12.18·高股息精选+43.61）"),
        "evidence": (f"沪指-0.72%（{CUR_SH}）/深成-1.60%/创业板-2.18%（收全天最低2189.33）/科创50-2.25%/北证50-3.47% vs 国证价值+0.46%/上证红利+0.24%/上证50-0.27%——「价值红利抗跌·成长小盘重挫」·"
                     f"全A {TP['today']}亿放量{delta_amt}亿（+{delta_pct}%）下跌·分位{TP['percentile']}%（p10 {TP['p10']}亿未收复·沪深{TP['today_sw']}亿）·红盘率{M['up_ratio']}%（{M['up']}/{M['down']}）·"
                     f"申万仅4行业收涨（非银+0.82/银行+0.75/交运+0.26/食饮+0.10）·电子-3.89%领跌·数据宝行业主力电子-101.44亿居首 vs 非银+7.54·东财涨停{M['limit_up']}跌停{M['limit_down_pool_em']}（站方94家·97.1%分位）·最高4板广东鸿图·"
                     f"两融12-24 {MG['delta']}亿（连续第3日负但大幅收窄）·红利20日超额+{DIV20}%（60日{DIV60}%）·12-25圣诞港股休市北向暂停交易·美股/美债现货同休市"),
        "move": (f"<b>演化链: 12-21权重回落个股普涨(0/4)→12-22放量下跌科技重挫(1/4)→12-23缩量普跌红利护盘(0/4)→12-24地量普涨机器人反弹(0/4)→<b>12-25放量下跌·科技/机器人退潮·红利与汪汪队托底(0/4)</b></b>·"
                 f"<b>结构定性: ①12-24「地量普涨」被证伪为一日超跌反抽——次日即放量{delta_amt}亿下跌（成交仍远低于p10线），且跌停由14激增至{M['limit_down_pool_em']}只 ②风格极致切回防御: 成长代理-3.91% vs 金融+0.75%，红利20日超额由+0.74% V型扩至+{DIV20}%，5日热力前三变为银行/交运/石油石化 ③高位题材踩踏、活口收缩至局部: 机器人/AI硬件/AI漫剧批量跌停，仅存量子网安（天融信2板/恒宝3板/格尔软件/启明星辰涨停）、稀土（盛和资源/华宏科技涨停，高盛上调2027氧化镨钕缺口预测至6900吨）、固态电池（科恒股份20cm/龙蟠科技/金龙羽/维科技术涨停，固态电池安全国标启动会催化） ④政府托底方向转向科创50+沪深300: 自建core+{WW['core_net']}亿中科创50易方达+75.5/沪深300华夏+75.2居前，叠加科创50ETF广发(588060)成交89.85亿(环比+1167%)/沪深300ETF华夏83.54亿(环比+1373%)爆量 ⑤两融12-24 -7.4亿去杠杆收敛但未转正</b>·"
                 f"<b>后续观察（转周度跟踪后的跨年周 2026-W53·12-28~12-31四个交易日·1月1日元旦休市）：①节前成交额能否守住1.2万亿及量能分位变化 ②跌停能否回落至<10家与主力能否止流出 ③红利抱团拥挤度与超额持续性（银行5日+2.50%居首后是否过热）④汪汪队宽基净申购能否延续 ⑤科技板块在《2026年出口管制现代化法案》签署预期下的国产替代逻辑与估值压力博弈</b>"),
    })

# ---------- 昨日复核 ----------
yesterday_review = {
    "title": "昨日（12-24）研判复核",
    "source": "2026-12-24快照 calls + 预设触发器（12-27 补跑机器复核，全部使用 12-25 收盘与已披露 T+1 数据）",
    "items": [
        {"cond": "① 总仓5成防御·预设（「①量能分位>10%→行业闸门开闸评估 ②跌停<10家且主力转正→修复确认可评估回补 ③跌停仍>20只→强化防御」）",
         "status": f"→ 预设③触发（强化防御信号）：东财池跌停由14只激增至{M['limit_down_pool_em']}只（远超20只线），量能0.8%未开闸，主力大幅流出；12-24「不追涨不加仓」正确，但5成底仓承受当日下跌，收盘信号升级为「强化防御触发」",
         "evidence": f"<b>量能{TP['today']}亿（+{delta_amt}亿·+{delta_pct}%放量下跌）·分位{TP['percentile']}%（0.4%→0.8%仍远低于10%闸门）</b>·"
                     f"<b>跌停东财池{M['limit_down_pool_em']}只（14→66·+52只），跌幅≥9.9%宽口径{C['dt']['count']}只（含未封死跌停者），站方口径94家（5年分位97.1%）——明确触发「跌停仍>20只→强化防御」</b>·"
                     f"<b>指数/广度: 沪指-0.72%（{REF_SH}→{CUR_SH}）/创业板-2.18%（收全天最低）/科创50-2.25%；红盘率由{REF_UP_RATIO}%跌至{M['up_ratio']}%（{M['up']}涨/{M['down']}跌）</b>·"
                     f"<b>主力: 东财全A {FT['main_em']}亿 / 数据宝表 {ST['main']}亿 / 腾讯 {C['main_net_tx']}亿——三口径同向大幅净流出，12-24「近平衡」被证伪</b>"},
        {"cond": "② AI硬件回补关闭·预设（「电子THS连续第2日正且量能分位回到>10%上方 → 才重启回补评估」）",
         "status": f"✓ 规则验证成功（第13次验证）：电子THS由+25.38亿逆转为 {C['ele_ths']}亿（未连2日正）、量能0.8%未开闸 → 回补维持关闭，避开电子-3.89%领跌",
         "evidence": f"<b>电子THS {C['ele_ths']}亿（{ELE_DETAIL_STR}）——六个电子细分全部净流出，前一日转正即夭折</b>·"
                     f"<b>申万电子 -3.89%（31行业跌幅第1）；数据宝行业资金电子 {ind_flow('电子')}亿居净流出首位</b>·"
                     f"<b>个股: 瑞芯微-10.00%跌停（主力-8.04亿居流出首）/奋达科技跌停/中际旭创-4.20%（-5.29亿）/新易盛-3.36%/寒武纪-3.92%；仅中芯国际+1.76%（+5.06亿）逆势</b>·"
                     f"<b>结论: 12-24未因单日转正追入完全正确，回补闸门继续关闭</b>"},
        {"cond": "③ AI应用观察不持仓·预设（「软件开发资金连续第2日正 + 出现≥4板AI应用新龙头梯队 → 重启评估」）",
         "status": "△ 维持观察不持仓（双条件仍缺）：软件开发THS -6.31亿未连正，最高4板为汽车零部广东鸿图而非AI应用；但量子/网安局部梯队存活（天融信2板、恒宝股份3板、格尔软件/启明星辰涨停）",
         "evidence": "<b>资金: THS软件开发 -6.31亿（昨+18.97→转负未续正），文化传媒 -36.41亿、IT服务 -29.25亿；传媒板块-3.68%（影视院线概念-6.49%·上海电影/龙版传媒/风语筑跌停）</b>·"
                     f"<b>梯队: 最高4板广东鸿图（汽车零部）；软件开发涨停4家（天融信2板/海量数据/启明星辰/格尔软件）为涨停行业最多，但集中在量子/网安/信创活口，无≥4板AI应用龙头</b>·"
                     "<b>亮点单列: 量子/网安为退潮期活口——天融信+10.00%（2板·8天4板·主力+2.52亿）、恒宝股份+9.99%（3板·5天4板）、启明星辰+9.98%（+6.95亿·龙虎榜3家机构买入9171万）、格尔软件+10.01%</b>"},
        {"cond": "④ 汽车链可小仓试错·预设（12-24上调「限总仓内≤1成」；退出条件：「零部件资金回落转负 或 广东鸿图断板 → 退回『观察不追』」）",
         "status": f"✗→退回 退出条件触发（资金转负）：汽车零部件THS由+20.29亿转为 {ths('汽车零部件')}亿、申万汽车-2.17% → 按纪律退回「观察不追」；广东鸿图虽晋级4板但属孤立高标",
         "evidence": f"<b>资金/板块: 汽车零部件THS {ths('汽车零部件')}亿（12-24 +20.29→大幅转负·居THS行业流出第2）、自动化设备{ths('自动化设备')}/通用设备{ths('通用设备')}同步转负；申万汽车 -2.17%、机械设备 -3.27%</b>·"
                     f"<b>概念与个股: THS概念机器人概念-300.67亿/人形机器人-201.20亿（前日+136.79/+137.87大额流入→单日完全逆转）；机器人链华新精科/大业股份/襄阳轴承/巨轮智能跌停；万向钱潮-6.81%/三花智控-1.86%/双环传动-0.70%（主力-4.37亿）；汽车零部占跌停池{int(dt_ind_vc.get('汽车零部', 8))}家居各行业之首（含天普股份5连跌停）</b>·"
                     f"<b>辨别: 广东鸿图+10.01%晋级4板（主力+0.77亿）——未触发「断板」分支但触发「资金转负」分支；单票晋级不改板块退潮，退回「观察不追」</b>"},
        {"cond": "⑤ 金融红利底仓持有·预设（「观察20日超额与银行THS资金能否修复；20日超额转负→恢复减配评估；60日<5%→执行降级」）",
         "status": f"✓ 底仓逻辑强化·警示解除：红利20日超额由+0.74%大幅扩张至 +{DIV20}%（未转负反走强）、60日{DIV60}%；THS银行资金转正居首（+28.50亿），非银/银行领涨行业前两名",
         "evidence": f"<b>超额: 20日 +{DIV20}%（12-23 +2.30→12-24 +0.74→12-25 +{DIV20}% V型回升）·60日 {DIV60}%（>5%线）；上证红利 {C['ext']['上证红利']}% 逆势收红·国证价值 {C['ext']['国证价值']}% vs 国证成长 {C['ext']['国证成长']}%</b>·"
                     f"<b>资金: THS银行 +28.50亿居全行业第1（昨-13.73→大幅转正）/保险 +12.18/证券 +11.87；概念高股息精选+43.61/证金持股+35.31/中特估+31.79包揽概念前三</b>·"
                     f"<b>价格: 非银+0.82%（第1）/银行+0.75%（第2）/交运+0.26%（第3）/食饮+0.10%（第4）；农业银行+2.12%/工商银行+1.47%；中信银行、招商港口、青岛港、瀚蓝环境、华新建材创历史新高；浙江东方涨停、中银证券涨超5%</b>"},
    ],
    "other_checks": [
        {"item": "12-24触发器「量能分位>5%·两融12-24值」",
         "result": f"<b>✗ 量能分位{TP['percentile']}%（全A {TP['today']}亿·放量{delta_amt}亿但属下跌量·p10 {TP['p10']}亿未收复）</b>·"
                   f"<b>△ 两融12-24净额 {MG['delta']}亿（12-23 -88.5→大幅收窄81.1亿至近平衡，但仍为负：连续第3日净流出）·融资余额{MG['rzye']}亿（沪{MG['sse']}/深{MG['szse']}）·d20 {MG['d20']}% → 四条件④仍✗；12-25两融值周日东财未披露，不作补记</b>"},
        {"item": "12-24触发器「电子THS第2日 + 主力转正 + 机器人主线延续」",
         "result": f"<b>✗ 三项全部证伪：电子THS {C['ele_ths']}亿转负；主力东财{FT['main_em']}/腾讯{C['main_net_tx']}亿双双大幅流出；机器人概念THS -300.67亿/人形机器人-201.20亿（前日分别+136.79/+137.87→完全逆转）</b>"},
        {"item": f"12-24高度与梯队「3板广东鸿图→4板·2板{len(prev_lb2)}家晋级率」",
         "result": f"<b>△ 高度3→4（广东鸿图4板独苗），但连板总数由{int((zt_prev_df['lb'] >= 2).sum())}家降至 {int((zt_df['lb'] >= 2).sum())}家（{lb_dist_str}）——{lb_ge2_str}</b>·"
                   f"<b>昨2板{len(prev_lb2)}家仅 {len(prev_lb2_promoted)} 只晋级（{'/'.join(prev_lb2_promoted)}，晋级率{prev_lb2_rate}%）；断板股九安医疗2连跌停/东方海洋-7.23%/德豪润达等回落</b>"},
        {"item": "12-24汪汪队托底与红利超额",
         "result": f"<b>✓ 汪汪队承接加码（自建全口径单日core+{WW['core_net']}亿/all+{WW['all_net']}亿，TOP {WW_TOP_STR}；站方官方24只逐项+{_eo_all}亿）；宽基ETF成交爆量（科创50ETF广发89.85亿环比+1167%/沪深300ETF华夏83.54亿环比+1373%）</b>·"
                   f"<b>✓ 红利20日超额+{DIV20}%（12-24警示的「超额转负」未发生，反V型回升）</b>"},
    ],
    "score_discipline": ("规则遵守总评: 防御框架未破戒（总仓未因12-24普涨加仓·AI硬件未回补·AI应用未追高·红利底仓未减）·4卡维持原纪律或正确退出，1卡（④汽车链小仓试错）新增试错被次日板块资金证伪但退出条件当日触发"
                         "·<b>12-24预设项复核: ✓ 3项（AI硬件回补关闭避开大跌 / 金融红利底仓走强且银行资金修复 / 汪汪队与红利托底加码）；✗→退回 1项（汽车链资金转负退回观察不追）；△ 1项（AI应用维持观察但量子网安局部活跃）</b>"
                         "·<b>判定修正（显式写入）: ①总仓信号由12-24「5成维持·不强化不放松」按预设③修正为「强化防御信号触发」（仅作规则记录，非交易建议）②汽车链由12-24「可小仓试错≤1成」退回「观察不追」——事后看12-24在低量能闸门下上调试错偏早，教训归入体系：量能<10%闸门期间不新增行业试错仓</b>"),
    "verdict": (f"放量下跌·科技/机器人退潮·红利与汪汪队逆势托底·四条件0/4（沪指-0.72%报{CUR_SH}/深成-1.60%/创业板-2.18%收最低/科创50-2.25%，北证50-3.47%；国证价值+0.46%/上证红利+0.24%逆势；"
                f"全A {TP['today']}亿放量{delta_amt}亿下跌·分位{TP['percentile']}%；{M['up']}涨/{M['down']}跌；东财涨停{M['limit_up']} vs 跌停{M['limit_down_pool_em']}（站方94家·97.1%分位）·真实封板率{Z['seal_rate']}%；"
                f"主力三口径大流出（东财{FT['main_em']}/数据宝表{ST['main']}/腾讯{C['main_net_tx']}亿）；电子THS {C['ele_ths']}亿转负；申万仅4行业收涨；两融12-24 -7.4亿连续3日负但收窄；"
                f"汪汪队自建core+{WW['core_net']}亿/官方逐项+{_eo_all}亿；红利20日超额+{DIV20}%；北向圣诞休市暂停 → 触发强化防御信号·汽车链退回观察不追）"),
}

# ---------- 四条件 ----------
prev_seq = REF["four_conditions"]["count_note"].split("—— 序列:")[-1].strip()
four_conditions = {
    "asof": "2026-12-25",
    "rules": [
        {"id": 1, "rule": "量能分位>20%", "value": TP["percentile"], "threshold": 20, "met": False,
         "trend": f"<b>0.4%→{TP['percentile']}%（全A {TP['today']}亿·较昨放量{delta_amt}亿/+{delta_pct}%·沪深{TP['today_sw']}亿）——仍处极低分位（连续第10日<10%·p10 {TP['p10']}亿/MA20 {TP['ma20']}亿未收复）</b>·"
                  f"<b>性质变化: 12-24「缩量普涨」→12-25「放量下跌」——成交额放大伴随创业板-2.18%、跌停{M['limit_down_pool_em']}只，说明放量来自抛压释放而非增量进场</b>·"
                  f"<b>闸门: 量能<10%→AI硬件行业闸门继续关闭；距总仓>20%门槛极远 → 条件①✗</b>"},
        {"id": 2, "rule": "跌停<10家", "value": M["limit_down_pool_em"], "threshold": 10, "met": False,
         "trend": f"<b>{M['limit_down_pool_em']}只（东财池·12-24的14只→激增52只）远超10家线✗，且触发「>20只=强化防御」阈值</b>·"
                  f"<b>多口径印证: 跌幅≥9.9%宽口径（含未封死跌停者）{C['dt']['count']}只；站方5年分位序列当日跌停94家、分位97.1%（中位数仅13家）；媒体口径90~94只跌停</b>·"
                  f"<b>跌停结构: {DT_IND_STR}；连跌股延续（{DT_MULTI_STR}）叠加新晋高位题材跌停（瑞芯微/常山北明/九安医疗/上海电影/华新精科/大业股份/襄阳轴承等）</b>"},
        {"id": 3, "rule": "电子资金连续2日以上转正", "value": f"{C['ele_ths']}亿(THS口径·转负)", "threshold": "≥2日", "met": False,
         "trend": f"<b>电子THS合计 {C['ele_ths']}亿（{ELE_SEQ}）——12-24的+25.38亿仅维持1日即逆转为大额流出，「连续2日以上」重新计数失败</b>·"
                  f"<b>细分: {ELE_DETAIL_STR}——六个细分全部净流出</b>·"
                  f"<b>交叉口径: 数据宝31行业表电子主力 {ind_flow('电子')}亿（行业流出第1）；通信THS {ths('通信设备')}亿/申万通信-3.51%同步下杀</b>"},
        {"id": 4, "rule": "两融净额转正", "value": MG["delta"], "threshold": 0, "met": False,
         "trend": f"<b>12-22 -86.7→12-23 -88.5→12-24 {MG['delta']}亿（T+1口径·今日揭晓12-24值）——连续第3日净流出，四条件④✗；但净流出额收窄81.1亿至近平衡，去杠杆速度放缓</b>·"
                  f"<b>融资余额{MG['rzye']}亿（沪{MG['sse']}/深{MG['szse']}）·两融余额{MG['rzrq_total']}亿·20日变化 {MG['d20']}%</b>·"
                  f"<b>提示: -7.4亿对应12-24普涨日（杠杆资金未借反弹加仓）；12-25大跌日的杠杆变化东财周日尚未披露，不估填</b>"},
    ],
    "count": 0,
    "count_note": ("0/4（量能✗0.8%放量下跌+跌停✗66只(>20强化线)+电子✗-149.15亿转负+两融✗-7.4亿连续3日负）—— 序列: " + prev_seq + "→12-25的0/4"),
    "gate_scope": (f"分位>20%=总仓回补条件之一；分位>10%=行业仓(AI硬件链)加仓前置。今日分位{TP['percentile']}%——<b>连续第10日<10%→AI硬件行业闸门维持关闭</b>·"
                   f"<b>总仓第2批窗口三前置 0/3（量能✗{TP['percentile']}%<10%·跌停✗{M['limit_down_pool_em']}只≥10·主力转正✗[东财{FT['main_em']}/腾讯{C['main_net_tx']}亿]）——窗口关闭</b>·"
                   f"<b>退潮风控触发: 东财池跌停{M['limit_down_pool_em']}只（>20只阈值）→ 触发「强化防御」信号（仅作规则记录；日更已暂停，自下周起转周度跟踪）</b>"),
    "met_count": 0, "total": 4,
}

# ---------- fund_flow days ----------
today_ff = {
    "date": "12/25", "main": FT["main"], "main_pct": FT["main_pct"],
    "super": FT["super"], "super_pct": FT["super_pct"],
    "big": FT["big"], "big_pct": FT["big_pct"],
    "mid": FT["mid"], "mid_pct": FT["mid_pct"],
    "small": FT["small"], "small_pct": FT["small_pct"],
    "super_in": None, "super_out": None, "big_in": None, "big_out": None,
    "mid_in": None, "mid_out": None, "small_in": None, "small_out": None,
    "main_stcn": ST["main"], "super_stcn": None,
    "main_em": FT["main_em"], "main_em_pct": FT["main_em_pct"],
    "main_in": C["main_in_tx"], "main_out": round(-abs(C["main_out_tx"]), 1),
    "main_stcn2": ST["main"], "main_stcn_pct": FT["main_pct"],
    "tail_main": None, "tail_hs300": None,
    "main_in_note": "main_in/out=腾讯个股口径汇总(zllr/zllc)；main=数据宝表口径，main_em与五档为东财全A口径，三者不可混加",
    "note": (f"三口径并列（不可混加）: 数据宝《资金流向日报》31行业表 main={FT['main']}亿（{FT['main_pct']}%，5进/26出·创业板{DB_SP.get('创业板')}/科创板{DB_SP.get('科创板')}/沪深300成份{DB_SP.get('沪深300成份')}） / "
             f"东财全A main_em={FT['main_em']}亿（{FT['main_em_pct']}%，五档 超大{FT['super']}/大{FT['big']}/中{FT['mid']}/小{FT['small']}） / 腾讯个股 {C['main_net_tx']}亿（main_in {C['main_in_tx']}/main_out {C['main_out_tx']}）。本行 super/big/mid/small 属东财五档口径，仅与 main_em 配套解读。"),
}
ref_days = REF["fund_flow"]["days"]
ff_days = [today_ff] + [dict(d) for d in ref_days[:-1]]

# ---------- 组装 ----------
data = {}
data["date"] = "20261225"
data["date_display"] = f"2026-12-25 · 周五 · 放量下跌·科技退潮·红利与汪汪队托底（四条件0/4·北向休市）"
data["generated_at"] = "2026-12-27 12:50（补跑12-25收盘数据）"
data["meta_chips"] = [
    "数据日期 2026-12-25 · 周五（圣诞节港股/美股休市·北向暂停·补跑于12-27）",
    f"全A成交 {TP['today']}亿 · 放量{delta_amt}亿（+{delta_pct}%）下跌 · 分位<b>{TP['percentile']}%</b> · {M['up']}涨/{M['down']}跌（红盘率{M['up_ratio']}%） · <b>东财涨停{M['limit_up']} vs 跌停{M['limit_down_pool_em']}</b> · 最高4板（广东鸿图）",
    f"主力大幅流出: 东财全A <b>{FT['main_em']}亿</b>（超大{FT['super']}/大{FT['big']}/中{FT['mid']}/小+{FT['small']}） · 数据宝表 {ST['main']}亿（5进/26出） · 腾讯个股 {C['main_net_tx']}亿",
    f"行业资金分化: 数据宝仅5行业净流入（非银+7.54/交运+2.13/环保+0.76/美容+0.52/社服+0.02）vs 电子-101.44/机械-49.23/通信-38.56 —— 电子THS <b>{C['ele_ths']}亿</b>转负",
    f"北向 <b>休市暂停（0亿）</b> · 两融12-24 <b>{MG['delta']}亿</b>（连续第3日负但收窄·余额{MG['rzye']}亿） · 汪汪队全口径core+{WW['core_net']}亿/官方逐项+{_eo_all}亿（宽基托底加码）",
    "【四条件<b>0/4</b>·量能✗0.8%放量下跌+跌停✗66只(>20强化线)+电子✗-149.15亿+两融✗-7.4亿】【触发强化防御信号（规则记录）·汽车链退回观察不追】【红利20日超额+5.97%逆势走阔→底仓逻辑强化】",
    "【补跑与口径说明】12-27补跑12-25全量链：数据宝31行业表经独立搜索通道取原文（stcn直连405限流）并逐行业核对；汪汪队/站方ETF均为沪深12-25全口径；北向因圣诞休市为0；缺失值一律不估填",
]
data["narrative"] = {}

TP["prev_amt"] = yesterday_amt
TP["extreme_note"] = (f"样本{TP['n']}日（中位{TP['median']:.0f}亿·p90 {TP['p90']}亿·p10 {TP['p10']}亿）——今日全A {TP['today']}亿（沪深{TP['today_sw']}亿）·分位{TP['percentile']}%，"
                      f"较昨{yesterday_amt}亿放量{delta_amt}亿（+{delta_pct}%）；<b>但当日为放量下跌（创业板-2.18%/跌停66只），量能放大不代表买盘增量；&gt;10%=AI硬件闸门，&gt;20%=总仓第2批前置</b>")
data["turnover_pct"] = TP

M["note"] = (f"涨跌家数=腾讯全A快照（{M['up']}涨/{M['down']}跌/{M['flat']}平·红盘率{M['up_ratio']}%）·数据宝口径并存（可交易A股上涨{DB_B.get('up')}只/占比{DB_B.get('up_ratio')}%/下跌{DB_B.get('down')}只）·"
             f"涨停东财池{M['limit_up']}家（原始{Z['zt_raw_n']}行无停牌异常·机器{M['limit_up_machine']}·较12-24的62家减少38家）·跌停东财池{M['limit_down_pool_em']}只（跌幅≥9.9%宽口径{C['dt']['count']}含未封板/20cm·较12-24的14只增加52只）——"
             f"<b>跌停66只远超20只退潮线，站方5年分位序列跌停94家（97.1%分位）</b>；全A成交{TP['today']}亿（沪深两市{TP['today_sw']}亿）较昨{yesterday_amt}亿<b>放量{delta_amt}亿（+{delta_pct}%）</b>，但呈放量下跌；12-25港股圣诞休市北向暂停交易。")
data["market"] = M
data["indices"] = C["indices"]
data["ext"] = C["ext"]
data["fund_flow"] = {
    "days": ff_days, "today": today_ff,
    "splits": {"创业板": DB_SP.get("创业板"), "科创板": DB_SP.get("科创板"), "沪深300成份": DB_SP.get("沪深300成份"),
               "note": "数据宝《资金流向日报》12-25行业表原文口径（创业板-126.66/科创板-20.37/沪深300成份-148.03亿），与东财/腾讯口径不可混加"},
    "note_stcn": (f"<b>数据宝《资金流向日报》12-25行业表已入库（stcn直连405限流→独立搜索通道提取表格，31行业与申万官网涨跌幅逐位核对一致）</b>：主力全天净流出 <b>{ST['main']}亿</b>，"
                  f"<b>{ST['inflow_n']}个行业净流入 / {ST['outflow_n']}个行业净流出</b>（创业板{DB_SP.get('创业板')}亿/科创板{DB_SP.get('科创板')}亿/沪深300成份{DB_SP.get('沪深300成份')}亿）·"
                  f"<b>净流入行业</b>：{DB_IN_STR}；<b>净流出前列</b>：{DB_OUT_STR}——电子单行业流出超百亿，非银金融为最大避风港。"
                  f"另有数据宝Wind口径文字稿（4396817）报主力-319.08亿，属另一统计口径，并列参考不混加。"),
    "seq": "→".join(f"{d['date']}/{d['main']:+.2f}" for d in json.load(open(f"{OUT}/fund_flow_em.json", encoding="utf-8"))["days"][-6:]) + "（东财全A口径·12-25重新放大至-472.54亿）",
    "today_note": today_ff["note"],
}

data["margin"] = {
    "series": C["margin_series"], "today_total": MG["rzye"], "delta": MG["delta"],
    "rzye": MG["rzye"], "sse": MG["sse"], "szse": MG["szse"], "latest_date": MG["latest_date"],
    "rzrq_total": MG["rzrq_total"], "d20": MG["d20"], "streak": MG["streak"],
    "note": f"两融T+1口径（12-24值·T-1）: 融资余额{MG['rzye']}亿（沪{MG['sse']}/深{MG['szse']}）·净额<b>{MG['delta']}亿——连续第3日净流出（12-22 -86.7→12-23 -88.5→12-24 -7.4），四条件④仍✗，但净流出额大幅收窄81.1亿逼近平衡</b>·"
            f"<b>20日 {MG['d20']}%</b>·两融余额{MG['rzrq_total']}亿·<b>含义: 12-24普涨日杠杆资金并未借反弹加仓（仍小幅净流出7.4亿），反映杠杆资金对反弹持续性存疑；-7.4亿仅确认12-24，12-25大跌日杠杆变化周日东财尚未披露，不做估填</b>",
}
data["industries"] = C["industries"]
data["industries_note"] = (f"行业涨跌幅=申万官网当日收盘口径（机器计数<b>{C['up_ind_cnt']}行业上涨/{C['down_ind_cnt']}行业下跌/{C['flat_ind_cnt']}行业平盘</b>）——"
                           f"<b>收涨仅4个: {IND_UP}（家电0.00%平盘）；跌幅前列: {IND_BOT}</b>。"
                           f"<b>行业资金列（数据宝31行业表·{ST['inflow_n']}进/{ST['outflow_n']}出）: 净流入 {DB_IN_STR} 亿 vs 净流出前列 {DB_OUT_STR} 亿</b>——"
                           f"<b>注意背离: 银行虽涨+0.75%但数据宝主力-8.45亿（涨的是国有大行权重，中小银行与个股流出）；而保险/券商等非银+7.54亿与价同步；家电平盘却流出8.61亿</b>·"
                           f"<b>THS 细分对照（口径不同不可混加）: 净流入 {THS_TOP_STR} vs 净流出 {THS_BOT_STR}（THS合计{C['ths_sum']}亿）——银行/保险/券商在THS口径同样大额流入，大金融防御获双口径确认</b>")
data["sw_heat_5d"] = {"dates": C["sw_heat_dates"], "rows": C["sw_heat"]}
data["heat_src"] = C["heat_src"]
data["sw_heat_note"] = (f"5日热力({C['sw_heat_dates'][0]}~{C['sw_heat_dates'][-1]})·d5=末5日涨跌幅复利。"
                        f"5日维度: <b>{HEAT_TOP[0][0]}+{HEAT_TOP[0][1]}%居首 / {HEAT_TOP[1][0]}+{HEAT_TOP[1][1]}% / {HEAT_TOP[2][0]}+{HEAT_TOP[2][1]}% / {HEAT_TOP[3][0]}+{HEAT_TOP[3][1]}%</b>——银行/交运/能源红利占据5日前列（与12-24机器人一日行情形成鲜明对照，机器人链5日排名已大幅回落）；"
                        f"5日垫底: <b>{HEAT_BOT[2][0]}{HEAT_BOT[2][1]}% / {HEAT_BOT[1][0]}{HEAT_BOT[1][1]}% / {HEAT_BOT[0][0]}{HEAT_BOT[0][1]}%</b>——通信/电子/综合5日重挫，科技退潮具有周线级别持续性（与2026-W52周报通信-12.25%领跌相互印证）。")
data["ths_cont"] = C["ths_cont"]
data["concept_matrix"] = C["concept_matrix"]
data["hot_concepts"] = C["hot_concepts"]
data["cold_concepts"] = C["cold_concepts"]

data["limit_pool"] = {
    "zt_count": C["zt"]["count"], "dt_count": C["dt"]["count"],
    "dt_pool_em": M["limit_down_pool_em"], "dt_count_machine": C["dt"]["count"],
    "max_lb": Z["max_lb"], "max_lb_stock": Z["max_lb_stock"],
    "lb_dist": Z["lb_dist"], "zt_industry_top": Z["industry_top"],
    "zhaban_touched": Z["zhaban_touched"], "zhaban_total": Z["zhaban_total"],
    "seal_early": Z["seal_early"], "seal_afternoon": Z["seal_afternoon"],
    "dt_names": C["dt"]["names"], "zbgc_count": Z["zbgc_count"], "seal_rate_real": Z["seal_rate"],
    "note": (f"涨停东财池{Z['count']}家（原始{Z['zt_raw_n']}行无停牌异常·机器{M['limit_up_machine']}·12-24为62家→减少38家）·<b>跌停东财池{C['dt']['pool_em']}只（12-24为14只→增加52只；站方口径94家·97.1%分位）</b>·"
             f"<b>高度4板（广东鸿图·汽车零部·+10.01%·4连板晋级）·连板梯队: {lb_ge2_str}·1板17家（{lb_dist_str}）——高度升至4板但连板家数由{int((zt_prev_df['lb'] >= 2).sum())}家骤降至{int((zt_df['lb'] >= 2).sum())}家</b>·"
             f"<b>昨2板{len(prev_lb2)}家仅{len(prev_lb2_promoted)}家晋级（{'/'.join(prev_lb2_promoted)}·晋级率{prev_lb2_rate}%）</b>·"
             f"<b>涨停行业: 软件开发4家居首（天融信2板/海量数据/启明星辰/格尔软件——量子与网安活口）+电池3（科恒股份20cm/龙蟠科技/维科技术——固态电池）+造纸2+汽车零部1（仅广东鸿图，昨日11家涨停潮大幅退潮）</b>·"
             f"<b>跌停池结构: {DT_IND_STR}；连跌停高位股 {DT_MULTI_STR}</b>·"
             f"<b>真实封板率{Z['seal_rate']}%（炸板未回封{Z['zbgc_count']}家·涨停股曾开板{Z['zhaban_touched']}家/合计{Z['zhaban_total']}次·早封{Z['seal_early']}/午后{Z['seal_afternoon']}）——较12-24的72.9%回落11.4pct，封板难度显著加大</b>"),
}

data["northbound"] = {
    "amt": NB["amt"], "today_amount": 0, "today_ratio": 0.0,
    "top_sh": [], "top_sz": [], "as_of": "2026-12-25", "approx": False,
    "days": NB["days"], "note": NB["note"],
}
data["north"] = {
    "amt": 0,
    "sub": (f"<b>12-25北向成交额0亿（圣诞节港股休市，沪股通/深股通北向交易暂停服务）——东财datacenter北向序列停留在12-24（1249.13亿）属休市正常状态而非漏数；日度曲线保留至12-24，避免休市0值扭曲刻度</b>·"
            f"<b>当日A股为纯内资博弈：在外资通道缺席、美股/美债现货同步休市的背景下，科技成长板块仍出现大额流出（电子数据宝-101.44亿），说明抛压主要来自内资年末结算与调仓</b>·"
            f"<b>宏观外盘（休市前最后值）: US10Y {US10Y}%（{US10Y_DATE}值，12-25美债休市；20日+10bp）·USDCNY中间价6.7004（20日{USDC}%）·期指年化贴水（站方{FB_DATE}）: {FB_STR}——IH/IF贴水仍处75~82分位偏高水平</b>"),
}
data["stock_flow"] = C["stock_flow"]
data["stock_flow"]["stcn_stocks"] = {"in_total": None, "in_gt10m": None, "in_gt1y": None,
                                     "in_top": [{"name": None, "flow": None, "pct": None}],
                                     "out_gt1y": None, "out_top": [{"name": None, "flow": None}]}
data["etf_top"] = C["etf_top"]
data["etf_note"] = (f"ETF成交榜·宽基ETF合计约{C['etf_wide']['amt']}亿（占全A {C['etf_wide']['pct']}%）。"
                    f"<b>【汪汪队判定（12-27补跑·T+1全口径：沪深ETF份额均已更新至12-25，基准{WW['base_date']}→20261225单日差分）: 核心池+{WW['core_net']}亿 / 全名单+{WW['all_net']}亿·成交{WW['amt']}亿——连续第{WW_STREAK}日净申购，且力度显著加大（12-24混合+171.2亿→12-25全口径+{WW['core_net']}亿）</b>·"
                    f"<b>TOP申购: {WW_TOP_STR}——方向由沪深300单点托底扩展为「科创50+沪深300」双线承接（科创50易方达+75.5亿居首）</b>·"
                    f"<b>站方官方口径（prev_share_date全为20261224·同为12-25全T日逐项加总）: 沪15只+{_sh_net}亿 + 深9只+{_sz_net}亿 = 24只合计 +{_eo_all}亿（TOP: {_eo_top_str}）；站方summary净申购{round(EOS.get('all_net_yi', 0), 2)}亿仅覆盖{EOS.get('coverage')}只（口径较窄，与24只逐项合计并列展示不混加）</b>·"
                    f"<b>市场印证: 当日宽基ETF尾盘/午后异常放量——科创50ETF广发(588060·不在24只名单内)成交89.85亿元创上市新高（环比+1167%·换手99.8%），沪深300ETF华夏(510330)成交83.54亿元（环比+1373%）；「多只宽基ETF午后放量拖抬科技权重」（澎湃）与份额大额净申购互证，属「疑似国家队/政策资金托底」特征</b>·"
                    f"<b>判定: 沪指-0.72%未达「大跌<-1%」阈值，但核心池净申购{WW['core_net']}亿远超「温和承接50亿」线并达强托底量级 → 「疑似强力承接/托底」（份额增长≠汇金独买，名单为2025年报历史标签）</b>")

data["citics_styles"] = C["citics_styles"]
CIT = {s["name"]: s for s in C["citics_styles"]}
fin1, stab1, cons1, cyc1, grow1 = CIT["金融"]["pct"], CIT["稳定"]["pct"], CIT["消费"]["pct"], CIT["周期"]["pct"], CIT["成长"]["pct"]
cons5, grow5, cyc5, fin5, stb5 = CIT["消费"]["r5"], CIT["成长"]["r5"], CIT["周期"]["r5"], CIT["金融"]["r5"], CIT["稳定"]["r5"]
cons60, grow60, cyc60, fin60, stb60 = CIT["消费"]["r60"], CIT["成长"]["r60"], CIT["周期"]["r60"], CIT["金融"]["r60"], CIT["稳定"]["r60"]

data["citics_note"] = (f"kp_data官方hist停更于{C['kp_last_date']}——当日为申万风格代理点（第{C['n_proxy_pts']}组代理点）；当日映射: 金融=银行({fin1}%)/稳定=低市净率({stab1}%)/消费=食品饮料({cons1}%)/周期=石油石化({cyc1}%)/成长=高市盈率({grow1}%)。"
                       f"<b>今日排序: 金融+{fin1}% > 稳定+{stab1}% > 消费+{cons1}% > 周期{cyc1}% > 成长{grow1}%——「金融领涨·成长暴跌」（与12-24「成长领涨第1、金融第3」完全颠倒）</b>·"
                       f"期指年化贴水（站方{FB_DATE}）: {FB_STR}。")
data["broad_styles"] = C["broad_styles"]
data["broad_range"] = "2025-10 → 2026-12-25"
data["style_regime"] = {
    "regime": "价值红利逆势·成长小盘重挫·风格单日内完全逆转（四条件0/4）",
    "report": [{"body": "窗口=30/60日"},
               {"body": (f"更新至2026-12-25（kp官方hist停更于{C['kp_last_date']}·当日为申万风格代理点：金融→银行{fin1:+}%/稳定→低市净率{stab1:+}%/消费→食品饮料{cons1:+}%/周期→石油石化{cyc1:+}%/成长→高市盈率{grow1:+}%）·"
                         f"5日: 金融+{fin5}% > 稳定+{stb5}% > 周期+{cyc5}% > 消费{cons5}% > 成长{grow5}%——成长5日深跌近9pct·"
                         f"60日: 消费+{cons60}% > 金融+{fin60}% > 稳定+{stb60}% > 周期{cyc60}% > 成长{grow60}%·红利20日超额+{DIV20}%/60日+{DIV60}%·期指贴水（{FB_DATE}）{FB_STR}·代理口径仅作参考")}],
    "conclusion": (f"当日<b>金融+{fin1}%（银行）> 稳定+{stab1}%（低市净率）> 消费+{cons1}%（食饮）> 周期{cyc1}%（石油石化）> 成长{grow1}%（高市盈率）——金融第1、成长垫底（较12-24成长第1、金融第3完全逆转）</b>·"
                   f"<b>宽基: 国证价值{C['ext']['国证价值']}%/上证红利{C['ext']['上证红利']}%/上证50{C['ext']['上证50']}%/沪深300{C['ext']['沪深300']}% vs 国证成长{C['ext']['国证成长']}%/中证500{C['ext']['中证500']}%/中证1000{C['ext']['中证1000']}%/国证2000{C['ext']['国证2000']}%/北证50{C['ext']['北证50']}%——「价值红利独红·小盘成长重挫」</b>·"
                   f"<b>国证价值+{C['ext']['国证价值']}% vs 国证成长{C['ext']['国证成长']}%（价值单日跑赢 {round(C['ext']['国证价值'] - C['ext']['国证成长'], 2)}pct）</b>·"
                   f"5日: <b>金融+{fin5}%/稳定+{stb5}%/周期+{cyc5}%/消费{cons5}%/成长{grow5}%——成长5日累计-8.84%</b>·"
                   f"60日: <b>消费+{cons60}%/金融+{fin60}%/稳定+{stb60}% vs 成长{grow60}%（60日差距{round(cons60 - grow60, 2)}pct）</b>·"
                   f"<b>红利: 20日超额+{DIV20}%（V型大幅扩张）·60日超额{DIV60}%——12-24的「红利退潮」仅为一日假象</b>·"
                   f"<b>持续性与拥挤度: ①红利方向获价格（非银/银行领涨）+资金（THS银行/保险/证券流入+高股息概念前三）+超额（20日+5.97%）三重确认，成为弱势中唯一主线 ②但需警惕「高拥挤度下的避险抱团」：银行5日+2.50%居首、多股创历史新高，若成长超跌反抽可能引发红利短线兑现；中信建投提示家电处高拥挤预警、银行拥挤度71.1%分位中性</b>"),
}
data["turnover_note"] = (f"全A成交{TP['today']}亿·{TP['n']}日样本分位<b>{TP['percentile']}%</b>——昨日{REF_AMT}亿→今日{TP['today']}亿<b>放量{delta_amt}亿（+{delta_pct}%）</b>，"
                         f"沪深交易所股票成交{TP['today_sw']}亿（较昨11983亿放量282亿）。分位虽由0.4%微升至0.8%，但p10（{TP['p10']}亿）与MA20（{TP['ma20']}亿）均遥不可及。"
                         f"<b>关键定性: 「放量下跌」——成交额增加近300亿伴随超4700股下跌、创业板收最低、跌停66只，属抛压释放与资金撤离而非增量买盘；AI硬件闸门（>10%）与总仓回补条件（>20%）均维持关闭</b>。")
data["four_conditions"] = four_conditions
data["yesterday_review"] = yesterday_review
data["participants"] = {
    "as_of": "2026-12-25", "cards": [], "chart": chart, "external": external,
    "attribution": attribution,
    "attribution_note": (f"结构: 宏观制度期 + 月度汇总 + 日度rolling（末行更新至2026-12-25；12-25对12-24预设的复核见「昨日复核」后验单列）·"
                         f"<b>模式说明: 12-25为本链最后一期日度归因行（日更调度已暂停）；自2026-W53（12-28~12-31，跨年周）起，趋势归因切换为按周更新（见周报链路 attribution_weekly.json），不再逐日追加</b>"),
    "conclusion": "",
}
data["calls"] = {"cards": [], "sig": {}, "participant_impact": {}}
data["ext_benchmarks"] = REF.get("ext_benchmarks")  # patch_daily 会覆盖为当日注入版
data["cross_resonance"] = json.load(open(f"{OUT}/cross_resonance.json", encoding="utf-8")) if os.path.exists(f"{OUT}/cross_resonance.json") else REF.get("cross_resonance")

json.dump(data, open(f"{OUT}/_assembled_skeleton.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
print("骨架已保存·字段:", len(data.keys()))
print("attribution行数:", len(attribution), "| tail:", attribution[-1]["period"])
print("四条件:", [(r["id"], r["met"]) for r in four_conditions["rules"]], "count", four_conditions["count"])
print("昨2板晋级:", prev_lb2_promoted, prev_lb2_rate, "| 今连板", int((zt_df["lb"] >= 2).sum()))
print("FB_DATE", FB_DATE, FB_STR)
