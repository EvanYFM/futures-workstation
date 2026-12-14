#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日参与者序列更新: 采集+回算 → data/participants/participant_series.json + 当日摘要(stdout JSON)
用法: /usr/bin/python3 collect_participants.py [YYYYMMDD]  (缺省=今天)
输出摘要给agent写cards/attribution; 个别源失败不中断, 标注null
"""
import sys, json, warnings
warnings.filterwarnings('ignore')
import pandas as pd
import akshare as ak

DATE = sys.argv[1] if len(sys.argv) > 1 else pd.Timestamp.now().strftime('%Y%m%d')
D = f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}"
BASE = '/home/z/my-project/reports/data/participants'
START = (pd.Timestamp(D) - pd.Timedelta(days=400)).strftime('%Y%m%d')

def std_date(s):
    s = str(s).replace('/', '-')
    if len(s) == 8 and s.isdigit(): s = s[:4] + '-' + s[4:6] + '-' + s[6:]
    return s

series = {}
def save(name, df):
    df = df.copy(); df['date'] = df['date'].astype(str).map(std_date)
    df = df.sort_values('date').drop_duplicates('date').reset_index(drop=True)
    df.to_csv(f'{BASE}/{name}.csv', index=False)
    series[name] = df.set_index('date').iloc[:, 0]

def tryrun(name, fn, colpat):
    try:
        df = fn()
        cc = [c for c in df.columns if colpat in str(c)][0]
        df = df.rename(columns={df.columns[0]: 'date', cc: 'v'})[['date', 'v']]
        save(name, df)
        return True
    except Exception as e:
        print(f'WARN {name}: {str(e)[:60]}', file=sys.stderr)
        return False

ok = {}
ok['dividend'] = tryrun('dividend',
    lambda: ak.stock_zh_index_hist_csindex(symbol="000922", start_date=START, end_date=DATE), '收盘')
ok['csi2000'] = tryrun('csi2000',
    lambda: ak.stock_zh_index_hist_csindex(symbol="932000", start_date=START, end_date=DATE), '收盘')

# ---- 当日价fallback(2026-10-13修复): csindex官网当日数据17点常未更新 ----
# 腾讯行情收盘后即有当日值; 用昨收×(1+当日涨跌幅)延续官方序列
import requests as _rq
def _tx_append(name, tx_code):
    """若series缺当日D, 用腾讯行情涨跌幅补点(保持与官方序列同基准)"""
    try:
        s = pd.read_csv(f'{BASE}/{name}.csv')
        if D in set(s['date'].astype(str)): return False
        r = _rq.get(f"https://qt.gtimg.cn/q={tx_code}", timeout=15); r.encoding = 'gbk'
        p = r.text.strip().split('~')
        px, pct = float(p[3]), float(p[32])   # p[3]=最新价 p[32]=涨跌幅%
        prev = float(s['v'].iloc[-1])
        if abs(prev/px - 1) > 0.02:  # 昨收对不上(腾讯昨收≠官方昨收)则放弃
            return False
        s.loc[len(s)] = [D, round(prev * (1 + pct/100), 4)]
        s.to_csv(f'{BASE}/{name}.csv', index=False)
        return True
    except Exception as e:
        print(f'WARN _tx_append({name}): {str(e)[:60]}', file=sys.stderr)
        return False

_fb = _tx_append('dividend', 'sh000922')
if _fb:
    print(f'NOTE: dividend当日值由腾讯行情fallback补齐', file=sys.stderr)
    series['dividend'] = pd.read_csv(f'{BASE}/dividend.csv').set_index('date').iloc[:, 0]

def _em_append():
    """csi2000当日值fallback: 东财push2delay(secid=2.932000, 腾讯无此指数)"""
    try:
        s = pd.read_csv(f'{BASE}/csi2000.csv')
        if D in set(s['date'].astype(str)): return False
        r = _rq.get("https://push2delay.eastmoney.com/api/qt/stock/get",
            params={"secid": "2.932000", "fields": "f43,f60,f170"},
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"}, timeout=15)
        d = r.json().get('data') or {}
        if not d or not d.get('f43'): return False
        prev_em, pct = float(d['f60'])/100, float(d['f170'])/100  # f43/f60为×100价, f170为×100涨跌幅
        prev_off = float(s['v'].iloc[-1])
        if abs(prev_off/prev_em - 1) > 0.02: return False  # 昨收对不上则放弃
        s.loc[len(s)] = [D, round(prev_off * (1 + pct/100), 4)]
        s.to_csv(f'{BASE}/csi2000.csv', index=False)
        return True
    except Exception as e:
        print(f'WARN _em_append: {str(e)[:60]}', file=sys.stderr)
        return False

def _gz2000_append():
    """csi2000第二fallback(2026-11-06新增): push2delay被tarpit时用国证2000(sz399303)腾讯行情代理涨跌幅
    依据RUNBOOK 2026-10-14验证: 国证2000与中证2000当日涨幅一致(与中证2000ETF 563300亦一致)"""
    try:
        s = pd.read_csv(f'{BASE}/csi2000.csv')
        if D in set(s['date'].astype(str)): return False
        r = _rq.get("https://qt.gtimg.cn/q=sz399303", timeout=15); r.encoding = 'gbk'
        p = r.text.strip().split('~')
        pct = float(p[32])  # 涨跌幅%
        if abs(pct) > 11: return False  # 异常值防护
        prev = float(s['v'].iloc[-1])
        s.loc[len(s)] = [D, round(prev * (1 + pct/100), 4)]
        s.to_csv(f'{BASE}/csi2000.csv', index=False)
        print(f'NOTE: csi2000当日值由国证2000(sz399303)腾讯代理补齐 pct={pct}%', file=sys.stderr)
        return True
    except Exception as e:
        print(f'WARN _gz2000_append: {str(e)[:60]}', file=sys.stderr)
        return False

if _em_append() or _gz2000_append():
    series['csi2000'] = pd.read_csv(f'{BASE}/csi2000.csv').set_index('date').iloc[:, 0]

ok['us10y'] = tryrun('us10y',
    lambda: ak.bond_zh_us_rate(start_date=START), '美国国债收益率10年')
ok['usdcny'] = tryrun('usdcny',
    lambda: ak.currency_boc_sina(symbol="美元", start_date=START, end_date=DATE), '中行折算价')
ok['sse_margin'] = tryrun('sse_margin',
    lambda: ak.stock_margin_sse(start_date=START, end_date=DATE), '融资余额')
if series.get('usdcny') is not None:
    series['usdcny'] = series['usdcny'] / 100
if series.get('sse_margin') is not None:
    series['sse_margin'] = series['sse_margin'] / 1e8

# 沪深300归一(新浪日线)
try:
    hs = ak.stock_zh_index_daily(symbol="sh000300")[['date', 'close']].copy()
    hs['date'] = hs['date'].astype(str).map(std_date)
    hs = hs[hs['date'] >= (pd.Timestamp(D) - pd.Timedelta(days=400)).strftime('%Y-%m-%d')]
    base_v = hs[hs['date'] <= D]['close'].iloc[-min(243, len(hs[hs['date'] <= D]))]
    hs['norm'] = hs['close'] / base_v * 100
    save('hs300', hs[['date', 'norm']])
    ok['hs300'] = True
except Exception as e:
    print('WARN hs300:', str(e)[:60], file=sys.stderr); ok['hs300'] = False

# 合并对齐
idx = series['hs300'].index if 'hs300' in series else series['dividend'].index
M = pd.DataFrame(index=idx)
for k in ['hs300', 'dividend', 'csi2000', 'us10y', 'usdcny', 'sse_margin']:
    if k in series: M[k] = series[k].reindex(idx)

def safe(name, fn):
    try: return fn()
    except Exception: return None

div_ratio = M['dividend'] / M['hs300']
sm_ratio = M['csi2000'] / M['hs300']
out = {
 'dates': list(M.index),
 'market': [None if pd.isna(v) else round(v, 2) for v in M['hs300']],
 'div_excess': [None if pd.isna(v) else round(v, 2) for v in (div_ratio.pct_change(20) * 100)],
 'small_excess': [None if pd.isna(v) else round(v, 2) for v in (sm_ratio.pct_change(20) * 100)],
 'margin_chg': [None if pd.isna(v) else round(v, 2) for v in (M['sse_margin'].pct_change(20) * 100)],
 'us10y_level': [None if pd.isna(v) else round(v, 2) for v in M['us10y']],
 'usdcny_chg': [None if pd.isna(v) else round(v, 2) for v in (M['usdcny'].pct_change(20) * 100)],
}
json.dump(out, open(f'{BASE}/participant_series.json', 'w'), ensure_ascii=False)

# 当日摘要(agent写卡用)
last = M.dropna(how='all').index[-1]
summary = {
 'as_of': last,
 'div_excess_20d': safe('d20', lambda: round((div_ratio.loc[last] / div_ratio.iloc[-21] - 1) * 100, 2)),
 'div_excess_60d': safe('d60', lambda: round((div_ratio.loc[last] / div_ratio.iloc[-61] - 1) * 100, 2)),
 'small_excess_20d': safe('s20', lambda: round((sm_ratio.loc[last] / sm_ratio.iloc[-21] - 1) * 100, 2)),
 'small_excess_60d': safe('s60', lambda: round((sm_ratio.loc[last] / sm_ratio.iloc[-61] - 1) * 100, 2)),
 'us10y': safe('u', lambda: round(M['us10y'].ffill().loc[last], 2)),
 'us10y_d20bp': safe('ud', lambda: round((M['us10y'].ffill().loc[last] - M['us10y'].ffill().iloc[-21]) * 100, 0)),
 'usdcny': safe('c', lambda: round(M['usdcny'].ffill().loc[last], 4)),
 'usdcny_d20pct': safe('cd', lambda: round((M['usdcny'].ffill().loc[last] / M['usdcny'].ffill().iloc[-21] - 1) * 100, 2)),
 'margin_yi': safe('m', lambda: round(M['sse_margin'].ffill().loc[last], 0)),  # 2026-10-30修复: T+1时ffill取最近值
 'margin_d20pct': safe('md', lambda: round((M['sse_margin'].ffill().loc[last] / M['sse_margin'].ffill().iloc[-21] - 1) * 100, 2)),
 'margin_year_max': safe('mm', lambda: round(M['sse_margin'].max(), 0)),
 'sources_ok': ok,
 'series_days': len(out['dates']),
}
print(json.dumps(summary, ensure_ascii=False))
