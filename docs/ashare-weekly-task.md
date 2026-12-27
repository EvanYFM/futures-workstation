# A 股周报任务书（周更·替代日更）

> 2026-12-25 起：**日更仪表盘调度暂停**（可随时恢复，见 §5），改由本任务每周六 09:00 产出**上一完整交易周**的 A 股周报。
> 补充（2026-12-27）：用户要求补发的 **12-25 日报**已用日更全量链生成并上线（`a-share/data/snapshots/20261225.json`），为最后一期日度快照；日更调度维持 PAUSED。2026-W52 周报已于 12-26 发布；下一期周报为 **2026-W53**（覆盖 2026-12-28~12-31 四个交易日，1 月 1 日元旦休市），由周更任务于 **2027-01-02（周六）09:00** 自动执行。
> 目录：`C:\Users\29266\WorkBuddy\已有网站优化\a-share-weekly\`；脚本镜像：本仓 [`a-share/pipeline/weekly/`](../a-share/pipeline/weekly/)；线上归档：[`a-share/weekly/`](https://evanyfm.github.io/futures-workstation/a-share/weekly/)。

## 1. 产出物

| 产物 | 路径 | 说明 |
|---|---|---|
| 周报 HTML | `out/A股周报_<YYYY-Www>.html` → 本仓 `a-share/weekly/<week>.html` | 自包含（纯 SVG/CSS），6 节：一周市场 / 行业周热力 / 资金与杠杆 / 情绪连板 / 近一年趋势归因（周度）/ 结论与下周观察 |
| 周度数据 | 本仓 `a-share/data/weekly/<week>.json` | 指数/成交/行业/涨跌停/两融/汪汪队/资金流原始汇总 |
| 周报索引 | 本仓 `a-share/data/weekly/index.json` + `a-share/weekly/index.html` | latest + 归档列表 |
| 归因库 | `a-share-weekly/attribution_weekly.json` | 制度期骨架（不改写）+ 周度滚动行（逐周追加） |

## 2. 时间轴（Asia/Shanghai）

| 时刻 | 动作 |
|---|---|
| **周六 09:00** | 启动；`collect_week.py`（默认取本周一至周五交易日） |
| 采集后 10 分钟内 | 读取 `data/weeks/<week>.json`，写入 `narrative`（verdict / conclusion 3-5 条 / nextWeek / attribution{title,who,evidence}） |
| 构建 | `build_week.py <week>`（更新归因库 + 渲染 HTML） |
| 发布 | `publish_week.py <week>` → 发布仓 `git fetch && reset` → add `a-share/weekly a-share/data/weekly` → commit → push → 线上 200 校验 |
| 交付 | 周报 HTML + 3-5 条结论 + 线上链接 |

为什么周六：本周最后交易日的两融为 T+1（次晨 8:30 发布）、行业/涨停数据周五傍晚才全；周五盘中 15:00 时点数据不全。

## 3. 数据与口径

| 项 | 源 | 口径 |
|---|---|---|
| 指数周涨跌 | 新浪指数日线（11 只） | 周末收盘 / 上周末收盘 − 1 |
| 成交额 | 沪深交易所每日概况（股票成交金额） | 周合计 / 日均 / 环比前周日均；与全A口径误差 <0.1%（12-11：17249 vs 17247 亿） |
| 申万31行业周涨跌 | 申万指数历史（`index_hist_sw`） | 周度收盘比 |
| 涨停/跌停 | 东财涨停/跌停池（逐日） | 周合计、最高连板、涨停行业分布 |
| 两融 | 东财 datacenter（T+1，含北交所） | 本周末值 − 上周末值 |
| 汪汪队 | 腾讯 ETF 份额（24 只汇金标签） | 周度份额差 × 周末收盘价；core=20 只；「疑似」表述；基线存 `data/wangwang_week.csv` |
| 大盘资金流 | 东财 push2his（`stock_market_fund_flow`，间歇可达，3 次重试） | 周度合计；失败标「未取」（不得用旧值替代） |

**红线**：缺失项标「未取」或「—」，禁止估算或以前周值冒充；周度归因行只写可从数据回溯的事实；跨资源一致（指数、成交、涨停家数为机器计数）。

## 4. 执行步骤

1. `python collect_week.py`（默认今日=周六所在周；也可 `collect_week.py YYYYMMDD` 指定周内任一交易日）。
2. 若 `industries` 长度 < 30 或 `limit.ztTotal` 为 0 → 数据未就绪，记下原因并重试一次；仍缺则标「部分数据未取」照常出报（不补估）。
3. 读周度 JSON，写 `narrative` 到 `data/weeks/<week>.json`（见 §2）。
4. `python build_week.py <week>` → 检查 `out/` 中 HTML 不含 `None`/`NaN`/未替换占位符。
5. `python publish_week.py <week>` → 发布仓 fetch/reset → `git add a-share/weekly a-share/data/weekly` → commit（`a-share(周报): <week> ...`）→ push。
6. 线上校验 `https://evanyfm.github.io/futures-workstation/a-share/data/weekly/index.json`（latest=本周）与 `a-share/weekly/<week>.html` 200。
7. 交付：周报 HTML + 3-5 条结论 + 归因库本周行（title/who）。

## 5. 与日更的关系（恢复方式）

- 日更仪表盘（`docs/ashare-daily-task.md` 所述链路 + WorkBuddy 定时「A股每日收盘仪表盘（工作日19:00·原四件套）」）**暂停调度**，脚本、快照、运行日志原样保留（`a-share-reports/`、`a-share/pipeline/`、`a-share/data/snapshots/` 共 52 期）。
- 恢复日更：把该 automation 状态从 PAUSED 改回 ACTIVE 即可；周报与日更**互不依赖**（周报数据自采，不读日更快照；仅在历史回补周时借用日更快照与份额库）。
- 当前周度归因库已回补 2026-W50、2026-W51（种子来自日更快照聚合），自 2026-W52 起逐周实时追加。
