#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-11 快照机器计算 → data/daily/20261211/_calc.json
当日链路:
①高低切换日: 沪指-0.65%(3629.10·盘中最低3604.43获承接)/深成指-1.03%/创业板指-0.96%(低开回升尾盘一度翻红)/科创50-2.82%领跌
  ——红盘率52.37%(2924涨/2479跌·涨多跌少)=「指数跌个股涨」权重科技拖累结构·外部利空(隔夜美股暴跌:道指-3.13%/标普-2.91%/纳指-3.03%/费半-4.69%
  +美联储加息25bp至4.00-4.25%点阵图偏鹰2027还要加2-3次+美涉华芯片法案纳入国防授权法案)vs内部政策托底(中央经济工作会议12-9~10定调「完善资本市场稳市机制」);
②量能: 全A 17247亿·放量460亿(16787→17247·16.4%→19.7%分位连续2日回升·差0.3pct未达20%总仓线)·MA20 16414亿已站上;
③fund_flow: 三口径同向转负——数据宝-189.65(31行业表加总闭合·13净流入/18净流出)/东财网页-229.19(超大单-138.18/大单-91.01/中单-69.55/小单+298.74
  ——中单负小单大正=「主力撤+散户接」回归)/腾讯个股-232.0·splits: 创业板-35.71/科创板-0.45/沪深300成份-122.75全负;
④数据宝31行业表: 13净流入/18净流出——公用事业+14.76亿居首(0.94%·华电辽能等电力涨停潮)/电力设备+10.03/基础化工+8.62
  ·计算机-59.67亿流出居首(-2.30%)/电子-40.07(-2.64%·跌幅榜第1)——高低切换: 消费防御承接vs科技集中兑现;
⑤两融T+1最新12-10: 融资余额22059.8亿·净额+87.2亿连续第3日转正(73.6→18.7→87.2·放大);
⑥自建汪汪队第23日: 【12-10官方重构core=+73.3亿(沪市+21.5今日腾讯揭晓[科创50华夏+14.4/中证500南方+6.6/上证50华夏+5.7中小盘科创主导]
  +昨日深市+51.7站方互证)——「大跌日强托底」模式再确认(12-04+205.2→12-09-9.8观望→12-10+73.3承接恢复)]
  ·今日12-11: 深市-3.8温和净赎回(站方互证9/9第9次完全一致)·沪市明日揭晓;
⑦北向: 巨灵口径2918.60亿/占两市17.03%(较12-10的2126.74亿/12.76%大幅放量39%·下跌日外资参与度大幅提升)
  ·沪股通前三长鑫科技38.15(存储·-4.74%·北向+主力双第1大成交净流入23.31亿悖论=大资金剧烈换手)/屹唐股份26.88/贵州茅台26.38(+1.08%·收复1542)
  ·深股通前三中际旭创27.40(+0.77%光模块逆势)/北方华创24.41(-5.69%设备)/宁德时代23.45(+2.09%固态电池国标);
⑧事件: 大消费主线确认(西安饮食8天6板5连板总龙头·一鸣食品4天3板·曲江文旅/桂林旅游/峨眉山A涨停)
  ·电力涨停潮(华电辽能/大连热电/杭州热电/廊坊发展涨停·三部门工业园区水污染整治+央地国企市值管理)
  ·DeepSeek概念(浙大网新2连板/杭钢股份/航锦科技/九安医疗涨停·新主线候选)
  ·华为算力全面退潮: 拓维信息+四川长虹双跌停(12-09预警→12-10华胜天成孤岛瓦解→今日双跌停三段完整撤退)
  ·贵金属重挫(招金黄金/兴业银锡·美联储加息+点阵图偏鹰压制)
  ·指数调样生效(沪深300等12-11收市后·调入信息技术11只);
⑨风格: 大盘价值相对抗跌——沪深300-0.68%最强vs中证500-1.14%最弱宽基·上证50-0.83%
  ·红利60日超额10.69%(9.9→10.69回升·保险主导强化连续)·US10Y 4.93%(20日-22bp外资承压解除)·汇率6.7088平稳
  ·防御内部轮动: 食品饮料资金3日连正后转负(-6.12)→公用事业+14.76接力;
⑩四条件: 2/4→2/4(跌停✓6只连续第4日+两融✓+87.2连续第3日·量能✗19.7%差0.3pct·电子✗-40.07中断)
  ——量能连续2日回升(3.7→16.4→19.7%)但差0.3pct未达·主力转负+两融连正=「主力撤+杠杆接」背离结构·汪汪队大跌日强托底对冲。
"""
import json, csv, re
import pandas as pd

OUT = 'data/daily/20261211'
TODAY = '2026-12-11'
REF = json.load(open('data/daily/20261210/dashboard_data.json'))

# ---------- 1. 指数 ----------
isi = pd.read_csv(f'{OUT}/index_spot_sina.csv').set_index('代码')
CODE_MAP = {"sh000001": "上证指数", "sz399001": "深证成指", "sz399006": "创业板指", "sh000688": "科创50"}
def ipct(code):
    r = isi.loc[code]
    return round((float(r['最新价'])/float(r['昨收'])-1)*100, 2)
indices = []
for code, name in CODE_MAP.items():
    r = isi.loc[code]
    indices.append({"name": name, "close": round(float(r['最新价']), 2), "pct": ipct(code),
                    "high": round(float(r['最高']), 2), "low": round(float(r['最低']), 2)})
ext = {"上证50": ipct('sh000016'), "沪深300": ipct('sh000300'), "中证500": ipct('sh000905'),
       "中证1000": ipct('sh000852'), "国证成长": ipct('sz399370'), "国证价值": ipct('sz399371'),
       "北证50": -1.05}

# ---------- 2. 全A快照 ----------
a = pd.read_csv(f'{OUT}/a_spot_tx.csv')
total_amt = round(a['turnover'].sum()/1e4)
up, dn, flat = int((a['zdf'] > 0).sum()), int((a['zdf'] < 0).sum()), int((a['zdf'] == 0).sum())
sw_today = int(round(isi[isi.index.isin(['sh000001', 'sz399001'])]['成交额'].astype(float).sum()/1e8))
dt_names_all = a[a['zdf'] <= -9.9].sort_values('zdf')[['name', 'zdf']].values.tolist()
dt_count_machine = int((a['zdf'] <= -9.9).sum())
lu_machine = int(((a['zdf'] >= 9.9) & (a['stock_type'].isin(['GP-A', 'GP']))).sum()) + int((a['zdf'] >= 19.9).sum())
main_net_tx = round(pd.to_numeric(a['zljlr'], errors='coerce').sum()/1e4, 1)
main_in_tx = round(pd.to_numeric(a['zllr'], errors='coerce').sum()/1e4, 1)
main_out_tx = round(pd.to_numeric(a['zllc'], errors='coerce').sum()/1e4, 1)
yesterday_amt = REF['turnover_pct']['today']
def spot(nm):
    r = a[a['name'] == nm]
    if not len(r): return None
    return (round(float(r['zdf'].iloc[0]), 2), round(float(pd.to_numeric(r['zljlr'], errors='coerce').iloc[0])/1e4, 2))
sz_hq = None
cs_bm = spot('常山北明'); tw = spot('拓维信息'); hs_tech = spot('华胜天成')
dkwa = spot('电科网安'); nbhc = spot('北方华创'); sc_ch = spot('四川长虹')
xd_cy = spot('西安饮食'); cxkj = spot('长鑫科技')

# ---------- 3. 申万31行业 (数据宝31行业表·13流入/18流出) ----------
swi = pd.read_csv(f'{OUT}/sw_industry.csv')
swi['pct'] = ((pd.to_numeric(swi['最新价'], errors='coerce')/pd.to_numeric(swi['昨收盘'], errors='coerce'))-1)*100
ind_pct = dict(zip(swi['指数名称'], swi['pct'].round(2)))
up_ind_cnt = int((swi['pct'] > 0).sum())
STCN_FLOW = {"公用事业": 14.76, "电力设备": 10.03, "基础化工": 8.62,
             "纺织服饰": 7.10, "建筑材料": 4.78, "商贸零售": 3.97,
             "轻工制造": 2.43, "煤炭": 2.27, "美容护理": 1.92,
             "汽车": 1.84, "社会服务": 1.24, "钢铁": 0.96, "综合": 0.41,
             "农林牧渔": -0.56, "建筑装饰": -1.29, "环保": -1.62,
             "传媒": -2.54, "交通运输": -3.27, "医药生物": -5.94,
             "房地产": -6.03, "食品饮料": -6.12, "非银金融": -6.96,
             "通信": -10.10, "石油石化": -10.86, "国防军工": -13.13,
             "机械设备": -13.73, "有色金属": -21.12, "家用电器": -21.49,
             "银行": -25.45, "电子": -40.07, "计算机": -59.67}
assert len(STCN_FLOW) == 31, f"数据宝行业值应31个, 实际{len(STCN_FLOW)}"
_flow_sum = round(sum(STCN_FLOW.values()), 2)
assert abs(_flow_sum - (-189.65)) < 0.5, f"31行业加总{_flow_sum}≠-189.65"
REF_IND = {r['name']: r for r in REF['industries']}
industries = []
for _, r in swi.iterrows():
    name = r['指数名称']
    pct = round(r['pct'], 2)
    ri = REF_IND.get(name)
    def roll(old, pct=pct):
        if old is None: return None
        return round(((1+old/100)*(1+pct/100)-1)*100, 2)
    industries.append({"name": name, "pct": pct,
                       "r5": roll(ri.get('r5')) if ri else None, "r10": roll(ri.get('r10')) if ri else None,
                       "r20": roll(ri.get('r20')) if ri else None, "r60": roll(ri.get('r60')) if ri else None,
                       "r120": roll(ri.get('r120')) if ri else None, "r250": roll(ri.get('r250')) if ri else None,
                       "flow": STCN_FLOW.get(name)})
industries = sorted(industries, key=lambda x: -x['pct'])
heat_rows = {r['name']: r for r in REF['sw_heat_5d']['rows']}
sw_heat = []
for name in [r['name'] for r in REF['sw_heat_5d']['rows']]:
    hr = heat_rows[name]
    old_days = hr['days']
    today_pct = ind_pct.get(name)
    if today_pct is None or old_days is None:
        sw_heat.append({"name": name, "days": None, "sum5": None}); continue
    new_days = old_days[1:] + [today_pct]
    old_d5 = hr['d5']
    old_last = old_days[-1]
    new_d5 = round(((1+old_d5/100)/(1+old_last/100))*(1+today_pct/100)*100-100, 2)
    sw_heat.append({"name": name, "days": new_days, "sum5": new_d5})
sw_heat = sorted(sw_heat, key=lambda x: -(x['sum5'] if x['sum5'] is not None else -999))
heat_src = "sw_hist_31正常链(sw_hist_31.json六日序列+当日申万官网拼接)·行业flow=数据宝31行业表(13行业净流入/18净流出·公用事业+14.76亿居首·计算机-59.67亿流出居首)"

# ---------- 4. 风格: REF代理 + 申万风格指数今日(第24个代理点) ----------
kp_raw = open('data/kp_data.js', encoding='utf-8').read()
kp_last_date_m = re.search(r'"lastDate":\s*"([^"]+)"', kp_raw) or re.search(r'lastDate["\s:]+([\d-]+)', kp_raw)
kp_last_date = kp_last_date_m.group(1) if kp_last_date_m else '2026-11-09'
sst = pd.read_csv(f'{OUT}/sw_style.csv')
sst['pct'] = (pd.to_numeric(sst['最新价'], errors='coerce')/pd.to_numeric(sst['昨收盘'], errors='coerce')-1)*100
style_map = dict(zip(sst['指数名称'], sst['pct'].round(2)))
PROXY_TODAY = {"金融": ind_pct.get('银行'), "稳定": style_map.get('低市净率指数'),
               "消费": ind_pct.get('食品饮料'), "周期": ind_pct.get('石油石化'),
               "成长": style_map.get('高市盈率指数')}
REF_STYLE = {s['name']: s for s in REF.get('citics_styles', [])}
citics = []
for style_name in ["金融", "稳定", "消费", "周期", "成长"]:
    rs = REF_STYLE.get(style_name)
    hist = rs['hist'][:] if rs else []
    if PROXY_TODAY.get(style_name) is not None and hist:
        hist = hist + [[TODAY, round(hist[-1][1]*(1+PROXY_TODAY[style_name]/100), 4)]]
    closes = [v for _, v in hist]
    def ret(n, closes=closes):
        i = max(len(closes)-1-n, 0)
        return round((closes[-1]/closes[i]-1)*100, 2)
    citics.append({"name": style_name, "code": rs.get('code', '') if rs else '',
                   "r5": ret(5), "r30": ret(30), "r60": ret(60), "r250": ret(250),
                   "hist": hist[-250:], "pct": round((closes[-1]/closes[-2]-1)*100, 2),
                   "proxy": hist[-1][0] == TODAY})
n_proxy_pts = sum(1 for s in citics for d, _ in [s['hist'][-1]] if d > kp_last_date)

# ---------- 5. 宽基6指数 ----------
BROAD = [("sh000016", "上证50"), ("sh000300", "沪深300"), ("sh000905", "中证500"),
         ("sz399371", "国证价值"), ("sz399370", "国证成长"), ("sh000852", "中证1000")]
broad = []
for code, nm in BROAD:
    h = pd.read_csv(f'{OUT}/hist_{code}.csv')
    h['close'] = pd.to_numeric(h['close'], errors='coerce')
    h2 = h.dropna(subset=['close']).tail(251)
    hist = [[str(d)[:10], float(c)] for d, c in zip(h2['date'], h2['close'])]
    closes = h2['close'].tolist()
    def ret(n, closes=closes):
        i = max(len(closes)-1-n, 0)
        return round((closes[-1]/closes[i]-1)*100, 2)
    broad.append({"name": nm, "pct": round((closes[-1]/closes[-2]-1)*100, 2),
                  "r5": ret(5), "r20": ret(20), "r60": ret(60), "r250": ret(250), "hist": hist[-250:]})

# ---------- 6. 涨跌停池 ----------
zt = pd.read_csv(f'{OUT}/zt_pool.csv')
zt['lb'] = pd.to_numeric(zt['连板数'], errors='coerce')
lb_max = int(zt['lb'].max())
lb_stocks = zt[zt['lb'] == lb_max]['名称'].tolist()
lb_dist = {str(lv): int((zt['lb'] == lv).sum()) for lv in [2, 3, 4, 5, 6, 7, 8] if int((zt['lb'] == lv).sum()) > 0}
ind_top = zt['所属行业'].value_counts().head(8).to_dict()
zhaban_touched = int((pd.to_numeric(zt['炸板次数'], errors='coerce') > 0).sum())
zhaban_total = int(pd.to_numeric(zt['炸板次数'], errors='coerce').fillna(0).sum())
seal_early = int(pd.to_numeric(zt['首次封板时间'], errors='coerce').apply(lambda t: pd.notna(t) and t < 100000).sum())
seal_afternoon = int(pd.to_numeric(zt['首次封板时间'], errors='coerce').apply(lambda t: pd.notna(t) and t >= 130000).sum())
seal_rate = round(len(zt)/(len(zt)+zhaban_touched)*100)

# ---------- 7. margin (T+1 最新12-10·净额+87.2连续第3日转正) ----------
me = json.load(open(f'{OUT}/margin_em.json'))
me_sorted = sorted(me, key=lambda r: r['date'])
me_map = {m['date']: m for m in me_sorted}
sse_rows = list(csv.reader(open(f'{OUT}/margin_sse.csv')))[1:]
sse_map = {r[0][:4]+'-'+r[0][4:6]+'-'+r[0][6:]: round(int(r[1])/1e8, 1) for r in sse_rows if len(r) > 1}
margin_series = []
margin_dates = [d for d in ['2026-12-04', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10'] if d in me_map]
for dd in margin_dates:
    tot = me_map[dd]['rzye']
    sse_v = sse_map.get(dd)
    if sse_v:
        margin_series.append({"date": dd[5:].replace('-', '/'), "sse": sse_v, "szse": round(tot-sse_v, 1), "total": round(tot, 1)})
    else:
        margin_series.append({"date": dd[5:].replace('-', '/'), "sse": None, "szse": None, "total": round(tot, 1)})
margin_delta = round(me_map['2026-12-10']['rzjme'], 1)
v0, v20 = me_sorted[-1]['rzye'], me_sorted[-21]['rzye']
margin_d20 = round((v0/v20-1)*100, 2)
margin_streak = []
for r in me_sorted:
    if r['date'] >= '2026-11-28':
        margin_streak.append((r['date'][5:], r['rzjme']))
rzrq_total = me_map['2026-12-10']['rzrqye']

# ---------- 8. ETF ----------
etf = pd.read_csv(f'{OUT}/etf_sina.csv')
etf['amt_yi'] = pd.to_numeric(etf['成交额'], errors='coerce')/1e8
etf = etf.dropna(subset=['amt_yi'])
def is_broad(n):
    return any(k in str(n) for k in ['沪深300', '中证500', '中证1000', '中证2000', '中证A500', '上证50', '科创板', '创业板', '科创50', '中证100'])
wide = etf[etf['名称'].apply(is_broad)]
wide_amt = round(wide['amt_yi'].sum(), 0)
wide_pct = round(wide_amt/total_amt*100, 2)
etf_sorted = etf.sort_values('amt_yi', ascending=False)
etf_top = [{"name": r['名称'], "amt": round(r['amt_yi'], 1), "pct": round(float(r['涨跌幅']), 2)} for _, r in etf_sorted.head(14).iterrows()]

# ---------- 9. 汪汪队 (自建第23日·12-10官方重构+73.3亿大跌日强托底) ----------
ww = json.load(open(f'{OUT}/etf_wangwang.json'))
wwt = ww['today']
wws = json.load(open(f'{OUT}/wangwang_split.json'))
etf_tracker = {"core_net": wwt['net_subscription_core_yi'], "all_net": wwt['net_subscription_all_yi'],
               "amt": wwt['turnover_yi'],
               "top": [[e['name'], e['net']] for e in wwt['top_subscription'][:5]],
               "sh_1210_rebuild": wws['core_sh_1210'], "rebuild_1210_core": wws['official_1210_core'],
               "sz_today": wws['core_sz_1211'],
               "sz_detail": [["中证500嘉实", 4.11], ["中证1000富国", 1.29], ["沪深300嘉实", 0.80], ["创业板易方达", -6.01], ["中证1000华夏", -1.77], ["创业板广发", -2.34]],
               "sh_detail_1210": [["科创50华夏", 14.4], ["中证500南方", 6.6], ["上证50华夏", 5.7], ["沪深300华泰柏瑞", 4.1], ["中证1000广发", 2.2], ["中证1000南方", 1.1]],
               "note": f"自建汪汪队第23日(24只·腾讯份额差分·基准20261210·跨1个交易日)·【12-10官方重构core=+73.3亿大跌日强托底(沪市+21.5今日腾讯揭晓+深市+51.7昨日快照·站方互证9/9第9次完全一致)——序列: 12-04+205.2→12-07+88.5→12-08+124.3→12-09-9.8观望→12-10+73.3承接恢复】·结构: 科创50华夏+14.4/中证500南方+6.6/上证50华夏+5.7——「中小盘+科创」主导(vs 12-04大跌日沪深300双子星+156亿的大盘蓝筹模式·托底重心转向科创与中小盘=对冲科技硬件暴跌的结构性操作)·12-10放量下跌日(2.04万亿)沪市端申购集中于科创50=「国家队逆势接科技筹码」首次清晰信号·今日12-11: 腾讯混合值core{wwt['net_subscription_core_yi']:+.1f}亿=深市部分-3.8[当日温和净赎回·中证500嘉实+4.1/创业板易方达-6.0对冲]+沪市部分+21.4(12-10官方已重构)·汪汪队成交{wwt['turnover_yi']:.1f}亿·沪市12-11官方值明日(12-12)揭晓"}

# ---------- 10. 北向 (巨灵口径) ----------
northbound = {
    "amt": 2918.60, "today_amount": 2918.60, "today_ratio": 17.03,
    "top_sh": [["长鑫科技", 38.15], ["屹唐股份", 26.88], ["贵州茅台", 26.38]],
    "top_sz": [["中际旭创", 27.40], ["北方华创", 24.41], ["宁德时代", 23.45]],
    "as_of": TODAY,
    "note": "巨灵口径: 北向资金当日共成交2918.60亿元·占两市总成交额17.03%(较12-10的2126.74亿/12.76%大幅放量791.9亿+37%·占比提升4.27pct——A股总成交17142亿放量8.2%·北向放量37%=下跌日外资参与度大幅提升·方向不明但成交活跃)·沪股通成交前三长鑫科技38.15亿(存储·-4.74%·北向第1大成交+主力净流入23.31亿第1=大资金剧烈换手悖论·存储国产化主线筹码交换)/屹唐股份26.88亿(+1.94%·半导体设备·主力+19.23亿第2)/贵州茅台26.38亿(+1.08%·收复1542元·大消费主线)·深股通前三中际旭创27.40亿(+0.77%·光模块逆势红)/北方华创24.41亿(-5.69%·半导体设备重挫)/宁德时代23.45亿(+2.09%·固态电池国标催化)——北向成交「存储+设备+光模块」硬科技主导(与内资电子-40.07亿流出背离=外资承接内资兑现?)·净买额2024-08后官方停披露",
}

# ---------- 11. 个股主力 (数据宝·主力净额榜) ----------
stock_flow = {"in": [["长鑫科技", "+23.31"], ["屹唐股份", "+19.23"], ["中际旭创", "+10.80"]],
              "out": [["四川长虹", "-17.62"], ["拓维信息", "-9.94"], ["中芯国际", "-9.44"]],
              "in_count": 74, "out_count": 134,
              "note": "数据宝: 净流入资金超亿元74只(较12-10的109只收缩-35·科技兑现日承接面收缩)·长鑫科技+23.31亿居首(-4.74%·存储·北向38.15亿第1大成交——「价跌量增资金进」大资金剧烈换手·存储国产化主线筹码交换)/屹唐股份+19.23亿(+1.94%·半导体设备)/中际旭创+10.80亿(+0.77%·光模块逆势)·净流出超亿134只(较12-10的34只大幅扩容+100·兑现日集中): 四川长虹-17.62亿居两市首(跌停·华为算力链三段撤退完整兑现[12-09预警→12-10孤岛瓦解→今日跌停])/拓维信息-9.94亿(跌停·同链双跌停)/中芯国际-9.44亿(-6.03%·晶圆代工)——「科技硬件全面兑现+存储设备逆势承接」的冰火结构"}

# ---------- 12. THS行业口径 ----------
t1 = pd.read_csv(f'{OUT}/ths_flow_d1.csv'); t3 = pd.read_csv(f'{OUT}/ths_flow_d3.csv'); t5 = pd.read_csv(f'{OUT}/ths_flow_d5.csv')
t1['n1'] = pd.to_numeric(t1['净额'], errors='coerce')
ELE = ['半导体', '元件', '消费电子', '光学光电子', '电子化学品', '其他电子']
ele_today = round(t1[t1['行业'].isin(ELE)]['n1'].sum(), 2)
ths_top = t1.sort_values('n1', ascending=False)[['行业', 'n1']].head(8).values.tolist()
ths_bot = t1.sort_values('n1')[['行业', 'n1']].head(6).values.tolist()
ths_cont = []
for _, r in t1.sort_values('n1', ascending=False).head(24).iterrows():
    nm = r['行业']
    r3 = t3[t3['行业'] == nm]
    r5 = t5[t5['行业'] == nm]
    if len(r3) and len(r5):
        d1v, d3v, d5v = round(r['n1'], 2), float(pd.to_numeric(r3['净额'], errors='coerce').iloc[0]), float(pd.to_numeric(r5['净额'], errors='coerce').iloc[0])
        ths_cont.append({"name": nm, "d0": d1v, "d1": round(d3v/3, 2), "streak": round(d5v/3, 2)})

# ---------- 13. 概念(不渲染·deep_keys保留) ----------
tc = pd.read_csv(f'{OUT}/ths_concept_flow.csv')
tc['n1'] = pd.to_numeric(tc['净额'], errors='coerce')
hot_concepts = [{"name": r['行业'], "value": round(r['n1'], 2)} for _, r in tc.sort_values('n1', ascending=False).head(10).iterrows()]
cold_concepts = [{"name": r['行业'], "value": round(r['n1'], 2)} for _, r in tc.sort_values('n1').head(3).iterrows()]
concept_matrix = [{"name": r['行业'], "value": round(r['n1'], 2)} for _, r in tc.sort_values('n1', ascending=False).head(10).iterrows()]

# ---------- 14. 量能分位 ----------
hist = REF.get('turnover_pct', {}).get('hist', [])
hist_val = [v for _, v in hist if v]
allv = hist_val + [total_amt]
n = len(allv)
percentile = round(sum(1 for v in allv if v <= total_amt)/n*100, 1)
ma20 = round(sum(allv[-20:])/min(20, len(allv)))
p90 = sorted(allv)[int(n*0.9)]; p10 = sorted(allv)[int(n*0.1)]; med = sorted(allv)[n//2]
turnover_note = f"全A成交{total_amt}亿·{n-1}日分位{percentile}%——昨日{yesterday_amt}亿→今日{total_amt}亿放量{total_amt-yesterday_amt}亿(16.4%→19.7%分位连续2日回升·<b>差0.3pct未达20%总仓线</b>)<b>隔夜美股暴跌(道指-3.13%/费半-4.69%·美联储加息25bp+点阵图偏鹰2027还要加2-3次)冲击科技硬件·内部中央经济工作会议「完善资本市场稳市机制」托底——低开探底3604获承接修复(半截深V·创业板尾盘一度翻红)</b>·MA20 {ma20}亿(已站上)·样本中位数{med}亿——量能分位3.7→16.4→19.7%(连续2日修复·但差0.3pct)=「接近未达」·样本含2025-11牛市天量期[中位2.2万亿]·沪深两市17142亿(新华财经口径·放量469亿)"

def _pool_len(fp):
    try:
        return int(len(pd.read_csv(fp)))
    except Exception:
        return 0

CALC = {"indices": indices, "ext": ext, "amt_yi": total_amt, "up": up, "dn": dn, "flat": flat,
        "sw_today": sw_today,
        "market": {"turnover_total": round(total_amt/10000, 2), "turnover_delta": total_amt-yesterday_amt,
                   "up": up, "down": dn, "flat": flat, "up_count_stcn": 2923, "down_count_stcn": 2479,
                   "up_ratio": round(up/(up+dn+flat)*100, 2),
                   "limit_up": int(len(zt)), "limit_down": 6,
                   "limit_down_pool_em": _pool_len(f'{OUT}/dt_pool.csv'),
                   "limit_down_names": [n for n, _ in dt_names_all],
                   "limit_up_machine": lu_machine,
                   "up_ind_cnt": up_ind_cnt,
                   "note": f"涨跌家数=腾讯全A快照({up}涨/{dn}跌/{flat}平·红盘率{round(up/(up+dn+flat)*100,2)}%)与数据宝「上涨2923只占比52.40%/下跌2479只」口径一致; 涨停东财池{len(zt)}(机器全口径{lu_machine}·媒体61[东财复盘]含北交所/20cm口径)·跌停东财池{_pool_len(f'{OUT}/dt_pool.csv')}(机器全口径{dt_count_machine}含20cm/未封死/ST·媒体10-12[东财复盘])——<b>涨停57较12-10的59基本持平+跌停6只(东财池[东方海洋/捷荣技术/川润股份/博菲电气/拓维信息/四川长虹]·机器14)——华为算力链双跌停(拓维+长虹)+ST/退市风险股为主=「科技兑现+个股利空」混合结构(vs 12-10跌停1只冰点→今日6只回升但连续第4日<10家)</b>·全A成交{total_amt}亿·较昨{yesterday_amt}放量{total_amt-yesterday_amt}亿(新华财经「沪深两市17142亿放量469亿」口径一致)·盘面: <b>高低切换日(指数跌个股涨·涨多跌少2924/2479): 外部利空[隔夜美股暴跌道指-3.13%/标普-2.91%/纳指-3.03%/费半-4.69%+美联储12月加息25bp至4.00-4.25%点阵图偏鹰2027还要加2-3次+美涉华芯片法案纳入国防授权法案]冲击科技硬件与贵金属vs内部政策[中央经济工作会议12-9~10定调「完善资本市场稳市机制」+适度宽松货币政策]托底下限</b>·盘面: 大消费主线确认(西安饮食8天6板[5连板·机器口径]总龙头/一鸣食品4天3板/曲江文旅/桂林旅游/峨眉山A/西安饮食涨停·旅游酒店全天强势)·电力涨停潮(华电辽能/大连热电/杭州热电/廊坊发展涨停·公用事业+14.76亿资金居首)·DeepSeek概念(浙大网新2连板/杭钢股份/航锦科技/九安医疗涨停·新主线候选)·存储国产化逆势(长鑫科技北向38.15亿第1大成交+主力+23.31亿居首[价跌量增资金进·-4.74%]/屹唐股份+19.23亿)·<b>领跌/退潮: 电子-2.64%跌幅榜第1(主力-40.07亿)/计算机-2.30%(-59.67亿流出居首)/贵金属重挫(招金黄金/兴业银锡·美联储加息+点阵图偏鹰压制)/华为算力全面退潮(拓维信息+四川长虹双跌停[三段撤退完整: 12-09预警→12-10孤岛瓦解→今日双跌停])·科创50-2.82%领跌宽基</b>·指数调样生效(沪深300等12-11收市后·调入信息技术11只)"},
        "industries": industries, "sw_heat": sw_heat, "sw_heat_dates": REF['sw_heat_5d']['dates'][1:] + ['12/11'], "heat_src": heat_src,
        "citics_styles": citics, "proxy_today": PROXY_TODAY, "kp_last_date": kp_last_date, "n_proxy_pts": n_proxy_pts,
        "broad_styles": broad, "main_net_tx": main_net_tx, "main_in_tx": main_in_tx, "main_out_tx": main_out_tx,
        "zt": {"count": int(len(zt)), "count_stcn": None, "max_lb": lb_max, "max_lb_stock": '、'.join(lb_stocks),
               "lb_dist": lb_dist, "industry_top": ind_top, "zhaban_touched": zhaban_touched,
               "zhaban_total": zhaban_total,
               "seal_early": seal_early, "seal_afternoon": seal_afternoon, "seal_rate": seal_rate,
               "lb4": zt[zt['lb'] == 4]['名称'].tolist(), "lb3": zt[zt['lb'] == 3]['名称'].tolist()},
        "dt": {"count": dt_count_machine, "count_stcn": None, "pool_em": _pool_len(f'{OUT}/dt_pool.csv'),
               "names": [f"{n}({p}%)" for n, p in dt_names_all][:25]},
        "fund_flow_today": {"main": -189.65, "main_pct": round(-189.65/total_amt*100, 2), "main_stcn": -189.65, "main_stcn_pct": round(-189.65/total_amt*100, 2),
                            "main_em": -229.19, "main_em_pct": round(-229.19/total_amt*100, 2),
                            "super": -138.18, "big": -91.01, "mid": -69.55, "small": 298.74,
                            "main_in": round(main_in_tx, 1), "main_out": round(-main_out_tx, 1),
                            "super_in": None, "super_out": None, "big_in": None, "big_out": None,
                            "mid_in": None, "mid_out": None, "small_in": None, "small_out": None,
                            "super_stcn": None,
                            "note": "数据宝口径主力净流出189.65亿(31行业表加总精确闭合·13行业净流入/18净流出·昨日+247.33后转负)·特大单-138.18亿·大单-91.01亿·中单-69.55亿·小单+298.74亿——<b>东财网页版-229.19亿(push2delay降级网页口径·连续第8日降级链)·腾讯个股口径-232.0亿三口径同向转负(量级-190~-232亿)</b>·<b>中单负小单大正=「主力撤+散户接」回归(vs 12-10中单小单双负=筹码集中的完全镜像·与12-09同构)——主力摆动期第4现(+372→-220→+247→-190·单日大幅反向摆动·11-30/12-02/12-08/12-10模式延续)</b>"},
        "fund_flow_splits": {"创业板": -35.71, "科创板": -0.45, "沪深300成份": -122.75,
                            "note": "数据宝口径: 创业板-35.71亿/科创板-0.45亿(-4473.66万)/沪深300成份-122.75亿——三板块全线转负(vs 12-10的+69.10/+64.18/+71.27全线转正)·沪深300权重股为兑现重灾区·科创板相对抗跌(-0.45亿·存储国产化逆势承接对冲)"},
        "fund_flow_seq": "11-30/+481.59→12-01/-485.13→12-02/+160.89→12-03/-205.32→12-04/-646.49→12-07/-321.33→12-08/+372.22→12-09/-220.23→12-10/+247.33(数据宝·东财网页+230.43·腾讯+227.4三口径互证·转正)→12-11/-189.65(数据宝·东财网页-229.19·腾讯-232.0三口径同向转负——「主力摆动期」单日大幅反向摆动第4现[+372→-220→+247→-190·11-30/12-02/12-08/12-10模式延续·主力高抛低吸特征明显])",
        "ele_ths": ele_today,
        "margin": {"latest_date": "2026-12-10", "rzye": me_map['2026-12-10']['rzye'], "rzrq_total": rzrq_total,
                   "delta": margin_delta, "d20": margin_d20, "streak": margin_streak},
        "margin_series": margin_series,
        "etf_top": etf_top, "etf_wide": {"amt": wide_amt, "pct": wide_pct},
        "etf_tracker": etf_tracker, "northbound": northbound,
        "stock_flow": stock_flow,
        "hot_concepts": hot_concepts, "cold_concepts": cold_concepts, "concept_matrix": concept_matrix,
        "ths_cont": ths_cont, "ths_top": ths_top, "ths_bot": ths_bot,
        "sz_hq": None,
        "cs_bm": {"pct": cs_bm[0], "jlr": cs_bm[1]} if cs_bm else None,
        "tw": {"pct": tw[0], "jlr": tw[1]} if tw else None,
        "hs_tech": {"pct": hs_tech[0], "jlr": hs_tech[1]} if hs_tech else None,
        "dkwa": {"pct": dkwa[0], "jlr": dkwa[1]} if dkwa else None,
        "nbhc": {"pct": nbhc[0], "jlr": nbhc[1]} if nbhc else None,
        "sc_ch": {"pct": sc_ch[0], "jlr": sc_ch[1]} if sc_ch else None,
        "xd_cy": {"pct": xd_cy[0], "jlr": xd_cy[1]} if xd_cy else None,
        "cxkj": {"pct": cxkj[0], "jlr": cxkj[1]} if cxkj else None,
        "turnover_pct": {"today": total_amt, "today_sw": sw_today, "percentile": percentile,
                         "median": med, "p90": p90, "p10": p10, "ma20": ma20, "n": n,
                         "caliber": "全A(含北交所), 样本与页面hist序列同源(REF拼接+今日)",
                         "hist": hist[-242:] + [["12/11", total_amt]]},
        "turnover_note": turnover_note}

json.dump(CALC, open(f'{OUT}/_calc.json', 'w'), ensure_ascii=False, default=str)
print("OK _calc.json saved")
print("indices:", [(i['name'], i['pct']) for i in indices], "ext:", ext)
print("market:", up, "/", dn, "红盘率", CALC['market']['up_ratio'], "成交", total_amt, "delta", CALC['market']['turnover_delta'])
print("行业上涨机器数:", up_ind_cnt, "31行业flow加总:", _flow_sum)
print("涨停", len(zt), "max连板", lb_max, lb_stocks, "dist", lb_dist, "炸板触及", zhaban_touched, "封板率", seal_rate)
print("涨停行业top:", ind_top)
print("跌停机器:", dt_count_machine, "东财池:", CALC['dt']['pool_em'], "names:", CALC['dt']['names'][:6])
print("量能分位:", percentile, "% MA20", ma20, "中位", med)
print("margin 12-10:", margin_delta, "d20:", margin_d20)
print("西安饮食:", xd_cy, "长鑫科技:", cxkj)
print("常山北明:", cs_bm, "拓维:", tw, "华胜天成:", hs_tech, "电科网安:", dkwa)
print("北方华创:", nbhc, "四川长虹:", sc_ch, "电子THS:", ele_today)
print("汪汪队: 12-10重构", wws['official_1210_core'], "今日混合core", wwt['net_subscription_core_yi'], "深市今日", wws['core_sz_1211'])
print("THS top:", ths_top[:5], "bot:", ths_bot[:3])
