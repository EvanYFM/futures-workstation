#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""结构化运行日志：为每个交易日的盘后任务记录阶段耗时、数据源状态、降级与发布核验。

产物：a-share/data/runs/<YYYYMMDD>.json（公开可审计·不含凭据）
用法：
  python tools/write_run.py 20261214 --start
  python tools/write_run.py 20261214 --stage collect --status ok --note "28文件·fund_flow降级"
  python tools/write_run.py 20261214 --stage verify --status ok
  python tools/write_run.py 20261214 --source "东财涨停池:ok:0"   # 名称:状态:重试次数
  python tools/write_run.py 20261214 --degraded "fund_flow_ak 腾讯口径兜底"
  python tools/write_run.py 20261214 --publish-commit <sha> --live-url <url>
  python tools/write_run.py 20261214 --finish
  python tools/write_run.py 20261214 --show

约定：
  - 时间为 Asia/Shanghai（+08:00）；阶段按调用顺序追加。
  - SLA：19:00 启动，20:30 目标完成发布，21:30 宽限上限；--finish 时自动判定 met。
"""
import json, os, sys, argparse, datetime, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.abspath(os.path.join(HERE, "..", "data", "runs"))
TZ = datetime.timezone(datetime.timedelta(hours=8))
SLA_TARGET = "20:30"
SLA_LIMIT = "21:30"


def now():
    return datetime.datetime.now(TZ).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def path(date):
    return os.path.join(RUNS, f"{date}.json")


def load(date):
    p = path(date)
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return {
        "date": date, "runId": f"{date}-{datetime.datetime.now(TZ).strftime('%H%M%S')}-{uuid.uuid4().hex[:4]}",
        "tz": "Asia/Shanghai", "retrospective": False,
        "startedAt": None, "finishedAt": None,
        "sla": {"start": "19:00", "target": SLA_TARGET, "limit": SLA_LIMIT, "deliveredAt": None, "met": None},
        "stages": [], "sources": [], "degraded": [], "publish": {},
    }


def save(date, obj):
    os.makedirs(RUNS, exist_ok=True)
    json.dump(obj, open(path(date), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date")
    ap.add_argument("--start", action="store_true")
    ap.add_argument("--finish", action="store_true")
    ap.add_argument("--stage")
    ap.add_argument("--status", default="ok", choices=["ok", "degraded", "fail", "skip"])
    ap.add_argument("--note", default="")
    ap.add_argument("--source", action="append", default=[], help="名称:状态:重试次数")
    ap.add_argument("--degraded", action="append", default=[])
    ap.add_argument("--publish-commit")
    ap.add_argument("--live-url")
    ap.add_argument("--retrospective", action="store_true")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()

    o = load(a.date)
    if a.retrospective:
        o["retrospective"] = True

    if a.show:
        print(json.dumps(o, ensure_ascii=False, indent=1))
        return

    if a.start:
        o["startedAt"] = o["startedAt"] or now()

    if a.stage:
        prev_end = o["stages"][-1]["endedAt"] if o["stages"] else o["startedAt"]
        secs = None
        if prev_end:
            try:
                secs = int((datetime.datetime.fromisoformat(now()) -
                            datetime.datetime.fromisoformat(prev_end)).total_seconds())
            except Exception:
                secs = None
        o["stages"].append({"name": a.stage, "status": a.status, "endedAt": now(),
                            "secondsSincePrev": secs, "note": a.note})

    for s in a.source:
        parts = s.split(":")
        name, status = parts[0], (parts[1] if len(parts) > 1 else "ok")
        try:
            retries = int(parts[2]) if len(parts) > 2 else 0
        except ValueError:
            retries = 0
        o["sources"].append({"name": name, "status": status, "retries": retries})

    for d in a.degraded:
        if d not in o["degraded"]:
            o["degraded"].append(d)

    if a.publish_commit:
        o["publish"]["commit"] = a.publish_commit
        o["publish"]["pushedAt"] = now()
    if a.live_url:
        o["publish"]["liveUrl"] = a.live_url
        o["publish"]["liveVerifiedAt"] = now()

    if a.finish:
        o["finishedAt"] = now()
        if o["publish"].get("liveVerifiedAt"):
            o["sla"]["deliveredAt"] = o["publish"]["liveVerifiedAt"]
            hm = o["sla"]["deliveredAt"][11:16]
            o["sla"]["met"] = hm <= SLA_TARGET
        else:
            o["sla"]["met"] = False

    save(a.date, o)
    print("run %s | stages=%d sources=%d degraded=%d | sla=%s"
          % (a.date, len(o["stages"]), len(o["sources"]), len(o["degraded"]), o["sla"]["met"]))


if __name__ == "__main__":
    main()
