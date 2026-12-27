# A 股仪表盘 · 生产脚本镜像（审计用）

本目录是 A 股盘后管线**稳定脚本**的版本化镜像，目的是让审计者在**不接触生产工作区**的情况下复核逻辑、口径与门禁。生产执行仍在本地工作区 `C:\Users\29266\WorkBuddy\已有网站优化\a-share-reports\`（原 `/home/z/my-project/reports/` 的恢复版），两者内容一致；日更脚本因每日重写叙事，仓库只保留最近样本。

## 内容

| 文件 | 作用 | 备注 |
|---|---|---|
| `collect_data.py` | 机器采集（12 类源 → 28 文件） | `BASE` 已本地化为脚本同级 `data/daily`；含 7c 资金流兜底 |
| `collect_participants.py` | 参与者序列（红利/中证2000/美债/汇率/融资余额） | |
| `collect_wangwang.py` | 汪汪队 24 只汇金标签 ETF 份额差分 | 依赖工作区 `data/participants/wangwang_shares.csv` |
| `fetch_external_benchmarks.py` | 三站外部基准（涨跌停 5 年分位/期指贴水/ETF 官方明细） | 目标 `https://110.42.251.235` |
| `fetch_fund_flow_ak.py` | 资金流兜底：akshare 东财大盘资金流（今日五档 + 12 日序列） | 3 次重试；失败写 `degraded=true` |
| `patch_daily.py` | 参数化补丁：ext_benchmarks 注入 + 结构性字段补齐 + `deep_keys` 断言 | 缺失 > 0 即非 0 退出 |
| `verify_daily.py` | 交付门禁：deep_keys=0 / 无 NaN / date 匹配 / HTML 占位符残留=0 | 替代已退役的 `verify.js` |
| `build_dashboard.py` | 注入 `__DATA__` / `__ECHARTS__` 生成自包含 HTML（约 1.2MB） | 已去除软链依赖 |
| `dashboard_template.html` | 7 模块模板 | |
| `tools/publish_snapshot.py` | 写发布仓快照 + `dashboard-meta.json` | 传参 `YYYYMMDD` |
| `tools/write_run.py` | 生成结构化运行日志 `a-share/data/runs/<date>.json` | 阶段/源/重试/降级/SLA |
| `samples/` | 2026-12-11 的 `calc` / `assemble` / `assemble2` 四件套样本（三件） | 展示叙述层结构，不作为模板复用 |

## 运行方式（生产工作区）

```bash
cd "<工作区>/a-share-reports"
PY="<python 解释器>"
$PY collect_data.py 20261214
$PY collect_participants.py 20261214
$PY collect_wangwang.py 20261214          # 18:31 之后时点才正确
$PY fetch_external_benchmarks.py 20261214
$PY calc_20261214.py && $PY assemble_20261214.py && $PY assemble2_20261214.py
$PY patch_daily.py 20261214               # 断言结构性缺失=0
$PY build_dashboard.py 2026-12-14
$PY verify_daily.py 20261214 --html       # 必须 PASS
$PY tools/publish_snapshot.py 20261214
$PY tools/write_run.py 20261214 --stage publish --status ok --publish-commit <sha> --live-url <url> --finish
```

随后 `git fetch && git reset --hard origin/main`、`git add a-share/data`、commit、push（gh 凭据，无需 PAT）。

## 口径要点（与手册一致）

- 四条件第 ② 项**固定用东财池**（`dt_pool.csv` 行数）以保持序列连续；机器全口径（含 ST/20cm）仅作标注。
- 两融固定 T+1，`margin_em.json` 含北交所（例：2026-12-10 融资余额 22059.8 亿 / 净额 +87.2 亿）。
- 汪汪队：深市 T 日 + 沪市 T-1；官方值以站方逐只互证（2026-12-11 达 9/9，差 ≤0.01 亿）。
- 叙述层数字必须机器计数；未重建模块标「本期未更新」，不得以旧值冒充当日。
- 判定修正显式记录：当日判定保留 + T+1 补记单列（例：2026-12-11 沪市官方 +121.3 亿 → 全口径由 +32.5 亿上修为 +117.9 亿）。

## 运行日志 schema（`a-share/data/runs/<date>.json`）

```json
{
  "date": "YYYYMMDD", "runId": "…", "tz": "Asia/Shanghai", "retrospective": false,
  "started_at": "…", "finished_at": "…", "retrospective": false,
  "sla": {"start":"19:00","target":"20:30","limit":"21:30","deliveredAt":"…","met":true,"completeness":"full|partial"},
  "stages":  [{"stage":"collect","status":"ok|degraded|fail|skip","at":"ISO时间","note":"…","sources":[],"degraded":[]}],
  "sources": [{"name":"东财涨停池","status":"ok","retries":0}],
  "degraded":["…"], "publish":{"commit":"…","liveUrl":"…","liveVerifiedAt":"…"}
}
```

## 不在本目录的内容

- `RUNBOOK.md` / `HANDOFF.md` / `AGENTS.md` / `DATA_SOURCES_TIMING.md`：位于生产工作区根，`AGENTS.md` 为现役执行清单。
- `data/daily/<date>/`、`data/participants/`：原始数据与份额库，属工作区私有，不入公开仓。

## 2026-12-25 补发记录（最后一期日度快照）

- 2026-12-27 应用户要求用日更全量链补发 12-25 快照（`a-share/data/snapshots/20261225.json`），事后补跑日志见 `a-share/data/runs/20261225.json`（`retrospective: true`，不计入日更 SLA）。样本见 `samples/{calc,assemble,assemble2}_20261225.py`。
- 同步修复：`collect_data.py` 第12段在新浪指数快照缺失时不再直接抛错中断；`patch_daily.py` 的 `ext_benchmarks.etf_official` 改为按 `prev_share_date` 是否为前一交易日自动判定全口径并给出对应 `note`。
- 口径：北向圣诞休市（0亿，曲线保留至前一交易日）、两融 T+1=12-24、ETF 官方与自建汪汪队均为沪深 T 日全口径。
