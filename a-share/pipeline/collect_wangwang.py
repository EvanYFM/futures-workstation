#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""汪汪队自建版：国家队ETF净申购跟踪 (2026-11-17 接入, TA授权自建)
背景: 汪汪队ETF跟踪器(etf-turnover-tracker.app.workbuddy.host)站方自11-06起停更(连续8+交易日),
政府卡判定失去净申购数据源。本脚本复刻其逻辑, 数据源改为腾讯行情接口直采。

核心逻辑(与站方一致, 2026-11-17校验通过: 核心池重算=站方0.1亿吻合·近12日序列逐日一致):
- 名单: 24只汇金标签ETF(20只core+4只watch, 源自汪汪队快照, 汇金2025年报前十大持有人历史标签)
- 净申购(亿元) = (今日份额 - 昨日份额) × 今日价格    [份额单位: 亿份]
- 份额来源: 腾讯行情 qt.gtimg.cn 总股本字段(=ETF份额, 已验证: 510300份额×价格=市值字段互证)
- 判定(RUNBOOK第七节): 大跌日(沪指<-1%)核心池净申购>100亿=疑似强托底 / 50-100亿=温和承接 /
  小跌日>50亿=温和承接 / 大涨日≈0=观望; 份额增长≠汇金独买——一律「疑似」表述

口径警示: 2026-05-01起新规删除基金前十大持有人强制披露, 汇金当前持仓不可公开验证,
名单仅为历史标签; 份额增长≠汇金独买(其他机构/散户同样可申购)。

用法: python3 collect_wangwang.py <YYYYMMDD>
输出: data/daily/<date>/etf_wangwang.json + data/participants/wangwang_shares.csv(份额库, 追加式)
"""
import json, re, subprocess, sys, os, csv, urllib.request

UNIVERSE = [
    # (code, tcode, name, group) — 源自汪汪队快照 2026-11-06
    ("510300", "sh510300", "沪深300ETF华泰柏瑞", "core"),
    ("510310", "sh510310", "沪深300ETF易方达", "core"),
    ("510050", "sh510050", "上证50ETF华夏", "core"),
    ("510330", "sh510330", "沪深300ETF华夏", "core"),
    ("159919", "sz159919", "沪深300ETF嘉实", "core"),
    ("512100", "sh512100", "中证1000ETF南方", "core"),
    ("588080", "sh588080", "科创50ETF易方达", "core"),
    ("159915", "sz159915", "创业板ETF易方达", "core"),
    ("510500", "sh510500", "中证500ETF南方", "core"),
    ("159845", "sz159845", "中证1000ETF华夏", "core"),
    ("560010", "sh560010", "中证1000ETF广发", "core"),
    ("510180", "sh510180", "上证180ETF华安", "core"),
    ("159629", "sz159629", "中证1000ETF富国", "core"),
    ("510230", "sh510230", "金融ETF国泰", "core"),
    ("159922", "sz159922", "中证500ETF嘉实", "core"),
    ("512500", "sh512500", "中证500ETF华夏", "core"),
    ("515800", "sh515800", "中证800ETF汇添富", "core"),
    ("159952", "sz159952", "创业板ETF广发", "core"),
    ("588050", "sh588050", "科创50ETF工银", "core"),
    ("159901", "sz159901", "深证100ETF易方达", "core"),
    ("588000", "sh588000", "科创50ETF华夏", "watch"),
    ("512050", "sh512050", "A500ETF华夏", "watch"),
    ("159338", "sz159338", "中证A500ETF国泰", "watch"),
    ("159339", "sz159339", "A500ETF银华", "watch"),
]
SHARES_DB = "data/participants/wangwang_shares.csv"   # 日期,code,shares_yi(亿份)
WW_SNAPSHOT_URL = "https://etf-turnover-tracker.app.workbuddy.host/data/snapshot.js?sharecode=2V35TELSL4"


def fetch_qq(tcodes):
    """腾讯批量行情 → {code: {price, pct, amount_yi, shares_yi}}"""
    url = "https://qt.gtimg.cn/q=" + ",".join(tcodes)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    raw = urllib.request.urlopen(req, timeout=15).read().decode("gbk", "ignore")
    out = {}
    for m in re.finditer(r'v_(s[hz]\d{6})="([^"]+)"', raw):
        tcode, line = m.group(1), m.group(2)
        f = line.split("~")
        code = tcode[2:]
        try:
            price = float(f[3]); prev = float(f[4])
            mktcap = float(f[45]) if len(f) > 45 and f[45] else None   # 总市值(亿)
            shares_long = next((x for x in f[::-1] if re.fullmatch(r"\d{11,13}", x or "")), None)  # 10-10000亿份级整数=总股本
            if shares_long:
                shares_yi = round(int(shares_long) / 1e8, 3)
                # 互证: 份额×价格 ≈ 市值(容差5%)
                if mktcap and abs(shares_yi * price - mktcap) / mktcap > 0.05:
                    shares_yi = round(mktcap / price, 3)   # 用市值反推兜底
            elif mktcap:
                shares_yi = round(mktcap / price, 3)
            else:
                shares_yi = None
            amount_yi = round(float(f[37]) / 1e4, 1) if len(f) > 37 and f[37] else None  # 成交额(万→亿)
            pct = round((price / prev - 1) * 100, 2) if prev else None
            out[code] = {"price": price, "pct": pct, "amount_yi": amount_yi, "shares_yi": shares_yi}
        except (ValueError, IndexError):
            continue
    return out


def load_shares_db():
    """本地份额库 → {date: {code: shares_yi}}"""
    db = {}
    if os.path.exists(SHARES_DB):
        with open(SHARES_DB) as f:
            for row in csv.DictReader(f):
                db.setdefault(row["date"], {})[row["code"]] = float(row["shares_yi"])
    return db


def init_db_from_ww():
    """首次运行: 从汪汪队最后快照(245日历史至20261105)初始化份额库"""
    r = subprocess.run(["curl", "-s", "-m", "25", WW_SNAPSHOT_URL,
                        "-H", "User-Agent: Mozilla/5.0"], capture_output=True, text=True)
    m = re.search(r'window\.SNAPSHOT\s*=\s*(\{.*\})\s*;?\s*$', r.stdout, re.S)
    if not m:
        return None
    S = json.loads(m.group(1))
    sh = S["shares_history"]
    rows = []
    for d in sorted(sh.keys()):
        for code, v in sh[d].items():
            rows.append({"date": d, "code": code, "shares_yi": v})
    with open(SHARES_DB, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "code", "shares_yi"])
        w.writeheader(); w.writerows(rows)
    return sorted(sh.keys())[-1]


def main(date):
    OUT = f"data/daily/{date}"
    os.makedirs(OUT, exist_ok=True)
    db = load_shares_db()
    if not db:
        last = init_db_from_ww()
        db = load_shares_db()
        print(f"[init] 份额库已从汪汪队快照初始化(历史至{last})")
    dates = sorted(db.keys())
    prev_date = dates[-1]
    gap_days = None

    q = fetch_qq([t for _, t, _, _ in UNIVERSE])
    if len(q) < 15:
        print(f"ERR: 腾讯行情仅取到{len(q)}只(预期24)"); sys.exit(1)

    today_shares, items, net_core, net_all, amount_sum = {}, [], 0.0, 0.0, 0.0
    for code, tcode, name, group in UNIVERSE:
        qi = q.get(code)
        if not qi or qi["shares_yi"] is None:
            continue
        today_shares[code] = qi["shares_yi"]
        prev_s = db[prev_date].get(code)
        net_yi = round((qi["shares_yi"] - prev_s) * qi["price"], 1) if prev_s is not None else None
        if group == "core" and net_yi is not None:
            net_core += net_yi
        if net_yi is not None:
            net_all += net_yi
        amount_sum += qi["amount_yi"] or 0
        items.append({"code": code, "name": name, "group": group, "price": qi["price"], "pct": qi["pct"],
                      "shares_yi": qi["shares_yi"], "prev_shares_yi": prev_s,
                      "net_sub_yi": net_yi, "amount_yi": qi["amount_yi"]})

    # 追加今日份额到库
    with open(SHARES_DB, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "code", "shares_yi"])
        for code, v in today_shares.items():
            w.writerow({"date": date, "code": code, "shares_yi": v})

    # 差分基准日数: 基准日与今日之间的交易日跨度(库内无中间日=跨停更期, 用日历近似: 每自然周5个交易日)
    import datetime as _dt
    d0 = _dt.datetime.strptime(prev_date, "%Y%m%d"); d1 = _dt.datetime.strptime(date, "%Y%m%d")
    cal_days = (d1 - d0).days
    gap_days = max(1, round(cal_days * 5 / 7))  # 日历近似交易日(含今日)

    top_sub = sorted([i for i in items if i["net_sub_yi"] is not None],
                     key=lambda x: -x["net_sub_yi"])[:5]
    out = {
        "source": "自建汪汪队(腾讯行情总股本=ETF份额·2026-11-17 TA授权接入) — 原站方etf-turnover-tracker停更后复刻",
        "logic": "净申购(亿元)=(今日份额-基准日份额)×今日价格; 份额=腾讯行情总股本字段(与市值字段互证·容差5%)",
        "trade_date": date, "base_date": prev_date, "base_gap_trading_days": gap_days,
        "official_trade_date": prev_date,
        "timing_note": "2026-11-23时点修正: 深交所ETF(159xxx)在T日18:31已显示S(T)·上交所ETF(51x/56x/58x)仍为S(T-1)——本快照净申购为深市T日+沪市T-1混合时点(沪市占汇金权重约80%), 全口径T日值次日补全",
        "caveat": "汇金名单=2025年报前十大持有人历史标签(2026-05起新规不再披露); 份额增长≠汇金独买——'疑似'表述;"
                  + (f"首日运行: 基准日{prev_date}距今跨站方停更期, 净申购为{gap_days}个交易日累计口径(非单日)" if gap_days and gap_days >= 2 else "单日口径"),
        "universe": f"{len(items)}/24只汇金标签ETF(core 20只判定口径)",
        "today": {
            "net_subscription_core_yi": round(net_core, 1),
            "net_subscription_all_yi": round(net_all, 1),
            "turnover_yi": round(amount_sum, 1),
            "top_subscription": [{"code": t["code"], "name": t["name"].replace("ETF", ""), "net": t["net_sub_yi"],
                                  "shares_delta_yi": round(t["shares_yi"] - t["prev_shares_yi"], 2)} for t in top_sub],
        },
    }
    path = f"{OUT}/etf_wangwang.json"
    json.dump(out, open(path, "w"), ensure_ascii=False, indent=1)
    print(f"saved {path}")
    print(f"核心池净申购: {round(net_core,1)}亿 / 全名单{round(net_all,1)}亿 (基准{prev_date}·跨{gap_days}个交易日)·成交{round(amount_sum,1)}亿")
    print("top申购:", [(t['name'].replace('ETF',''), t['net']) for t in out['today']['top_subscription'][:3]])


if __name__ == "__main__":
    import datetime as _dt
    main(sys.argv[1] if len(sys.argv) > 1 else _dt.date.today().strftime("%Y%m%d"))
