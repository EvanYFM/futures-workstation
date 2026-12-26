#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A股周报 · 周度数据采集（独立于日更链路）

用法: python collect_week.py [YYYYMMDD=本周内任一交易日]
默认取今日所在自然周（周一至周五交易日）。
输出: data/weeks/<YYYY-Www>.json
数据源: 新浪指数日线 / 沪深交易所每日概况（成交额）/ 申万行业历史 / 东财涨停跌停池 /
       东财 datacenter 两融 / 腾讯 ETF 行情（汪汪队）/ 东财大盘资金流（push2his 间歇可达，3 次重试失败标 null）。
"""
import json, os, sys, time, csv, datetime, urllib.request, re

import pandas as pd
import akshare as ak
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
WEEKS = os.path.join(DATA, "weeks")
os.makedirs(WEEKS, exist_ok=True)

ARG = next((a for a in sys.argv[1:] if re.fullmatch(r"\d{8}", a)), None)
END = datetime.date.today() if not ARG else datetime.datetime.strptime(ARG, "%Y%m%d").date()
MONDAY = END - datetime.timedelta(days=END.weekday())
ISO = MONDAY.isocalendar()
WEEK_ID = f"{ISO[0]}-W{ISO[1]:02d}"

SW = [('801010', '农林牧渔'), ('801030', '基础化工'), ('801040', '钢铁'), ('801050', '有色金属'),
      ('801080', '电子'), ('801110', '家用电器'), ('801120', '食品饮料'), ('801130', '纺织服饰'),
      ('801140', '轻工制造'), ('801150', '医药生物'), ('801160', '公用事业'), ('801170', '交通运输'),
      ('801180', '房地产'), ('801200', '商贸零售'), ('801210', '社会服务'), ('801230', '综合'),
      ('801710', '建筑材料'), ('801720', '建筑装饰'), ('801730', '电力设备'), ('801740', '国防军工'),
      ('801750', '计算机'), ('801760', '传媒'), ('801770', '通信'), ('801780', '银行'),
      ('801790', '非银金融'), ('801880', '汽车'), ('801890', '机械设备'), ('801950', '煤炭'),
      ('801960', '石油石化'), ('801970', '环保'), ('801980', '美容护理')]

INDICES = [("sh000001", "上证指数"), ("sz399001", "深证成指"), ("sz399006", "创业板指"),
           ("sh000688", "科创50"), ("sh000300", "沪深300"), ("sh000905", "中证500"),
           ("sh000852", "中证1000"), ("bj899050", "北证50"), ("sh000016", "上证50"),
           ("sz399370", "国证成长"), ("sz399371", "国证价值")]

WW = [("510300", "沪深300ETF华泰柏瑞", "core"), ("510310", "沪深300ETF易方达", "core"),
      ("510050", "上证50ETF华夏", "core"), ("510330", "沪深300ETF华夏", "core"),
      ("159919", "沪深300ETF嘉实", "core"), ("512100", "中证1000ETF南方", "core"),
      ("588080", "科创50ETF易方达", "core"), ("159915", "创业板ETF易方达", "core"),
      ("510500", "中证500ETF南方", "core"), ("159845", "中证1000ETF华夏", "core"),
      ("560010", "中证1000ETF广发", "core"), ("510180", "上证180ETF华安", "core"),
      ("159629", "中证1000ETF富国", "core"), ("510230", "金融ETF国泰", "core"),
      ("159922", "中证500ETF嘉实", "core"), ("512500", "中证500ETF华夏", "core"),
      ("515800", "中证800ETF汇添富", "core"), ("159952", "创业板ETF广发", "core"),
      ("588050", "科创50ETF工银", "core"), ("159901", "深证100ETF易方达", "core"),
      ("588000", "科创50ETF华夏", "watch"), ("512050", "A500ETF华夏", "watch"),
      ("159338", "中证A500ETF国泰", "watch"), ("159339", "A500ETF银华", "watch")]


def retry(fn, tries=3, waits=(3, 8)):
    last = None
    for i in range(tries):
        try:
            return fn(), None
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:90]}"
            if i < len(waits):
                time.sleep(waits[i])
    return None, last


log = []

# ---------- 1. 指数（新浪日线） ----------
idx_daily = {}
week_days = None
for code, name in INDICES:
    df, err = retry(lambda: ak.stock_zh_index_daily(symbol=code))
    if df is None or not len(df):
        log.append(f"index {name} FAIL {err}")
        continue
    df["date"] = df["date"].astype(str).str[:10]
    idx_daily[name] = df[["date", "close"]].copy()
    if name == "上证指数":
        week_days = [x for x in df["date"].tolist() if MONDAY.isoformat() <= x <= END.isoformat()]
    time.sleep(0.15)

if not week_days:
    raise SystemExit(f"未取到上证指数本周日线（{MONDAY}~{END}）")

indices = {}
for name, df in idx_daily.items():
    m = df.set_index("date")["close"]
    before = m[m.index < week_days[0]]
    if not len(before):
        continue
    prev_close = before.iloc[-1]
    last_close = m[week_days[-1]]
    daily = [round((m[dt] / m[m.index < dt].iloc[-1] - 1) * 100, 2) for dt in week_days]
    indices[name] = {"prevClose": round(float(prev_close), 2), "close": round(float(last_close), 2),
                     "weekPct": round((last_close / prev_close - 1) * 100, 2), "dailyPct": daily}

# ---------- 1b. 成交额（沪+深交易所每日概况·股票成交金额·亿元） ----------
def sse_amount(date_s):
    x = ak.stock_sse_deal_daily(date_s)
    return float(x[x["单日情况"] == "成交金额"]["股票"].iloc[0])


def szse_amount(date_s):
    y = ak.stock_szse_summary(date_s)
    return float(y[y["证券类别"] == "股票"]["成交金额"].iloc[0]) / 1e8


m_all = idx_daily["上证指数"].set_index("date")["close"]
cal = sorted(m_all.index)
prev_cal = [x for x in cal if x < week_days[0]][-len(week_days):]

turn = {"daily": [], "sum_yi": None, "avg_yi": None, "prevWeekAvg_yi": None, "vsPrevAvgPct": None}
for dt in week_days:
    ds = dt.replace("-", "")
    a, ea = retry(lambda: sse_amount(ds), tries=2, waits=(1,))
    b, eb = retry(lambda: szse_amount(ds), tries=2, waits=(1,))
    if a is None or b is None:
        log.append(f"turnover {dt} FAIL sse={ea} szse={eb}")
        continue
    turn["daily"].append({"date": dt, "amt": round(a + b, 1)})
if turn["daily"]:
    turn["sum_yi"] = round(sum(x["amt"] for x in turn["daily"]), 1)
    turn["avg_yi"] = round(turn["sum_yi"] / len(turn["daily"]), 1)
prevs = []
for dt in prev_cal:
    ds = dt.replace("-", "")
    a, _ = retry(lambda: sse_amount(ds), tries=2, waits=(1,))
    b, _ = retry(lambda: szse_amount(ds), tries=2, waits=(1,))
    if a is not None and b is not None:
        prevs.append(a + b)
if prevs:
    turn["prevWeekAvg_yi"] = round(sum(prevs) / len(prevs), 1)
    if turn["avg_yi"]:
        turn["vsPrevAvgPct"] = round((turn["avg_yi"] / turn["prevWeekAvg_yi"] - 1) * 100, 1)

# ---------- 2. 申万31行业周涨跌 ----------
industries = []
for code, name in SW:
    df, err = retry(lambda: ak.index_hist_sw(symbol=code, period="day"), tries=2, waits=(1,))
    if df is None or not len(df):
        log.append(f"sw {name} FAIL {err}")
        continue
    df["日期"] = df["日期"].astype(str).str[:10]
    m = df.set_index("日期")["收盘"]
    if week_days[-1] not in m.index:
        log.append(f"sw {name} 缺本周最后交易日 {week_days[-1]}")
        continue
    prev_close = m[m.index < week_days[0]].iloc[-1]
    industries.append({"code": code, "name": name, "close": round(float(m[week_days[-1]]), 2),
                       "weekPct": round((m[week_days[-1]] / prev_close - 1) * 100, 2)})
    time.sleep(0.2)
industries.sort(key=lambda x: -x["weekPct"])

# ---------- 3. 涨停/跌停池（逐日） ----------
limit_daily, lb_max, lb_stock, zt_ind = [], 1, None, {}
for dt in week_days:
    ds = dt.replace("-", "")
    z, zerr = retry(lambda: ak.stock_zt_pool_em(date=ds), tries=2, waits=(1, 3))
    t, terr = retry(lambda: ak.stock_zt_pool_dtgc_em(date=ds), tries=2, waits=(1, 3))
    zc, tc = (0 if z is None else len(z)), (0 if t is None else len(t))
    limit_daily.append({"date": dt, "zt": zc, "dt": tc,
                        "err": None if (z is not None and t is not None) else "source"})
    if z is not None and len(z) and "连板数" in z.columns:
        mx = z.loc[z["连板数"].idxmax()]
        if int(mx["连板数"]) > lb_max:
            lb_max, lb_stock = int(mx["连板数"]), str(mx["名称"])
        for _, r in z.iterrows():
            k = str(r.get("所属行业") or "").strip()
            if k:
                zt_ind[k] = zt_ind.get(k, 0) + 1
zt_top = dict(sorted(zt_ind.items(), key=lambda kv: -kv[1])[:6])

# ---------- 4. 两融（东财 datacenter T+1） ----------
margin = {"rzye": None, "rzrqye": None, "delta_yi": None, "date": None, "prevDate": None, "note": "未取"}
try:
    rr = requests.get("https://datacenter-web.eastmoney.com/api/data/v1/get",
                      params={"reportName": "RPTA_RZRQ_LSHJ", "columns": "ALL", "sortColumns": "dim_date",
                              "sortTypes": "-1", "pageSize": 40, "pageNumber": 1},
                      headers={"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com/"}, timeout=20)
    rows = (rr.json().get("result") or {}).get("data") or []
    # 跳过尚未填充的空值行（如 T+1 当日行已出现但 RZYE=None）
    mm = {str(r["DIM_DATE"])[:10]: r for r in rows if r.get("RZYE") is not None and r.get("RZRQYE") is not None}
    cand = sorted(k for k in mm if k <= week_days[-1])
    before_wk = sorted(k for k in mm if k < week_days[0])
    if cand and before_wk:
        cur, prev_key = cand[-1], before_wk[-1]
        margin = {"date": cur, "rzye": round(mm[cur]["RZYE"] / 1e8, 1),
                  "rzrqye": round(mm[cur]["RZRQYE"] / 1e8, 1),
                  "delta_yi": round((mm[cur]["RZYE"] - mm[prev_key]["RZYE"]) / 1e8, 1),
                  "prevDate": prev_key,
                  "note": "东财 RPTA_RZRQ_LSHJ（含北交所）·T+1；" +
                          ("已含本周最后一个交易日" if cur == week_days[-1] else f"{week_days[-1]} 值次日8:30后发布，当前为 {cur}")}
except Exception as e:
    margin["note"] = f"ERR {str(e)[:70]}"

# ---------- 5. 汪汪队（腾讯份额·周度差分） ----------
def qq_quotes(tcodes):
    url = "https://qt.gtimg.cn/q=" + ",".join(tcodes)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=15).read().decode("gbk", "ignore")
    out = {}
    for m in re.finditer(r'v_(s[hz]\d{6})="([^"]+)"', raw):
        tc, line = m.group(1), m.group(2)
        f = line.split("~")
        code = tc[2:]
        try:
            price = float(f[3])
            mktcap = float(f[45]) if len(f) > 45 and f[45] else None
            shares_long = next((x for x in f[::-1] if re.fullmatch(r"\d{11,13}", x or "")), None)
            if shares_long:
                shares = round(int(shares_long) / 1e8, 3)
                if mktcap and abs(shares * price - mktcap) / mktcap > 0.05:
                    shares = round(mktcap / price, 3)
            elif mktcap:
                shares = round(mktcap / price, 3)
            else:
                shares = None
            out[code] = {"price": price, "shares_yi": shares}
        except (ValueError, IndexError):
            continue
    return out


WW_DB = os.path.join(DATA, "wangwang_week.csv")
LIB = r"C:/Users/29266/WorkBuddy/已有网站优化/a-share-reports/data/participants/wangwang_shares.csv"
BACKFILL = END < datetime.date.today() and os.path.exists(LIB)

if BACKFILL:
    # 回补历史周：用日更份额库（存在完整逐日快照）
    lib = list(csv.DictReader(open(LIB, encoding="utf-8")))
    ldates = sorted({r["date"].replace("-", "") for r in lib})
    wed = week_days[-1].replace("-", "")
    end_d = max(x for x in ldates if x <= wed)
    base_c = [x for x in ldates if x < week_days[0].replace("-", "")]
    base_label = base_c[-1] if base_c else None
    ww_base = {r["code"]: float(r["shares_yi"]) for r in lib if r["date"].replace("-", "") == base_label} if base_label else {}
    ww_end = {r["code"]: float(r["shares_yi"]) for r in lib if r["date"].replace("-", "") == end_d}
    # 价格：腾讯当前价对历史周不适用，用日更 etf 价格库？简化：用周内最后交易日日快照的 etf_sina 收盘价
    px = {}
    # 价格：腾讯日线（前复权末值=实际收盘），取本周最后交易日
    for code, _, _ in WW:
        pre = "sh" if code[0] in "56" else "sz"
        try:
            url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param="
                   f"{pre}{code},day,{week_days[0]},{week_days[-1]},10,qfq")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            js = json.loads(urllib.request.urlopen(req, timeout=12).read().decode("utf-8"))
            node = js["data"][pre + code]
            arr = node.get("qfqday") or node.get("day") or []
            for row in arr:
                if row[0] == week_days[-1]:
                    px[code] = float(row[2])
                    break
        except Exception:
            continue
    wb = {}
    for code, name, grp in WW:
        pr = px.get(code)
        wb[code] = {"price": pr, "shares_yi": ww_end.get(code)}
    note_extra = "（回补：份额取自日更份额库·价格取自当周日更快照）"
else:
    ww_rows = list(csv.DictReader(open(WW_DB, encoding="utf-8"))) if os.path.exists(WW_DB) else []
    ww_base, base_label = {}, None
    if ww_rows:
        base_label = sorted({r["date"] for r in ww_rows})[-1]
        ww_base = {r["code"]: float(r["shares"]) for r in ww_rows if r["date"] == base_label}
    elif os.path.exists(LIB):
        lib = list(csv.DictReader(open(LIB, encoding="utf-8")))
        dates = sorted({r["date"] for r in lib})
        prev_fri = (MONDAY - datetime.timedelta(days=3)).strftime("%Y%m%d")
        cand = [x for x in dates if x <= prev_fri]
        if cand:
            base_label = cand[-1]
            ww_base = {r["code"]: float(r["shares_yi"]) for r in lib if r["date"] == base_label}
            with open(WW_DB, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["date", "code", "shares"])
                w.writeheader()
                for c, v in ww_base.items():
                    w.writerow({"date": base_label, "code": c, "shares": v})
    wb = {}
    try:
        wb = qq_quotes([f"{'sh' if c[0] in '56' else 'sz'}{c}" for c, _, _ in WW])
    except Exception as e:
        log.append(f"ww quotes ERR {str(e)[:60]}")
    seen = {r["date"] for r in ww_rows}
    if wb and week_days[-1] not in seen:
        with open(WW_DB, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["date", "code", "shares"])
            for code, name, grp in WW:
                qi = wb.get(code)
                if qi and qi["shares_yi"] is not None:
                    w.writerow({"date": week_days[-1], "code": code, "shares": qi["shares_yi"]})
    note_extra = ""

ww_items, ww_core, ww_all = [], 0.0, 0.0
for code, name, grp in WW:
    qi = wb.get(code)
    if not qi or qi["shares_yi"] is None or code not in ww_base:
        continue
    price = qi["price"]
    if price is None:
        continue
    net = round((qi["shares_yi"] - ww_base[code]) * price, 2)
    ww_items.append({"code": code, "name": name.replace("ETF", ""), "group": grp, "net": net,
                     "delta_shares": round(qi["shares_yi"] - ww_base[code], 3), "price": price})
    ww_all += net
    if grp == "core":
        ww_core += net
ww_top = sorted(ww_items, key=lambda x: -x["net"])[:5]
ww_bot = sorted(ww_items, key=lambda x: x["net"])[:3]

wangwang = {"baseDate": base_label, "endDate": week_days[-1], "core_yi": round(ww_core, 1),
            "all_yi": round(ww_all, 1), "n": len(ww_items), "top": ww_top, "bot": ww_bot,
            "note": "腾讯行情总股本=ETF份额·周度差分×周末收盘价；深市T日/沪市T-1时点；汇金名单=2025年报历史标签·「疑似」表述" + note_extra}

# ---------- 6. 大盘资金流（东财 push2his·间歇可达） ----------
ff = {"ok": False, "note": "未取（push2his 3 次失败）"}
if BACKFILL:
    # 回补：日更快照 fund_flow.today.main 逐日加总
    try:
        tot = 0.0
        for dt in week_days:
            sp = os.path.join(r"C:/Users/29266/WorkBuddy/已有网站优化/a-share-reports/data/daily",
                              dt.replace("-", ""), "dashboard_data.json")
            v = json.load(open(sp, encoding="utf-8"))["fund_flow"]["today"]["main"]
            tot += float(v)
        ff = {"ok": True, "days": len(week_days), "main": round(tot, 2),
              "note": "回补：日更快照主力净额逐日加总（口径以各日快照为准）"}
    except Exception as e:
        ff = {"ok": False, "note": f"回补失败 {str(e)[:60]}"}
else:
    df, err = retry(lambda: ak.stock_market_fund_flow(), tries=3, waits=(3, 8))
    if df is not None and len(df):
        df["d"] = pd.to_datetime(df["日期"]).dt.strftime("%Y-%m-%d")
        sub = df[df["d"].isin(week_days)].copy()
        if len(sub):
            ff = {"ok": True, "days": len(sub),
                  "main": round(sub["主力净流入-净额"].sum() / 1e8, 2),
                  "super": round(sub["超大单净流入-净额"].sum() / 1e8, 2),
                  "big": round(sub["大单净流入-净额"].sum() / 1e8, 2),
                  "mid": round(sub["中单净流入-净额"].sum() / 1e8, 2),
                  "small": round(sub["小单净流入-净额"].sum() / 1e8, 2),
                  "daily": [{"date": r["d"], "main": round(r["主力净流入-净额"] / 1e8, 2)} for _, r in sub.iterrows()],
                  "note": "东财大盘资金流·区间合计（东财网页版口径）"}
    else:
        ff["note"] = f"未取（push2his 失败: {err}）"

out = {"week": WEEK_ID, "start": week_days[0], "end": week_days[-1], "tradingDays": week_days,
       "generatedAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
       "indices": indices, "turnover": turn, "industries": industries,
       "limit": {"daily": limit_daily, "ztTotal": sum(x["zt"] for x in limit_daily),
                 "dtTotal": sum(x["dt"] for x in limit_daily), "maxLb": lb_max, "maxLbStock": lb_stock,
                 "ztIndustryTop": zt_top},
       "margin": margin, "wangwang": wangwang, "fundflow": ff, "log": log}
json.dump(out, open(os.path.join(WEEKS, WEEK_ID + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("OK", WEEK_ID, week_days[0], "~", week_days[-1], "| days", len(week_days), "| idx", len(indices),
      "| sw", len(industries), "| zt", out["limit"]["ztTotal"], "dt", out["limit"]["dtTotal"],
      "| main", ff.get("main") if ff["ok"] else "未取", "| ww core", wangwang["core_yi"],
      "| turn avg", turn["avg_yi"])
for x in log:
    print("  NOTE:", x)
