#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""东财全市场资金流（akshare 版·替代 push2delay/page_reader 降级链）

背景：原 7b 段依赖 push2delay（被 WAF tarpit，75s 子进程超时）→ 降级 fetch_fund_flow_web.py
（依赖未部署的 page_reader，Windows 无 fork 亦不可用）。
本脚本改用 akshare `stock_market_fund_flow`（东财 datacenter 同源），可直接产出：
  今日五档（主力/超大单/大单/中单/小单）+ 近 12 日主力序列。
口径校验：2026-12-11 主力 -229.19亿/超大单 -138.18/大单 -91.01/中单 -69.55/小单 +298.74，
与旧东财网页口径逐项一致。

用法: python fetch_fund_flow_ak.py [YYYYMMDD]
输出: data/daily/<date>/fund_flow_em.json
"""
import json, os, sys, datetime, time

import akshare as ak
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATE = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().strftime("%Y%m%d")
OUT = os.path.join(HERE, "data", "daily", DATE)
os.makedirs(OUT, exist_ok=True)


def yi(v):
    return round(float(v) / 1e8, 2)


def fetch_with_retry(tries=3, waits=(3, 8)):
    """东财 push2his 会间歇性断连（WAF tarpit）→ 最多3次，间隔递增；仍失败返回 None"""
    last = None
    for i in range(tries):
        try:
            return ak.stock_market_fund_flow(), None
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:80]}"
            if i < len(waits):
                time.sleep(waits[i])
    return None, last


def tencent_fallback(out_dir):
    """兜底：腾讯个股口径（a_spot_tx 的 zllr/zllc 汇总）——仅主力总数，无五档细分"""
    p = os.path.join(out_dir, "a_spot_tx.csv")
    if not os.path.exists(p):
        return None
    tx = pd.read_csv(p)
    if not {"zllr", "zllc"} <= set(tx.columns):
        return None
    inflow = pd.to_numeric(tx["zllr"], errors="coerce").sum() / 1e4
    outflow = pd.to_numeric(tx["zllc"], errors="coerce").sum() / 1e4
    return round(inflow - abs(outflow), 2) if outflow < 0 else round(inflow - outflow, 2)


def main():
    df, err = fetch_with_retry()
    if df is None:
        # 降级：腾讯个股口径兜底，显式标注
        fb = tencent_fallback(OUT)
        ff = {"today": {"date": DATE, "main": fb, "main_pct": None, "super": None, "big": None,
                        "mid": None, "small": None,
                        "src": "腾讯个股口径兜底(a_spot_tx zllr/zllc 汇总)·东财 push2his 三次失败: %s" % (err or "")},
              "days": [], "degraded": True,
              "splits_note": "板块拆分由数据宝当日文章提供"}
        p = os.path.join(OUT, "fund_flow_em.json")
        json.dump(ff, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("DEGRADED fund_flow_em.json: 东财不可达(%s) → 腾讯口径 main=%s" % (err, fb))
        return

    df["日期"] = pd.to_datetime(df["日期"]).dt.strftime("%Y%m%d")
    row = df[df["日期"] == DATE]
    if row.empty:
        # 当日未更新 → 取最新一行并标注
        row = df.tail(1)
        stale = True
    else:
        stale = False
    r = row.iloc[0]

    ff = {
        "today": {
            "date": r["日期"],
            "main": yi(r["主力净流入-净额"]),
            "main_pct": round(float(r["主力净流入-净占比"]), 2),
            "super": yi(r["超大单净流入-净额"]),
            "super_pct": round(float(r["超大单净流入-净占比"]), 2),
            "big": yi(r["大单净流入-净额"]),
            "big_pct": round(float(r["大单净流入-净占比"]), 2),
            "mid": yi(r["中单净流入-净额"]),
            "mid_pct": round(float(r["中单净流入-净占比"]), 2),
            "small": yi(r["小单净流入-净额"]),
            "small_pct": round(float(r["小单净流入-净占比"]), 2),
            "src": "akshare stock_market_fund_flow（东财 datacenter 同源·沪深两市合计）",
        },
        "days": [],
        "splits_note": "板块拆分（创业板/科创板/沪深300成份）由数据宝当日文章提供，本脚本不产出",
        "stale": stale,
    }
    tail = df.tail(12)
    for _, x in tail.iterrows():
        ff["days"].append({
            "date": f"{x['日期'][4:6]}/{x['日期'][6:]}",
            "main": yi(x["主力净流入-净额"]),
            "super": yi(x["超大单净流入-净额"]),
            "big": yi(x["大单净流入-净额"]),
        })

    # 腾讯个股口径流入/流出（与旧版一致·a_spot_tx 若已存在）
    tx_path = os.path.join(OUT, "a_spot_tx.csv")
    if os.path.exists(tx_path):
        tx = pd.read_csv(tx_path)
        if {"zllr", "zllc"} <= set(tx.columns):
            ff["today"]["main_in"] = round(pd.to_numeric(tx["zllr"], errors="coerce").sum() / 1e4, 1)
            ff["today"]["main_out"] = round(-pd.to_numeric(tx["zllc"], errors="coerce").sum() / 1e4, 1)
            ff["today"]["main_in_note"] = "main_in/out=腾讯个股口径(zllr/zllc 汇总)"

    p = os.path.join(OUT, "fund_flow_em.json")
    json.dump(ff, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("OK fund_flow_em.json: date=%s main=%s super=%s big=%s mid=%s small=%s%s"
          % (ff["today"]["date"], ff["today"]["main"], ff["today"]["super"], ff["today"]["big"],
             ff["today"]["mid"], ff["today"]["small"], " [STALE:当日未更新]" if stale else ""))


if __name__ == "__main__":
    main()
