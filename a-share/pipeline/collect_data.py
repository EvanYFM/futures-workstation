#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A股每日数据采集脚本（供定时任务调用）
用法: /usr/bin/python3 collect_data.py 20261012
输出: /home/z/my-project/reports/data/daily/<date>/ 下各CSV
说明: 仅采集无需判断的机器可读源; 证券时报资金表/北向文章由agent另行搜索补充
"""
import sys, os, json, time, warnings
import pandas as pd
import akshare as ak

warnings.filterwarnings('ignore')
DATE = sys.argv[1] if len(sys.argv) > 1 else None
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/daily')
OUT = os.path.join(BASE, DATE or 'latest')
os.makedirs(OUT, exist_ok=True)
LOG = []

def save(df, name):
    df.to_csv(os.path.join(OUT, name), index=False)
    LOG.append(f"{name}: {len(df)} rows")

def tryrun(name, fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except Exception as e:
        LOG.append(f"!! {name} ERR: {str(e)[:100]}")
        return None

# 1. 指数快照(新浪)
df = tryrun('index_spot', ak.stock_zh_index_spot_sina)
if df is not None: save(df, 'index_spot_sina.csv')

# 2. 申万一级行业 + 风格指数
df = tryrun('sw_industry', ak.index_realtime_sw, symbol="一级行业")
if df is not None: save(df, 'sw_industry.csv')
df = tryrun('sw_style', ak.index_realtime_sw, symbol="风格指数")
if df is not None: save(df, 'sw_style.csv')

# 3. THS 行业/概念资金流(即时/3日/5日)
for sym, fn in [('即时','ths_flow_d1.csv'), ('3日排行','ths_flow_d3.csv'), ('5日排行','ths_flow_d5.csv')]:
    df = tryrun(f'ths_{sym}', ak.stock_fund_flow_industry, symbol=sym)
    if df is not None: save(df, fn)
df = tryrun('ths_concept', ak.stock_fund_flow_concept)
if df is not None: save(df, 'ths_concept_flow.csv')

# 4. 全A快照(腾讯): 涨跌家数/主力合计
df = tryrun('a_spot', ak.stock_zh_a_spot_tx)
if df is not None: save(df, 'a_spot_tx.csv')

# 5. 涨停池/跌停池(东财push2ex)
# 2026-12-23 固化：剔除停牌异常行（如百傲化学 -100%/成交0/state=S 混入涨停池）放在采集层统一执行并留痕
df = tryrun('zt_pool', ak.stock_zt_pool_em, date=DATE)
if df is not None:
    _raw_n = len(df)
    _bad = df[pd.to_numeric(df['涨跌幅'], errors='coerce') <= 0]
    _removed_names = [f"{r['名称']}({r['涨跌幅']}%)" for _, r in _bad.iterrows()] if len(_bad) else []
    df = df[pd.to_numeric(df['涨跌幅'], errors='coerce') > 0].copy()
    json.dump({'raw_rows': _raw_n, 'kept_rows': len(df), 'removed_rows': len(_removed_names),
               'removed': _removed_names},
              open(os.path.join(OUT, 'zt_pool_filter.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    if _removed_names:
        LOG.append(f"zt_pool 剔除停牌/异常行 {len(_removed_names)} 行（原始{_raw_n}→有效{len(df)}: {'/'.join(_removed_names)}）")
    save(df, 'zt_pool.csv')
df = tryrun('dt_pool', ak.stock_zt_pool_dtgc_em, date=DATE)
if df is not None: save(df, 'dt_pool.csv')
# 5b. 炸板未回封池(东财zbgc)：用于真实封板率=涨停/(涨停+炸板未回封)，替代曾开板重复计数公式
zb_df = tryrun('zbgc_pool', ak.stock_zt_pool_zbgc_em, date=DATE)
if zb_df is not None: save(zb_df, 'zb_pool.csv')

# 6. 两融
# 6a. SSE: 用近7日区间查询(当日单点在17点常返回空导致Length mismatch)
if DATE:
    import datetime
    d0 = datetime.datetime.strptime(DATE, '%Y%m%d')
    start7 = (d0 - datetime.timedelta(days=7)).strftime('%Y%m%d')
    df = tryrun('margin_sse', ak.stock_margin_sse, start_date=start7, end_date=DATE)
    if df is not None and len(df): save(df, 'margin_sse.csv')
    # 6b. 深市官方接口在本环境挂起(SZSE主机不可达), 改用东财datacenter全市场合计
    #     深市 = 全市场(融资余额) - 沪市; 当日盘后即可得(比SZSE官方T+1更早)
    import requests as _rq
    try:
        _H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
              "Referer": "https://data.eastmoney.com/"}
        _r = _rq.get("https://datacenter-web.eastmoney.com/api/data/v1/get",
            params={"reportName": "RPTA_RZRQ_LSHJ", "columns": "ALL",
                    "sortColumns": "dim_date", "sortTypes": "-1", "pageSize": 90, "pageNumber": 1},
            headers=_H, timeout=20)
        _rows = (_r.json().get('result') or {}).get('data') or []
        _em = [{"date": r['DIM_DATE'][:10], "rzye": round(r['RZYE']/1e8, 1),
                "rzrqye": round(r['RZRQYE']/1e8, 1), "rzjme": round(r['RZJME']/1e8, 1)} for r in _rows]
        json.dump(_em, open(os.path.join(OUT, 'margin_em.json'), 'w'), ensure_ascii=False)
        LOG.append(f"margin_em.json: {len(_em)} rows, 最新 {_em[0]['date'] if _em else '?'} 融资余额 {_em[0]['rzye'] if _em else '?'}亿")
    except Exception as e:
        LOG.append(f"!! margin_em ERR {str(e)[:80]}")

# 7. ETF(新浪)
df = tryrun('etf', ak.fund_etf_category_sina, symbol="ETF基金")
if df is not None: save(df, 'etf_sina.csv')

# 7b. 东财资金流直连子进程（仅非 Windows 平台保留；Windows spawn 无 main guard 会重跑主脚本第1-7a段，造成 75s 假超时与并发写 CSV 风险 → Windows 直接走 7c akshare）
if os.name != 'nt':
    # 7b. 东财资金流(push2delay当日 + push2his历史; 2026-10-13修复: 加Referer头后push2his可用)
    # 2026-10-21 tarpit防护(10-20教训: push2delay被WAF tarpit, requests read-timeout不触发, 进程卡死5分钟须人工kill):
    # 整段放进子进程, join(75s)不结束即terminate → 自动降级fetch_fund_flow_web.py(东财网页版, page_reader渲染, 已验证可用)
    import requests as _rq2
    import multiprocessing as _mp

    def _em_fundflow_worker(q):
        """子进程: 直连东财API采集资金流; 结果经Queue回传, 父进程落盘"""
        import json as _json, os as _os
        _EM_H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                 "Referer": "https://data.eastmoney.com/"}
        ff = {}
        r = _rq2.get("https://push2delay.eastmoney.com/api/qt/ulist.np/get",
            params={"fltt": 2, "secids": "1.000001,0.399001", "fields": "f62,f66,f72,f78,f84"},
            headers=_EM_H, timeout=(5, 12))
        diff = r.json().get('data', {}).get('diff', [])
        if len(diff) >= 2:
            s = [diff[0].get(k, 0) or 0 for k in ['f62','f66','f72','f78','f84']]
            z = [diff[1].get(k, 0) or 0 for k in ['f62','f66','f72','f78','f84']]
            tot = [round((a+b)/1e8, 2) for a, b in zip(s, z)]
            ff['today'] = {"main": tot[0], "super": tot[1], "big": tot[2], "mid": tot[3], "small": tot[4],
                           "main_pct": None}
            r2 = _rq2.get("https://push2delay.eastmoney.com/api/qt/ulist.np/get",
                params={"fltt": 2, "secids": "0.399006,1.000688,1.000300", "fields": "f12,f14,f62"},
                headers=_EM_H, timeout=(5, 12))
            d2 = r2.json().get('data', {}).get('diff', [])
            ff['splits'] = {}
            for x in d2:
                nm = str(x.get('f14') or x.get('f12'))
                key = {'创业板指': '创业板', '科创50': '科创板'}.get(nm, '沪深300成份')
                ff['splits'][key] = round((x.get('f62') or 0)/1e8, 2)
        r3 = _rq2.get("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get",
            params={"lmt": 12, "klt": 101, "secid": "1.000001", "secid2": "0.399001",
                    "fields1": "f1,f2,f3,f7",
                    "fields2": "f51,f52,f53,f54,f55,f56"},
            headers=_EM_H, timeout=(5, 12))
        kl = (r3.json().get('data') or {}).get('klines') or []
        ff['days'] = [{"date": k.split(',')[0][5:].replace('-', '/'),
                       "main": round(float(k.split(',')[1])/1e8, 2),
                       "super": round(float(k.split(',')[5])/1e8, 2),
                       "big": round(float(k.split(',')[4])/1e8, 2)} for k in kl]
        try:
            tx = pd.read_csv(os.path.join(OUT, 'a_spot_tx.csv'))
            zllr = pd.to_numeric(tx['zllr'], errors='coerce').sum()/1e4
            zllc = pd.to_numeric(tx['zllc'], errors='coerce').sum()/1e4
            if 'today' in ff:
                ff['today']['main_in'] = round(zllr, 1)
                ff['today']['main_out'] = round(zllc, 1)
                ff['today']['main_in_note'] = '腾讯个股口径汇总(东财流入流出细分接口未开放)'
        except Exception as e:
            q.put(('WARN', f"ff_txsum ERR {str(e)[:60]}"))
        _json.dump(ff, open(os.path.join(OUT, 'fund_flow_em.json'), 'w'), ensure_ascii=False)
        q.put(('OK', f"fund_flow_em.json: today={ff.get('today',{}).get('main')}亿 splits={ff.get('splits')} days={len(ff.get('days',[]))}"))

    try:
        if _mp.get_start_method(allow_none=True) is None:
            _mp.set_start_method('fork')
        _q = _mp.Queue()
        _p = _mp.Process(target=_em_fundflow_worker, args=(_q,), daemon=True)
        _p.start(); _p.join(75)
        if _p.is_alive():
            _p.terminate(); _p.join(3)
            LOG.append("!! fund_flow_em TIMEOUT(75s, 疑push2delay tarpit) → 已terminate, 降级网页版")
            _ffweb_done = False
        else:
            try:
                _st, _msg = _q.get_nowait()
                LOG.append(_msg if _st == 'OK' else f"!! {_msg}")
                _ffweb_done = _st == 'OK'
            except Exception:
                _ffweb_done = False
                LOG.append(f"!! fund_flow_em 子进程异常退出(exit={_p.exitcode})")
        # 降级: 东财网页版dpzjlx.html经page_reader渲染(2026-10-17起已验证, 2026-10-21固化为自动路径)
        if not _ffweb_done:
            import subprocess as _sp
            try:
                _cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fetch_fund_flow_web.py')]
                if DATE: _cmd.append(DATE)
                _r = _sp.run(_cmd, capture_output=True, text=True, timeout=180, cwd=os.path.dirname(os.path.abspath(__file__)))
                _log = (_r.stdout or '') + (_r.stderr or '')
                if 'OK' in _log and os.path.exists(os.path.join(OUT, 'fund_flow_web.json')):
                    LOG.append(f"fund_flow_web.json 降级成功: {_log.strip().splitlines()[-1][:100] if _log.strip() else 'OK'}")
                else:
                    LOG.append(f"!! fund_flow_web 降级失败: {_log.strip()[-120:]}")
            except Exception as e:
                LOG.append(f"!! fund_flow_web 降级异常: {str(e)[:80]}")
    except Exception as e:
        LOG.append(f"!! fund_flow_em ERR {str(e)[:90]}")
else:
    LOG.append('fund_flow: Windows 跳过 7b 子进程与网页降级（避免 spawn 假超时），直接进入 7c akshare 主通道')

# 7c. 兜底（2026-12-13 固化·Windows 常备路径）: 直连 push2delay + page_reader 降级均不可用时，
#     走 akshare `stock_market_fund_flow`（东财 datacenter 同源·今日五档+12日主力序列）；
#     该接口亦可能被 WAF 间歇断开，脚本自带 3 次重试与腾讯个股口径兜底，均失败则标 degraded。
if os.name == 'nt' or not os.path.exists(os.path.join(OUT, 'fund_flow_em.json')):
    import subprocess as _sp2
    _ffak = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fetch_fund_flow_ak.py')
    try:
        _r2 = _sp2.run([sys.executable, _ffak] + ([DATE] if DATE else []),
                       capture_output=True, text=True, timeout=120,
                       cwd=os.path.dirname(os.path.abspath(__file__)))
        _o2 = ((_r2.stdout or '') + (_r2.stderr or '')).strip()
        LOG.append("fund_flow_ak: " + (_o2.splitlines()[-1][:120] if _o2 else 'no output'))
    except Exception as e:
        LOG.append(f"!! fund_flow_ak 异常: {str(e)[:80]}")

# 8. 申万31行业逐日历史(近8日) + 申万A指一年(成交额分位)
# 2026-10-30修复: 原判据 `if df is not None` 误用上游残留df(如dt_pool结果),
# 申万实时断连导致sw_industry.csv缺失时照样进分支→FileNotFoundError崩溃→步骤7b-11全丢。
# 改为直接判文件存在(7b资金流降级产物已在上面先落盘, 不受此处影响)。
if os.path.exists(os.path.join(OUT, 'sw_industry.csv')):
    sw = pd.read_csv(os.path.join(OUT, 'sw_industry.csv'))
    hist = {}
    for _, r in sw.iterrows():
        code = str(r['指数代码']).zfill(6)
        h = tryrun(f'sw_hist_{code}', ak.index_hist_sw, symbol=code, period="day")
        if h is not None:
            hist[r['指数名称']] = dict(zip(h['日期'].astype(str).tail(8), h['收盘'].tail(8)))
        time.sleep(0.35)
    json.dump(hist, open(os.path.join(OUT,'sw_hist_31.json'),'w',encoding='utf-8'), ensure_ascii=False)
    LOG.append(f"sw_hist_31.json: {len(hist)} industries")

df = tryrun('swA_hist', ak.index_hist_sw, symbol="801003", period="day")
if df is not None: save(df, 'sw_A_hist.csv')

# 9. 宽基指数历史(风格轮动模块)
for code in ['sh000016','sh000300','sh000905','sh000852','sz399370','sz399371','sh000001','sz399006','sh000688','sz399001']:
    df = tryrun(f'hist_{code}', ak.stock_zh_index_daily, symbol=code)
    if df is not None: df.tail(260).to_csv(os.path.join(OUT, f'hist_{code}.csv'), index=False)
    time.sleep(0.3)
LOG.append("index histories done")

# 10. 热门概念历史：已停用（概念模块已于 2026-10-14 从页面移除，concept_hist.json 无任何下游读取；且 ak.stock_board_concept_index_ths 对 PVDF概念/跨境支付(CIPS)/MR(混合现实) 等名称报 KeyError）
json.dump({}, open(os.path.join(OUT, 'concept_hist.json'), 'w', encoding='utf-8'), ensure_ascii=False)
LOG.append('concept_hist: skipped (模块已移除，保留空占位文件)')

# 11. 中信五风格(kp-research直连)
import subprocess
try:
    r = subprocess.run(['curl','-s','-m','30',
        'https://img.kp-research.cn/static/research/global-style-monitor/dashboard-data.js',
        '-H','User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        '-o', os.path.join(OUT,'kp_data.js')], capture_output=True)
    js = open(os.path.join(OUT,'kp_data.js'),encoding='utf-8').read()
    m = js.find('window.__GLOBAL_STYLE_DATA__')
    LOG.append(f"kp_data.js: {'OK' if m>=0 and len(js)>10000 else 'SUSPECT'} ({len(js)} bytes)")
    # 新鲜度校验: generatedAt若不含当日日期 → 提示agent用申万风格代理补点
    import re as _re
    _g = _re.search(r'"generatedAt":"([^"]+)"', js)
    if _g and DATE:
        _dstr = f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}"
        if _dstr not in _g.group(1):
            LOG.append(f"NOTE: kp_data陈旧(generatedAt={_g.group(1)[:20]}), 五风格需用申万风格指数代理补当日点")
except Exception as e:
    LOG.append(f"!! kp_data ERR {str(e)[:80]}")

# 12. 交易日校验（新浪指数快照缺失时不中断，由下游备源或显式报错处理）
if DATE:
    _idx_p = os.path.join(OUT, 'index_spot_sina.csv')
    if os.path.exists(_idx_p):
        idx = pd.read_csv(_idx_p)
        LOG.append(f"NOTE: 上证指数快照为实时数据({len(idx)}行), 定时任务应在收盘后运行")
    else:
        LOG.append("!! index_spot_sina.csv 缺失（akshare stock_zh_index_spot_sina 失败），请用腾讯 qt.gtimg.cn 备源补齐")

print('\n'.join(LOG))
print(f"\nOUT DIR: {OUT}")
