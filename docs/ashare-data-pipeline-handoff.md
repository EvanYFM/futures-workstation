# A股仪表盘 · 数据获取全流程 Handoff

> **用途**：交付/协作/断点续跑的完整操作手册。面向任何接手此管线的 agent 或人类协作者。
> **维护**：WorkBuddy 本地工作区 `C:\Users\29266\WorkBuddy\已有网站优化\a-share-reports\`（原 `/home/z/my-project/reports/` 的恢复版）；**稳定脚本已镜像到本仓 [`a-share/pipeline/`](../a-share/pipeline/)**，供审计与复现
> **调度**：交易日 19:00 启动（Asia/Shanghai）；目标 20:30 前完成发布，21:30 为宽限上限
> **运行日志**：每次运行的阶段耗时、数据源状态、重试与降级记录写入 [`a-share/data/runs/`](../a-share/data/runs/)
> **线上**：https://evanyfm.github.io/futures-workstation/ （主站「A股仪表盘」标签页，iframe 嵌 `/a-share/` 子站）
> 最近重大变更：2026-12-14 脚本入库 + 结构化运行日志 + SLA 澄清（回应 W51 巡检 FW-003）；2026-12-11 原执行环境丢失后全量重建（见 §8 变更记录）

---

## 1. 产出物与目录结构

```
reports/                              # 主工作区（本地，不入公开仓；Windows 为 a-share-reports/）
├── RUNBOOK.md                        # 运行手册（本文档的本地完整版）
├── AGENTS.md                         # 现役执行清单（9步 + Windows 适配 + 口径纪律）
├── collect_data.py                   # 机器数据采集（12类源）
├── collect_participants.py           # 参与者序列采集（红利/2000/美债/汇率/两融）
├── collect_wangwang.py               # 汪汪队份额差分（依赖 data/participants/wangwang_shares.csv）
├── fetch_external_benchmarks.py      # 三站外部基准（涨跌停5年分位/期指贴水/ETF官方）
├── fetch_fund_flow_ak.py             # 资金流兜底（akshare 东财大盘资金流·替代 page_reader 链）
├── calc_<date>.py                    # 当日机械计算 → _calc.json
├── assemble_<date>.py                # 组装骨架 → _assembled_skeleton.json
├── assemble2_<date>.py               # 叙述层 → dashboard_data.json
├── patch_daily.py                    # 参数化补丁：ext_benchmarks 注入 + 结构断言（缺失必须=0）
├── build_dashboard.py                # 生成独立HTML(内联echarts, 自包含)
├── verify_daily.py                   # 交付门禁（deep_keys=0/无NaN/占位符残留=0），替代 verify.js
├── station_update.py                 # 快照站入库(a-share/data/snapshots/)
├── tools/publish_snapshot.py         # 发布（写快照+索引；git push 由 gh 凭据完成）
├── data/daily/<YYYYMMDD>/            # 当日原始数据+快照
├── data/participants/participant_series.json  # 参与者时序(滚动90日)
└── data/runs/<YYYYMMDD>.json         # 结构化运行日志（阶段耗时/源状态/重试/降级/SLA）
```

**仓库镜像**：上述稳定脚本已复制到本仓 [`a-share/pipeline/`](../a-share/pipeline/)（含 `dashboard_template.html` 与 12-11 四件套样本），供审计者在不接触生产工作区的情况下复核逻辑与口径；`a-share/data/runs/` 为公开运行日志。日更脚本 `calc/assemble/assemble2` 因每日重写叙事，仓库内仅保留最近样本。

## 2. 流程总览（10 步）

| # | 步骤 | 命令 | 要点 |
|---|------|------|------|
| 1 | 交易日判断 | `ak.stock_zh_index_spot_sina()` 昨收 vs 前日快照 | 休市→静默退出不发送 |
| 2 | 机器采集 | `collect_data.py <date>` | 后台跑并落日志（Windows 用 `run_in_background`，Linux 用 nohup） |
| 3 | 参与者采集 | `collect_participants.py <date>` | stdout 摘要 JSON，null 须排查 |
| 4 | web 补源 | web_search（数据宝/北向/收评） | 证券时报资金表(18:30后)/东财北向/当日收评 |
| 5 | 机械计算 | `calc_<date>.py` | 前日脚本为模板，核对降级路径 |
| 6 | 快照组装 | `assemble_<date>.py` + `assemble2_<date>.py` | **deep_keys 对比前日快照防漏字段** |
| 7 | 补丁与构建 | `patch_daily.py <date>` + `build_dashboard.py <date>` | ext_benchmarks 注入；结构断言=0 才继续 |
| 8 | 交付门禁 | `verify_daily.py <date> --html` | **必须 PASS**：deep_keys=0 / 无 NaN / 占位符残留=0（不做视觉验收） |
| 9 | 入库与部署 | `station_update.py` → `tools/publish_snapshot.py` → git | **push 前 `git fetch && reset --hard origin/main`**；gh 凭据推送 |
| 10 | 运行日志 | `tools/write_run.py <date> --stage … --finish` | 阶段耗时/源状态/重试/降级 → `a-share/data/runs/` |

最后 `send_file` 发独立 HTML + 3-5 条核心结论（资金主线/行业轮动/风格/情绪/参与者动向）+ 线上地址。

## 3. 机器数据源清单（collect_data.py 输出）

| 文件 | 源(akshare) | 用途 | 降级路径 |
|------|-------------|------|----------|
| index_spot_sina.csv | 新浪指数快照 | 三大指数高低收 | 腾讯行情 |
| sw_industry.csv | 申万31行业 | 行业涨跌 | THS行业 |
| sw_style.csv | 申万风格指数 | 低PB/高PE等 | — |
| ths_flow_d1/d3/d5.csv | THS行业资金流 | 行业净额(备用) | 东财datacenter |
| a_spot_tx.csv | 腾讯全A快照 | 成交/涨跌家数/主力净额交叉 | 东财 |
| zt_pool / dt_pool.csv | 东财涨跌停池 | 情绪模块(连板/炸板) | THS |
| margin_em.json | 东财两融 | 融资余额(两融T+1) | margin_sse.csv沪市T+0 |
| margin_sse.csv | 上交所两融 | 沪市拆分 | — |
| etf_sina.csv | 新浪ETF | 宽基ETF占比(政府托底监测) | — |
| sw_hist_31.json | 申万31行业历史 | 行业热力6日 | 逐行业index_hist_sw |
| sw_A_hist.csv | 申万A指801003 | 成交额分位(60日) | — |
| hist_<index>.csv ×10 | 指数历史 | 宽基结构 | — |
| kp_data.js | kp-research.cn | 中信五风格 | **陈旧→申万风格代理**(见§5) |
| concept_hist.json | THS概念历史 | 概念热力(已不渲染) | — |
| fund_flow_em.json | 东财push2delay | 主力/大小单拆分 | **东财网页版**(见§5) |

## 4. Web 补源（agent 搜索任务）

1. **证券时报《X月X日主力资金流向日报》**（stcn.com，数据宝，发布 18-20 点）：
   31行业资金表 + 主力净额 + 个股前五 + 创业板/科创板/沪深300拆分。**当前主力口径首选**（东财 API 封禁期）。
2. **东财《X月X日北向资金最新动向》**（发布约 18-19 点）：成交额 + 占两市比 + 沪深股通前十大成交股。
   备用：东财 datacenter `RPT_MUTUAL_DEAL_HISTORY`（MUTUAL_TYPE=005，DEAL_AMT 单位百万）——此域名未被封。
3. **当日收评**（北京日报/中新经纬等）：涨跌家数叙事 + 板块动向 + 龙虎榜事件。

## 5. 降级与口径矩阵（2026-10-17 现状）

| 数据 | 正常源 | 当前状态 | 降级方案 |
|------|--------|----------|----------|
| 主力净额 | 东财 push2delay | **对本机间歇可达（WAF tarpit，10 分钟内可一成一败）** | ①数据宝文章口径（主力，首选）②`fetch_fund_flow_ak.py`：akshare `stock_market_fund_flow`（东财 datacenter 同源·今日五档+12日序列，3 次重试）③腾讯个股汇总兜底（写 `degraded=true`）·page_reader 版 `fetch_fund_flow_web.py` 仅留档不再执行 |
| 大小单拆分 | 东财 push2his daykline | 同上 403 | `fetch_fund_flow_web.py` → fund_flow_web.json（117日历史+当日分布，与东财App同源） |
| 五风格当日点 | kp_data.js | 更新时间不定（常晚于19点） | 申万风格代理：金融→银行 / 稳定→低PB / 消费→食品饮料 / 周期→中PE / 成长→高PE，**次日复核官方值** |
| THS 接口 | 同花顺 | 偶发挂起（连接死等） | 子进程隔离重试（见 §6） |
| 北向净买额 | — | 2024-08 起停止披露 | 只有成交额+占比，报告须标注 |

**双口径标注规范**：main 用数据宝口径时，super/big 用东财网页口径——两口径存在差异（如 10-16：数据宝 -2.91亿 vs 东财 -60.88亿），note 字段必须写明每个字段的口径来源。

## 6. 已知工程坑（重要！）

1. **akshare 网络挂起**：东财/THS 接口会让 requests 卡死在已死连接的 select 上，SIGALRM 会被 akshare 内部重试吞掉。**解法**：`multiprocessing.Process` 子进程隔离 + `p.join(timeout)` + terminate（参考 `collect_data_resume2.py` 模式）。长采集命令一律 `setsid nohup ... & disown` 后台跑，`tail` 日志轮询。
2. **执行环境时钟错位**：容器 btime 与 ps etime 不同步，排障以 `date` + 文件 mtime 为准。
3. **GitHub Pages 流停滞**（2026-10-15 已修复）：fetch 默认无超时，主站/a-share 子站已加 20s 超时+2次重试。
4. **git 推送**：token 内嵌 remote URL（extraHeader 认证已失效）；push 前必须 `git pull --rebase origin main`（远端有用户本地工作流并行提交）。
5. **会话 504 中断**：长任务后台化 + 日志文件回读，用户以「继续」恢复，无状态损失。
6. **sw_hist_31 偶有日洞**（如缺 10-15）：行业热力计算时若 hist 已含当日，需用 spot(昨收=前收) 覆盖当日列，否则末列为跨2日涨幅（2026-10-16 已修）。**存量 bug 警示：2026-10-15 及更早的「5日热力」模块 dates 实为9月末+当日拼凑，历史数据使用时注意**。
7. **Windows 无 `multiprocessing.fork`**：原 7b 的资金流子进程隔离写法在 Windows 直接抛错；改走 7c（akshare）后绕过，`collect_data.py` 中原 7b 段保留但不再作为路径。
8. **page_reader 未部署**：`fetch_fund_flow_web.py` 依赖该渲染器，Windows 环境不安装，仅作历史留档。
9. **东财接口间歇可达**：`push2his` / `push2.eastmoney.com` 会在一小时内多次成功/失败交替（本机实测），任何依赖都必须「重试≤3 + 显式标注降级」，不得把单次成功当作稳定能力。

## 7. 快照契约要点（deep_keys 校验）

必含字段：`date / date_display / generated_at / meta_chips[4] / indices[].{high,low} / narrative{overview,heat,roll,indflow,style,style5,north,concept,emotion,calls,participants} / north / calls{cards[3-4].{tag,cls,t,b,e},sig,participant_impact} / participants{cards[6],chart,external,attribution,conclusion(纯字符串)} / broad_range / calls.cards[].cls ∈ {overweight,watch,underweight}`

- 概念模块字段照常生成但不渲染（2026-10-14 起移除，deep_keys 对比时保留）
- `limit_pool.zt_industry_top.*` 为动态键（当日涨停行业），deep_keys 差异属正常
- 参与者状态判定规则：红利60日超额>5%=保险主导；成长60日<-10%且集中=公募瓦解；US10Y20日>+20bp=外资承压；成交分位<30%=量化受抑；大跌日宽基ETF占比>3%=政府疑似托底；融资20日<-2%=杠杆退潮

## 8. 验收清单（每次全过才算完成）

- [ ] `verify_daily.py <date> --html` = PASS（deep_keys 结构性缺失 0 / 数据层无 NaN / HTML 占位符残留 0）
- [ ] `a-share/data/runs/<date>.json` 已写入：阶段耗时、各源状态与重试次数、降级项、发布 commit 与线上核验时间
- [ ] 线上 meta `dates[0]` = 当日, `snapshots/<date>.json` HTTP 200 且 JSON 内 date 一致
- [ ] 判定修正（若有）显式记录：当日判定保留 + T+1 补记单列
- [ ] 不做事后删除不利条件；不以旧值冒充当日（未重建模块标「本期未更新」）

## 9. 变更记录（可审计）

| 日期 | 变更 | 影响面 |
|---|---|---|
| 2026-10-16 | 大小单降级源改为东财网页版 | 资金流口径 |
| 2026-12-11 | **原执行环境丢失，首期以 tushare+东财池+iFinD 临时重建**（19:27 上线，缺 ext_benchmarks/汪汪队/北向；概念矩阵、THS 连续性、五风格为继承值）。12-13 09:10 用恢复的原四件套全量替换，commit `ba4874d`；中间态持续约 37h41m，逐阶段记录见 [`a-share/data/runs/20261211.json`](../a-share/data/runs/20261211.json) | 当日快照完整性 |
| 2026-12-13 | 资金流改走 akshare（`fetch_fund_flow_ak.py` + collect_data 7c 兜底 + 腾讯口径二次兜底）；`patch_daily.py` 参数化；`verify_daily.py` 替代 `verify.js`（不做视觉验收） | 采集降级链 / 发布门禁 |
| 2026-12-14 | 稳定脚本镜像入仓 `a-share/pipeline/`；新增 `tools/write_run.py` 与 `a-share/data/runs/`；任务书澄清「19:00=启动、20:30=目标、21:30=宽限」 | 可审计性 / SLA 语义 |
- [ ] participants summary 无 null
- [ ] fund_flow super/big 非 null（若 null 走 §5 降级并标注口径）
