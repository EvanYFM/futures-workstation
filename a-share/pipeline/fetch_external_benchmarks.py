#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集外部基准数据源（TA提供的第三方数据站·2026-11-21接入评估）
站1 ashare-market: 涨跌家数+涨跌停 5年序列（1212日）+ 融资余额 5年序列（1211日·与东财margin_em逐日同源验证一致）
站2 index-futures-basis: IH/IF/IC/IM 主力合约贴水全历史（年化贴水率%·正=贴水）
站3 etf-turnover: 24只汇金名单ETF 官方披露口径净申购+汇金基准持仓huijin_yi+尾盘占比tail_ratio+放量倍数ratio
输出: data/daily/<date>/external_benchmarks.json（对照校验+分位计算数据源）
用法: /usr/bin/python3 fetch_external_benchmarks.py <YYYYMMDD>
口径警示: 站3净申购=官方披露份额差分（滞后1-2日·标注"估值"）·与自建汪汪队（腾讯份额实时差分）存在时点错位
"""
import json, ssl, sys, urllib.request

DATE = sys.argv[1] if len(sys.argv) > 1 else '20261120'
OUT = f'data/daily/{DATE}'
BASE = 'https://110.42.251.235'
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

def fetch(path, timeout=30):
    req = urllib.request.Request(BASE + path, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return json.loads(r.read())

result = {"fetched_at": None, "sources": {}}

# ---- 站1: breadth + margin 5年序列 ----
try:
    am = fetch('/ashare-market/history.json')
    b = am['breadth']   # [date, up, down, limit_up, limit_down, breadth_idx] 新→旧
    m = am['margin']    # [date, balance_yi, delta_yi]
    result['sources']['breadth'] = {
        "n": len(b), "latest": b[0][0] if b else None,
        "rows": b[:260],  # 近260交易日（~1年）+ 全量统计按全序列算
        "col_note": "[date, up, down, limit_up, limit_down, breadth_composite]·站方口径或不含北交所(与数据宝差~16家)·分位计算用站方自身序列保证同源"
    }
    result['sources']['margin_5y'] = {
        "n": len(m), "latest": m[0][0] if m else None,
        "rows": m[:260],
        "col_note": "[date, 融资余额亿, 当日净变化亿]·与东财margin_em逐日一致(11-19: 21927.426同源验证)"
    }
    result['fetched_at'] = b[0][0] if b else None
except Exception as e:
    result['sources']['breadth'] = {"error": str(e)[:200]}

# ---- 站2: 四大期指贴水 ----
try:
    fb = fetch('/index-futures-basis/basis-history.json')
    series = {}
    for k in ['IH', 'IF', 'IC', 'IM']:
        arr = fb['series'][k]           # 旧→新 [date, discount_pts, annual_pct, contract, remaining_td, ?]
        cov = fb['coverage'][k]
        series[k] = {
            "rows": arr[-260:],         # 近260交易日
            "latest_date": arr[-1][0] if arr else None,
            "annual_pct": arr[-1][2] if arr else None,
            "contract": arr[-1][3] if arr else None,
            "start": cov['start'], "end": cov['end'], "n": cov['paired_days']
        }
    result['sources']['futures_basis'] = {
        "series": series,
        "col_note": "[date, 贴水点数, 年化贴水率%(正=贴水·负=升水), 主力合约, 剩余交易日, ?]·按站方calc.js口径(tradingAnnual=points/spot*244/remaining)"
    }
except Exception as e:
    result['sources']['futures_basis'] = {"error": str(e)[:200]}

# ---- 站3: ETF放量跟踪（官方披露口径净申购+尾盘占比） ----
try:
    snap = fetch('/etf-turnover/api/snapshot')
    items = []
    for it in snap.get('items', []):
        items.append({
            "code": it.get('code'), "name": it.get('name'), "index": it.get('index'),
            "group": it.get('group'), "huijin_yi": it.get('huijin_yi'),
            "amount_yi": it.get('amount_yi'), "pct": it.get('pct'),
            "avg20_yi": it.get('avg20_yi'), "ratio": it.get('ratio'),
            "tail_ratio": it.get('tail_ratio'), "net_yi": it.get('subscr_net_yi'),
            "shares_yi": it.get('shares_yi'), "shares_status": it.get('shares_status'),
            "prev_share_date": it.get('prev_share_date')
        })
    result['sources']['etf_official'] = {
        "trade_date": snap.get('trade_date'), "items": items,
        "summary": {k: snap['summary'].get(k) for k in ['all_net_yi', 'amount_yi', 'ratio', 'avg20_yi', 'coverage']},
        "col_note": "净申购=官方披露份额差分×价格(滞后1-2日·站方标注'估值')·huijin_yi=汇金2025年报持仓亿份·tail_ratio=尾盘成交占比·ratio=成交/20日均量"
    }
    his = fetch('/etf-turnover/api/history')
    days = sorted(his.get('days', []), key=lambda x: x['date'])[-30:]
    result['sources']['etf_official']['days30'] = [{
        "date": x['date'], "amount_yi": round(x['summary']['amount_yi'], 1),
        "net_yi": x['summary']['all_net_yi'], "ratio": round(x['summary']['ratio'], 2)
    } for x in days]
except Exception as e:
    result['sources']['etf_official'] = {"error": str(e)[:200]}

import datetime
result['fetch_time'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

# ---- 分位统计（2026-11-21·P2-6阈值历史化·模板渲染数据源） ----
def pctile_rank(series, value):
    """value在series中的百分位(0-100·越大越高于历史)"""
    if value is None: return None
    s = [x for x in series if x is not None]
    if not s: return None
    return round(100.0 * sum(1 for x in s if x <= value) / len(s), 1)

try:
    b_full = fetch('/ashare-market/history.json')['breadth']
    m_full = fetch('/ashare-market/history.json')['margin']
except Exception:
    b_full = result['sources'].get('breadth', {}).get('rows', [])
    m_full = result['sources'].get('margin_5y', {}).get('rows', [])

stats = {}
try:
    # 今日值（站方最新行）
    tb, tm = b_full[0], m_full[0]
    ld_series = [r[4] for r in b_full[1:]]     # 全历史·剔除当日
    lt_series = [r[3] for r in b_full[1:]]
    bal_series = [r[1] for r in m_full[1:] if r[1]]
    n_y = len(b_full)
    stats['limit_down'] = {
        "today": tb[4], "rank_pct": pctile_rank(ld_series, tb[4]),
        "median": sorted(ld_series)[len(ld_series)//2],
        "n": len(ld_series), "note": f"{n_y}日序列(2021-11起~5年)"}
    stats['limit_up'] = {
        "today": tb[3], "rank_pct": pctile_rank(lt_series, tb[3]),
        "median": sorted(lt_series)[len(lt_series)//2],
        "n": len(lt_series), "note": "同上序列"}
    stats['margin_balance'] = {
        "today": round(tm[1], 0), "rank_pct": pctile_rank(bal_series, tm[1]),
        "median": sorted(bal_series)[len(bal_series)//2],
        "max": round(max(bal_series), 0), "min": round(min(bal_series), 0),
        "n": len(bal_series), "note": f"近{len(bal_series)}日融资余额分位(站方margin序列·与东财margin_em同源)"}
    # 贴水分位（年化贴水率·剔除当日？贴水站更新至T-1·直接用全序列）
    fbs = result['sources'].get('futures_basis', {}).get('series', {})
    stats['basis'] = {}
    for k, v in fbs.items():
        ann = [r[2] for r in v.get('rows', []) if r[2] is not None]
        cur = v.get('annual_pct')
        if ann and cur is not None:
            stats['basis'][k] = {
                "today": round(cur, 2), "rank_pct": pctile_rank(ann, cur),
                "median": sorted(ann)[len(ann)//2], "n": len(ann),
                "contract": v.get('contract'),
                "note": "年化贴水率%（正=贴水）260日序列分位"}
    result['percentile_stats'] = stats
except Exception as e:
    result['percentile_stats'] = {"error": str(e)[:200]}

with open(f'{OUT}/external_benchmarks.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, separators=(',', ':'))

# 摘要打印
for k, v in result['sources'].items():
    if 'error' in v:
        print(f"!! {k}: {v['error']}")
    else:
        print(f"OK {k}: n={v.get('n', v.get('trade_date', '-'))}")
fb = result['sources'].get('futures_basis', {})
if 'series' in fb:
    print("期指年化贴水%:", {k: v['annual_pct'] for k, v in fb['series'].items()})
eo = result['sources'].get('etf_official', {})
if 'summary' in eo:
    print("站方官方口径净申购:", eo['summary'].get('all_net_yi'), "亿 | 放量倍数:", eo['summary'].get('ratio'))
