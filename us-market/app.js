/* 美股与美债仪表盘 SPA 渲染器 · 与 a-share 子站同架构
   数据: data/dashboard-meta.json 索引 + data/snapshots/<date>.json 按日懒加载
   配色纪律: 红涨绿跌（与全站一致），--up=朱红 / --down=青绿 */
const fmt = (x, d = 2) => (x == null ? '—' : Number(x).toFixed(d));
const sgn = x => x > 0 ? '+' : '';
const cls = x => x > 0 ? 'up' : (x < 0 ? 'down' : 'flat');
const $ = id => document.getElementById(id);

/* ── 日/夜主题动态调色板（与 a-share 同源） ── */
const TH = () => document.documentElement.dataset.theme === 'dark' ? {
  ink:'#e8e5da', text:'#b0ada3', sub:'#8a877d',
  up:'#e2726b', down:'#3fa795', accent:'#6cb2f5', gold:'#b3a78f',
  line:'rgba(232,229,218,.18)', split:'rgba(232,229,218,.08)',
  tipbg:'#23231f', tiptext:'#f0ede4',
  hm:['#3f5a54','#2e2e2b','#7a4a45']
} : {
  ink:'#37352f', text:'#787774', sub:'#9b9a97',
  up:'#d44c47', down:'#0f7b6c', accent:'#2383e2', gold:'#9a8f7d',
  line:'rgba(55,53,47,0.16)', split:'rgba(55,53,47,0.07)',
  tipbg:'#37352f', tiptext:'#fff',
  hm:['#6fa79e','#e9e8e4','#d99692']
};
let AX, TIP;
function refreshPalette() {
  const t = TH();
  AX = { axisLine:{lineStyle:{color:t.line}}, axisTick:{show:false},
    axisLabel:{color:t.text,fontSize:11}, splitLine:{lineStyle:{color:t.split}} };
  TIP = { backgroundColor:t.tipbg, borderWidth:0, textStyle:{color:t.tiptext,fontSize:12},
    confine:true, extraCssText:'box-shadow:0 4px 14px rgba(0,0,0,.25);border-radius:5px;' };
}
let LAST = null;
function applyTheme(theme, persist) {
  document.documentElement.setAttribute('data-theme', theme);
  const btn = $('themeBtn');
  if (btn) btn.textContent = theme === 'dark' ? '☀️ 日间' : '🌙 夜间';
  if (persist) { try { localStorage.setItem('usmarket.theme', theme); } catch (e) {} }
  refreshPalette();
  if (LAST) renderAll(LAST);
}

let charts = [];
function makeChart(id) {
  const el = $(id);
  if (!el || typeof echarts === 'undefined') return null;
  const c = echarts.init(el);
  charts.push(c);
  return c;
}
addEventListener('resize', () => charts.forEach(c => c.resize()));

/* ── 迷你走势（内联 SVG 折线，不占 echarts 实例） ── */
function sparkline(arr, w = 120, h = 30) {
  if (!arr || arr.length < 2) return '';
  const t = TH();
  const min = Math.min(...arr), max = Math.max(...arr);
  const span = (max - min) || 1;
  const pts = arr.map((v, i) =>
    `${(i / (arr.length - 1) * w).toFixed(1)},${(h - 2 - (v - min) / span * (h - 4)).toFixed(1)}`).join(' ');
  const color = arr[arr.length - 1] >= arr[0] ? t.up : t.down;
  return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">
    <polyline points="${pts}" fill="none" stroke="${color}" stroke-width="1.5"/></svg>`;
}

/* ── 风险偏好状态 → 徽标 ── */
function stateChip(d, invert = false) {  // d>0 偏进攻(红/涨)，d<0 偏防守(绿/跌)；invert 用于反向指标（USD/CNY）
  if (d == null) return '<span class="state-chip mid">—</span>';
  if (invert) d = -d;
  if (d >= 0.3) return '<span class="state-chip on">risk-on</span>';
  if (d <= -0.3) return '<span class="state-chip off">risk-off</span>';
  return '<span class="state-chip mid">neutral</span>';
}

/* ── 热力格 ── */
function heatColor(p) {
  if (p == null) return 'background:var(--softbg);color:var(--ink3)';
  const t = TH();
  const a = 0.12 + 0.68 * Math.min(Math.abs(p) / 3, 1);
  return p > 0
    ? `background:rgba(212,76,71,${a.toFixed(2)});color:${document.documentElement.dataset.theme === 'dark' ? '#f0ede4' : (a > 0.45 ? '#fff' : t.ink)}`
    : p < 0
      ? `background:rgba(15,123,108,${a.toFixed(2)});color:${document.documentElement.dataset.theme === 'dark' ? '#f0ede4' : (a > 0.45 ? '#fff' : t.ink)}`
      : 'background:var(--softbg);color:var(--ink2)';
}

/* ══════════ ④ 美元流动性与风险偏好 ══════════ */
function renderLiquidity(L, t, structure, etfRatios) {
  const hideIds = ['fund-cards', 'ch-netliq', 'netliq-note', 'risk-cards', 'xasset-cards', 'ch-styles', 'credit-cards'];
  const secH3 = document.getElementById('liq-desc').closest('section').querySelectorAll('h3.blk');
  if (!L) {
    hideIds.forEach(id => { const el = $(id); if (el) el.style.display = 'none'; });
    secH3.forEach(h => { h.style.display = 'none'; });
    $('liq-desc').innerHTML = '该快照为旧版结构，不含流动性模块（20261022 起启用）。';
    const v = $('liq-verdict');
    if (v) { v.style.display = ''; v.innerHTML = '<div class="sb-t">本快照无流动性数据</div><div class="sb-b">切换至 20261022 或更新日期查看资金价格、净流动性与风险偏好温度计。</div>'; }
    return;
  }
  hideIds.forEach(id => { const el = $(id); if (el) el.style.display = ''; });
  secH3.forEach(h => { h.style.display = ''; });
  const f = L.funding || {};
  const bp = x => x == null ? '—' : `${sgn(x)}${x.toFixed(1)}bp`;
  $('fund-cards').innerHTML = [
    { k: 'SOFR（有担保隔夜融资）', v: f.sofr?.value, s: f.sofr?.date || '—', extra: `20日 ${bp(f.sofr?.chg20_bp)}`, cls: '' },
    { k: 'SOFR − IORB（融资压力）', v: f.sofr_iorb_bp, unit: 'bp',
      s: f.sofr_iorb_bp == null
        ? (f.sofr_iorb_basis?.same_day === false ? 'SOFR/IORB 不同日，不作差' : '—')
        : (f.sofr_iorb_bp > 5 ? '转正走阔 → 准备金偏紧' : '为负/贴近零 → 融资宽松'),
      extra: f.sofr_iorb_basis?.same_day === false
        ? `${f.sofr_iorb_basis?.a_date || '—'} / ${f.sofr_iorb_basis?.b_date || '—'}`
        : '', cls: f.sofr_iorb_bp == null ? '' : cls(f.sofr_iorb_bp) },
    { k: 'EFFR（无担保隔夜）', v: f.effr?.value, s: f.effr?.date || '—', extra: '', cls: '' },
    { k: 'IORB（准备金利率）', v: f.iorb?.value, s: f.iorb?.date || '—', extra: '政策利率走廊上沿', cls: '' },
  ].map(c => `<div class="card"><div class="k"><span>${c.k}</span></div>
      <div class="v num ${c.cls}">${c.v == null ? '—' : (c.unit ? c.v.toFixed(1) + c.unit : c.v.toFixed(2) + '%')}</div>
      <div class="s">${c.s}${c.extra ? ' · ' + c.extra : ''}</div></div>`).join('');

  const b = L.balances;
  const liqChart = makeChart('ch-netliq');
  if (b && liqChart && b.net_liquidity_hist?.length) {
    const hist = b.net_liquidity_hist;
    liqChart.setOption({
      tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => '$' + Number(v).toFixed(0) + 'B' },
      grid: { left: 56, right: 20, top: 24, bottom: 24 },
      xAxis: { type: 'category', data: hist.map(p => p[0]), ...AX },
      yAxis: { type: 'value', scale: true, ...AX },
      series: [{ type: 'line', data: hist.map(p => p[1]), showSymbol: false,
        lineStyle: { color: t.accent, width: 1.8 }, areaStyle: { color: t.accent, opacity: 0.07 },
        markLine: { silent: true, symbol: 'none', label: { show: false },
          lineStyle: { color: t.split, type: 'dashed' },
          data: [{ type: 'average' }] } }]
    });
    $('liq-desc').innerHTML =
      `净流动性 <b>$${(b.net_liquidity_bn / 1000).toFixed(2)} 万亿</b>` +
      (b.net_liquidity_pctile != null ? ` · <b>历史分位 ${b.net_liquidity_pctile}%</b>` : '') +
      `（联储总资产 $${(b.walcl.value_bn / 1000).toFixed(2)}T − TGA $${(b.tga ? b.tga.value_bn / 1000 : 0).toFixed(2)}T − RRP $${b.rrp ? b.rrp.value_bn : 0}B）。` +
      `四层观察：资金价格 → 数量 → 信用与波动 → 风险偏好。`;
    const dn = b.dates || {};
    const pn = b.pctile_window || {};
    $('netliq-note').innerHTML =
      `时点：WALCL ${dn.walcl || '—'} · TGA ${dn.tga || '—'} · RRP ${dn.rrp || '—'} · 准备金 ${dn.reserves || '—'}` +
      (b.reserves_ratio_pct != null
        ? ` · 准备金占银行总资产 <b>${b.reserves_ratio_pct}%</b>（历史分位 ${b.reserves_ratio_pctile}%）` : '') +
      (b.note ? ` · ${b.note}` : '') +
      (b.pctile_note
        ? `<br>${b.pctile_note}` +
          (pn.net_liquidity ? ` · 净流动性 ${pn.net_liquidity}` : '') +
          (pn.reserves_ratio ? ` · 准备金占比 ${pn.reserves_ratio}` : '')
        : '');
    const ol = b.outlook || {};
    if ((ol.paths || []).length) {
      const range = p => `$${(p.low_bn / 1000).toFixed(2)}–${(p.high_bn / 1000).toFixed(2)} 万亿` +
        `（分位 ${p.pctile_low}%–${p.pctile_high}%）`;
      const au = ol.auction;
      $('netliq-note').innerHTML +=
        `<br><b>前瞻（机械外推，非预测）</b>：` +
        ol.paths.map(p => `${p.weeks} 周后 ${range(p)}`).join(' · ') +
        (au ? ` · 未来 14 天国债拍卖 ${au.count} 笔${au.amount_bn ? `、毛额 $${au.amount_bn}B` : ''}` : '') +
        `<span style="color:var(--ink3)"> · ${ol.note || ''}</span>`;
    }
  }

  /* 信用分层时间线：CCC−BB 从哪个月起变成单边上行 */
  const cch = makeChart('ch-cctier');
  const ti = (L.credit || {}).tiers;   // 不用 c：同作用域内的 const c 在下方声明，先引用会 TDZ 报错
  if (cch && ti && ti.hist?.length) {
    const h = ti.hist;
    const vals = h.map(p => p[1]);
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const loIdx = vals.indexOf(lo), lastIdx = vals.length - 1;
    cch.setOption({
      tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => Number(v).toFixed(0) + 'bp' },
      grid: { left: 58, right: 24, top: 30, bottom: 24 },
      xAxis: { type: 'category', data: h.map(p => p[0]), ...AX },
      yAxis: { type: 'value', scale: true, ...AX },
      series: [{ type: 'line', data: vals, showSymbol: false,
        lineStyle: { color: t.up, width: 1.8 }, areaStyle: { color: t.up, opacity: 0.06 },
        markPoint: { symbolSize: 40, label: { fontSize: 10, color: '#fff', formatter: p => p.value },
          data: [
            { name: '低点', coord: [h[loIdx][0], lo], value: lo, itemStyle: { color: t.down } },
            { name: '当前', coord: [h[lastIdx][0], vals[lastIdx]], value: vals[lastIdx], itemStyle: { color: t.up } },
          ] },
        markLine: { silent: true, symbol: 'none', label: { show: false },
          lineStyle: { color: t.split, type: 'dashed' }, data: [{ type: 'average' }] } }]
    });
    const cur = vals[lastIdx], rise = cur - lo;
    if ($('cctier-note')) {
      $('cctier-note').innerHTML =
        `当前 <b>${cur}bp</b>（3年 ${ti.ccc_bb_pctile} 分位）· 5 日 ${ti.ccc_bb_5d > 0 ? '+' : ''}${ti.ccc_bb_5d}bp` +
        ` · 区间 ${lo}–${hi}bp · 低点 ${lo}bp（${h[loIdx][0].slice(0, 7)}），自低点 <b>+${rise}bp</b>` +
        ` · 数据 ${ti.date}，窗口 ${ti.window || ''}。走阔=低质量内部恶化，需与 HY 整体水平一起看：` +
        `整体温和而分层走阔，说明压力集中在尾部。`;
    }
  }

  /* AI 融资链（2026-12-09）：四个读数并列，③/④ 只做二元标注 */
  const af = L.ai_funding;
  if (af && $('ai-funding')) {
    const st = af.stage || {};
    const badge = st.d
      ? (st.c ? '④ 已启动 · ③ 已到' : '④ 已启动 · ③ 未到')
      : (st.c ? '③ 已到 · ④ 未启动' : '③ 未到 · ④ 未启动');
    const rows = (etfRatios && etfRatios.rows) || [];
    const lqd = rows.find(x => x.key === 'lqd_ief');
    const lqdTxt = (lqd && lqd.d20 != null)
      ? `LQD/IEF 20日 <b class="${cls(lqd.d20)}">${fmt(lqd.d20, 2)}%</b>`
      : 'LQD/IEF —';
    $('ai-funding').innerHTML = `
      <div class="af">
        <div class="af-h"><span class="af-t">AI 融资链</span><span class="af-b">${badge}</span></div>
        <div class="af-v">CP 利差 <b class="${cls(af.cp_spread_bp)}">${sgn(af.cp_spread_bp)}${fmt(af.cp_spread_bp, 0)}bp</b>（20日 ${sgn(af.cp_spread_d20)}${fmt(af.cp_spread_d20, 0)}bp）· ${lqdTxt} · BKLN 距 MA200 <b class="${cls(af.bkln_vs_ma200)}">${sgn(af.bkln_vs_ma200)}${fmt(af.bkln_vs_ma200, 2)}%</b> · CRWV 60日 <b class="${cls(af.crwv_d60)}">${fmt(af.crwv_d60, 1)}%</b></div>
        <div class="af-n">判据：${af.rule}${af.note ? ' · ' + af.note : ''}</div>
      </div>`;
  }

  const ratios = L.ratios || [];
  $('risk-cards').innerHTML = ratios.map(r => `
    <div class="card">
      <div class="k"><span>${r.name}</span>${stateChip(r.d5)}</div>
      <div class="v num ${cls(r.d5)}">${sgn(r.d5)}${fmt(r.d5)}%</div>
      <div class="s num">5日 · 20日 ${sgn(r.d20)}${fmt(r.d20)}%</div>
      ${sparkline(r.spark)}
      <div class="mini">${r.meaning}</div>
    </div>`).join('');

  /* 跨资产确认：铜金比 / USD/JPY / USDCNY */
  $('xasset-cards').innerHTML = (L.cross_asset || []).map(c => `
    <div class="card">
      <div class="k"><span>${c.name}</span>${stateChip(c.d20, !!c.invert)}</div>
      <div class="v num ${cls(c.d5)}">${fmt(c.value, c.dp ?? 2)}</div>
      <div class="s num">5日 ${sgn(c.d5)}${fmt(c.d5)}% · 20日 ${sgn(c.d20)}${fmt(c.d20)}%</div>
      ${sparkline(c.spark)}
      <div class="mini">${c.meaning}</div>
    </div>`).join('');

  const styles = L.styles || [];
  const styleChart = makeChart('ch-styles');
  if (styleChart) {
    styleChart.setOption({
      tooltip: { ...TIP },
      legend: { textStyle: { color: t.text }, top: 0 },
      grid: { left: 60, right: 20, top: 30, bottom: 24 },
      xAxis: { type: 'category', data: styles.map(s => s.name.split('（')[0]), ...AX },
      yAxis: { type: 'value', name: '%', ...AX },
      series: [
        { name: '近5日', type: 'bar', barMaxWidth: 34, color: t.ink,
          data: styles.map(s => ({ value: s.d5, itemStyle: { color: (s.d5 ?? 0) >= 0 ? t.up : t.down } })) },
        { name: '近20日', type: 'bar', barMaxWidth: 34, color: t.sub,
          data: styles.map(s => ({ value: s.d20, itemStyle: { color: (s.d20 ?? 0) >= 0 ? 'rgba(212,76,71,.40)' : 'rgba(15,123,108,.40)' } })) }
      ]
    });
  }

  const rot = L.rotation || {};
  const st = rot.state;
  const regimeCode = structure?.regime?.code;
  const verdictText = st === 'risk-off'
    ? (regimeCode === 'structural-deai'
        ? '结构性收缩：去 AI 敞口，而非全面避险'
        : regimeCode === 'mixed-pullback'
          ? '风格偏防守，但当日结构出现分化'
          : '风险偏好收缩：资金撤离成长/科技，转向防御与必需消费')
    : st === 'risk-on'
      ? (regimeCode === 'narrow-rally' ? '窄幅抱团：指数上涨由少数权重股拉动' : '风险偏好扩张：成长/科技占优，防御落后')
      : '风格中性：成长与防御差距不显著';
  const regimeRef = {
    'structural-deai': '指数跌但等权涨——抛压集中在权重/AI 链，不等于全市场避险。',
    'mixed-pullback': '指数与等权同跌，但 AI 链或 ≥3 个板块逆势——属分化回落，不是全市场同向失血。',
    'broad-riskoff': '指数与等权同跌且逆势板块稀少——接近全市场抛售。',
    'broad-riskon': '指数与等权同涨——上涨扩散。',
    'narrow-rally': '指数涨但等权落后——少数权重股拉动。',
  }[regimeCode];
  $('liq-verdict').innerHTML =
    `<div class="sb-t">${st === 'risk-off' ? '▼' : st === 'risk-on' ? '▲' : '•'} ${verdictText}</div>
     <div class="sb-b">成长 − 防御：近5日 <b>${sgn(rot.growth_minus_defensive_5d)}${fmt(rot.growth_minus_defensive_5d)}pp</b> ·
     近20日 <b>${sgn(rot.growth_minus_defensive_20d)}${fmt(rot.growth_minus_defensive_20d)}pp</b>（pp 为百分点差，负值=防御跑赢）。
     配合 <b>科技/必需消费比值</b>近5日 ${sgn(ratios.find(r => r.key === 'tech_defensive')?.d5)}${fmt(ratios.find(r => r.key === 'tech_defensive')?.d5)}%、
     <b>等权/市值权</b> ${sgn(ratios.find(r => r.key === 'breadth')?.d5)}${fmt(ratios.find(r => r.key === 'breadth')?.d5)}% 交叉验证资金去向。` +
    (structure?.regime ? `<br><span style="color:var(--ink3)">结构判别（见⑤）：<b style="color:var(--ink2)">${structure.regime.label}</b>——${regimeRef || structure.regime.desc || ''}</span>` : '') +
    `</div>`;

  const v = L.vol || {}, c = L.credit || {}, pc = v.put_call || {};
  const cec = L.credit_equity_compare || {};
  const cecLine = (cec.windows || []).map(w =>
    `${w.n}日 <b class="${cls(w.hy_bp)}">${bp(w.hy_bp)}</b> / SPX <b class="${cls(w.spx_pct)}">${sgn(w.spx_pct)}${fmt(w.spx_pct)}%</b>${w.same_dates ? '' : '（日期不同）'}`
  ).join(' · ');
  $('credit-cards').innerHTML = `
    <div class="card"><div class="k"><span>高收益债利差 HY OAS</span></div>
      <div class="v num">${fmt(c.hy_oas)}%</div>
      <div class="s">${c.date || '—'} · 20日 ${bp(c.hy_oas_chg20)}（走阔=信用风险上升）</div>
      ${cecLine ? `<div class="s" style="color:var(--ink3)">同窗口对照：${cecLine}</div>` : ''}
      ${c.tiers ? `<div class="s" style="color:var(--ink3)">分层：BBB−AA <b class="${cls(c.tiers.bbb_aa_5d)}">${c.tiers.bbb_aa_bp}bp</b>（3年 ${c.tiers.bbb_aa_pctile} 分位）· CCC−BB <b class="${cls(c.tiers.ccc_bb_5d)}">${c.tiers.ccc_bb_bp}bp</b>（3年 ${c.tiers.ccc_bb_pctile} 分位）</div>` : ''}</div>
    <div class="card"><div class="k"><span>MOVE（债市隐含波动）</span></div>
      <div class="v num">${fmt(v.move, 1)}</div>
      <div class="s">${v.move != null && v.move > 120 ? '高波动区间' : '常态区间'} · 利率市场的"VIX"</div></div>
    <div class="card"><div class="k"><span>波动率期限结构（9D / 30D / 3M）</span></div>
      <div class="v num ${v.term == null ? '' : cls(v.term)}">${v.term == null ? '—' : sgn(v.term) + fmt(v.term)}</div>
      <div class="s">9D ${fmt(v.vix9d)} · 30D ${fmt(v.vix)} · 3M ${fmt(v.vix3m)}${v.vix9d_term != null ? ` · 9D−30D <b class="${cls(v.vix9d_term)}">${sgn(v.vix9d_term)}${fmt(v.vix9d_term)}</b>` : ''}</div>
      <div class="s">${v.term == null ? (v.term_note || '日期不一致，不判断') : (v.term > 0 ? '30D 贵于 3M → 近端恐慌' : '30D 低于 3M → 短期平静')}${v.vix9d_term_note ? ` · ${v.vix9d_term_note}` : ''}</div></div>
    <div class="card"><div class="k"><span>SKEW（尾部风险定价）</span></div>
      <div class="v num">${fmt(v.skew, 1)}</div>
      <div class="s">${v.skew != null && v.skew > 145 ? '偏高 → 机构在买崩盘保护' : '常态区间'} · ${v.skew_date || '—'}</div></div>
    <div class="card"><div class="k"><span>VVIX（波动率的波动率）</span></div>
      <div class="v num">${fmt(v.vvix, 1)}</div>
      <div class="s">${v.vvix != null && v.vvix > 100 ? '高企 → 波动预期不稳定' : '常态区间'} · ${v.vvix_date || '—'}</div></div>
    <div class="card"><div class="k"><span>CBOE 全市场 Put/Call</span></div>
      <div class="v num">${fmt(pc.total, 2)}</div>
      <div class="s">指数 ${fmt(pc.index, 2)} / 股票 ${fmt(pc.equity, 2)} · 越高=看跌保护需求越强</div></div>`;
}

/* ══════════ ⑤ 结构判别与观察池 ══════════ */
const GROUP_NAMES = { breadth: '宽度与基准', defensive: '防御/红利', real_assets: '实物/抗通胀', ai_offense: 'AI/进攻' };
function renderStructure(S, t) {
  if (!S) {
    $('regime-box').innerHTML = '<div class="sb-t">该快照无结构判别数据</div><div class="sb-b">20261022 起的新快照才包含该模块。</div>';
    $('struct-cards').innerHTML = '<div class="card"><div class="v">—</div></div>';
    return;
  }
  const ix = S.index || {}, ai = S.ai_chain || {}, na = S.non_ai || {}, disp = S.dispersion || {}, rg = S.regime || {};
  const quad = [
    { code: 'structural-deai', t: '指数↓ / 等权↑', n: '结构性去AI' },
    { code: 'mixed-pullback', t: '指数↓ / 同跌但分化', n: '分化回落' },
    { code: 'broad-riskoff', t: '指数↓ / 同跌且普跌', n: '全面避险' },
    { code: 'broad-riskon', t: '指数↑ / 等权↑', n: '全面 risk-on' },
    { code: 'narrow-rally', t: '指数↑ / 等权落后', n: '窄幅抱团' },
  ];
  $('regime-box').innerHTML =
    `<div class="sb-t">当前结构：${rg.label || '—'}</div>
     <div class="sb-b">${rg.desc || ''} · 数据日期 ${S.as_of || '—'}</div>
     <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:10px">
       ${quad.map((q, i) => `<div style="font-size:11.5px;padding:6px 10px;border:1px solid ${q.code === rg.code ? 'var(--ink)' : 'var(--line)'};border-radius:4px;background:${q.code === rg.code ? 'var(--softbg)' : 'transparent'};color:${q.code === rg.code ? 'var(--ink)' : 'var(--ink3)'};${quad.length % 2 === 1 && i === quad.length - 1 ? 'grid-column:span 2;' : ''}">
         <b>${q.n}</b> · ${q.t}</div>`).join('')}
     </div>`;
  $('breadth-note').textContent = S.breadth_note || '';
  $('struct-cards').innerHTML = `
    <div class="card"><div class="k"><span>标普500（市值权）</span></div>
      <div class="v num ${cls(ix.spx_d1)}">${sgn(ix.spx_d1)}${fmt(ix.spx_d1)}%</div>
      <div class="s">SPY ${sgn(ix.spy_d1)}${fmt(ix.spy_d1)}%</div></div>
    <div class="card"><div class="k"><span>标普等权 RSP</span></div>
      <div class="v num ${cls(ix.rsp_d1)}">${sgn(ix.rsp_d1)}${fmt(ix.rsp_d1)}%</div>
      <div class="s">等权 − 市值权：<b class="${cls(ix.spread)}">${sgn(ix.spread)}${fmt(ix.spread)}pp</b>${ix.sector_up != null ? ` · 板块上涨 ${ix.sector_up}/${ix.sector_total}` : ''}</div></div>
    <div class="card"><div class="k"><span>AI 链等权篮子</span></div>
      <div class="v num ${cls(ai.basket_d1)}">${sgn(ai.basket_d1)}${fmt(ai.basket_d1)}%</div>
      <div class="s">相对标普 <b class="${cls(ai.vs_spx_d1)}">${sgn(ai.vs_spx_d1)}${fmt(ai.vs_spx_d1)}pp</b> · 非AI 8行业 ${sgn(na.basket_d1)}${fmt(na.basket_d1)}%</div>
      ${ai.vs_xlk_d1 != null ? `<div class="s" style="color:var(--ink3)">相对 XLK <b class="${cls(ai.vs_xlk_d1)}">${sgn(ai.vs_xlk_d1)}${fmt(ai.vs_xlk_d1)}pp</b> · 相对行业匹配 <b class="${cls(ai.vs_sector_matched_d1)}">${sgn(ai.vs_sector_matched_d1)}${fmt(ai.vs_sector_matched_d1)}pp</b>（剥离行业后的选股效应）</div>` : ''}</div>
    <div class="card"><div class="k"><span>离散度：z≥2 个股</span></div>
      <div class="v num">${disp.z2_count ?? '—'}<span style="font-size:13px;color:var(--ink3)"> / ${disp.universe ?? '—'}</span></div>
      <div class="s">横截面标准差 ${fmt(disp.cs_std)}% · 固定池 ${disp.pool_key || '—'}（${disp.universe ?? '—'}/${disp.pool_expected ?? '—'}）${(disp.pool_missing || []).length ? ` · 缺 ${disp.pool_missing.length} 只` : ''}</div></div>`;

  const groups = {};
  (S.watchlist || []).forEach(w => {
    if (!groups[w.group]) groups[w.group] = { name: w.group_name, d1s: [], tickers: [] };
    if (w.d1 != null) groups[w.group].d1s.push(w.d1);
    groups[w.group].tickers.push(w);
  });
  const order = ['breadth', 'defensive', 'real_assets', 'ai_offense'];
  const rows = order.filter(g => groups[g]);
  $('watch-table').innerHTML =
    '<tr><th>名称</th><th>代码</th><th>最新</th><th>1日</th><th>5日</th><th>20日</th><th>相对标普20日</th></tr>' +
    rows.map(g => {
      const grp = groups[g];
      return `<tr><td colspan="7" style="background:var(--softbg);color:var(--ink2);font-weight:600">${grp.name}
        <span style="font-weight:400;color:var(--ink3)">· 组内等权当日 ${sgn(avg(grp.d1s))}${fmt(avg(grp.d1s))}%</span></td></tr>` +
        grp.tickers.map(w => `<tr>
          <td>${w.name}</td><td style="color:var(--ink3)">${w.ticker}</td>
          <td class="num">${fmt(w.price)}</td>
          <td class="num ${cls(w.d1)}">${sgn(w.d1)}${fmt(w.d1)}%</td>
          <td class="num ${cls(w.d5)}">${sgn(w.d5)}${fmt(w.d5)}%</td>
          <td class="num ${cls(w.d20)}">${sgn(w.d20)}${fmt(w.d20)}%</td>
          <td class="num ${cls(w.rs20)}">${sgn(w.rs20)}${fmt(w.rs20)}pp</td></tr>`).join('');
    }).join('');

  const chart = makeChart('ch-groups');
  if (chart) {
    const vals = rows.map(g => avg(groups[g].d1s));
    chart.setOption({
      tooltip: { ...TIP, valueFormatter: v => v == null ? '—' : v + '%' },
      grid: { left: 50, right: 20, top: 16, bottom: 24 },
      xAxis: { type: 'category', data: rows.map(g => GROUP_NAMES[g] || g), ...AX },
      yAxis: { type: 'value', name: '%', ...AX },
      series: [{ type: 'bar', barMaxWidth: 40,
        data: vals.map(v => ({ value: v, itemStyle: { color: (v ?? 0) >= 0 ? t.up : t.down } })),
        label: { show: true, position: 'top', fontSize: 11, color: t.text,
                 formatter: p => p.value == null ? '—' : (p.value > 0 ? '+' : '') + p.value.toFixed(2) } }]
    });
  }
}

function avg(arr) {
  const xs = (arr || []).filter(x => x != null);
  return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null;
}

/* ══════════ ⑥ 真实广度 · 估值 · 事件 ══════════ */
let STOCK_VAL = null;  // data/stock-valuation.json（Wind 手工刷新，独立于日更快照）

function renderStockVal() {
  const el = $('stock-val-table');
  if (!el) return;
  if (!STOCK_VAL || !STOCK_VAL.items?.length) {
    el.innerHTML = '<tr><td style="color:var(--ink3)">暂无个股估值分位数据（Wind 手工刷新）</td></tr>';
    return;
  }
  const pctCls = p => p == null ? '' : (p >= 80 ? 'up' : p <= 20 ? 'down' : '');
  el.innerHTML =
    `<tr><th>标的</th><th>PE(TTM)</th><th>PE 5年分位</th><th>PB(LF)</th><th>PB 5年分位</th></tr>` +
    STOCK_VAL.items.map(x => `<tr>
      <td>${x.name} <span style="color:var(--ink3)">${x.ticker}</span></td>
      <td class="num">${fmt(x.pe)}</td>
      <td class="num ${pctCls(x.pe_pct5y)}">${fmt(x.pe_pct5y, 0)}%</td>
      <td class="num">${fmt(x.pb)}</td>
      <td class="num ${pctCls(x.pb_pct5y)}">${fmt(x.pb_pct5y, 0)}%</td></tr>`).join('') +
    `<tr><td colspan="5" style="color:var(--ink3);text-align:left">${STOCK_VAL.source} · 截至 ${STOCK_VAL.as_of} · ${STOCK_VAL.note}</td></tr>`;
}

/* ══════════ ⑩ 冲击诊断 ══════════ */
function renderShock(S) {
  const el = $('shock-block');
  if (!el) return;
  if (!S || !S.items) { el.innerHTML = ''; return; }
  const groupName = { recession: '衰退交易', panic: '恐慌/流动性', structural: '结构性去AI' };
  const statusMark = { triggered: '●', near: '◐', ok: '○' };
  const dot = st => `<span class="shk ${st}">${statusMark[st]}</span>`;
  const sc = S.scores || {}, tt = S.totals || {}, ev = S.evidence || {};
  const chip = (k) => {
    if (k === 'structural') {
      // 2026-11-20：结构性只计直接证据（满分 2），背景条件不计分——不再显示成 2/4
      const d = ev.direct ?? 0, c = ev.context ?? 0;
      const cls = d === 2 ? 'up' : d === 1 ? 'flat' : 'down';
      return `<span class="shk-chip"><b class="${cls}">结构性 直接 ${d}/2 · 背景 ${c}/2</b></span>`;
    }
    const s = sc[k] || 0, t = tt[k] || 1, ratio = s / t;
    const c = ratio >= 0.6 ? 'up' : ratio >= 0.4 ? 'flat' : 'down';
    return `<span class="shk-chip"><b class="${c}">${groupName[k]} ${s}/${t}</b></span>`;
  };
  const rank = { triggered: 0, near: 1, ok: 2 };
  const items = [...S.items].sort((a, b) =>
    (rank[a.status] - rank[b.status]) ||
    (Object.keys(groupName).indexOf(a.group) - Object.keys(groupName).indexOf(b.group)));
  const mark = it => {
    if (!it.prev_status || it.prev_status === it.status) return '';
    if (it.status === 'triggered') return '<span class="shk-tag new">新增</span>';
    if (it.prev_status === 'triggered') return '<span class="shk-tag clr">解除</span>';
    return '';
  };
  const rows = items.map(it => `<tr>
      <td>${dot(it.status)}</td>
      <td>${groupName[it.group]}</td>
      <td>${it.name}${mark(it)}</td>
      <td class="num">${it.value}</td>
      <td style="color:var(--ink3)">${it.threshold}</td>
    </tr>`).join('');
  el.innerHTML = `
    <div class="shk-head">
      <span class="shk-verdict">${S.verdict?.label || '—'}</span>
      <span style="color:var(--ink3);font-size:11.5px">${S.verdict?.desc || ''}${S.breadth_shape ? `（当日广度形态：${S.breadth_shape}）` : ''}</span>
    </div>
    ${ev.reason ? `<div class="shk-delta" style="color:var(--ink3)">结构性去AI 未成立：${ev.reason}</div>` : ''}
    <div class="shk-chips">${chip('recession')}${chip('panic')}${chip('structural')}
      <span style="color:var(--ink3);font-size:11px;margin-left:6px">● 触发 · ◐ 接近 · ○ 未触发</span></div>
    ${(() => {
      const d = S.delta;
      if (!d) return '';
      const nt = d.newly_triggered || [], cl = d.cleared || [];
      const parts = [];
      if (nt.length) parts.push(`<b class="up">新增触发：${nt.join('、')}</b>`);
      if (cl.length) parts.push(`<b class="down">解除：${cl.join('、')}</b>`);
      const base = d.base_date ? `对比 ${d.base_date}：` : '对比上一交易日：';
      if (!parts.length) return `<div class="shk-delta">${base}无新增触发、无解除</div>`;
      return `<div class="shk-delta">${base}${parts.join(' · ')}</div>`;
    })()}
    <table class="matrix shk-table"><colgroup><col style="width:26px"><col style="width:112px"><col><col style="width:150px"><col style="width:180px"></colgroup>
      <tr><th></th><th>模板</th><th>信号</th><th>当前</th><th>阈值</th></tr>${rows}</table>
    <div class="mini" style="color:var(--ink3);font-size:11px;margin-top:4px">${S.note || ''}</div>`;
}

/* 双向确认清单（2026-11-21）：风险升级 vs 修复确认并列 */
function renderChecklist(C) {
  const el = $('checklist-block');
  if (!el) return;
  if (!C || !C.risk || !C.repair) { el.innerHTML = ''; return; }
  const col = (title, g, hl) => `
    <div style="min-width:0">
      <div class="mini" style="margin-bottom:5px"><b>${title}</b>
        <span class="${g.hits >= 3 ? hl : ''}" style="margin-left:6px">${g.hits}/${g.total}</span></div>
      <table class="matrix" style="margin:0;width:100%;table-layout:fixed;font-size:12px">
        <colgroup><col style="width:34%"><col style="width:26%"><col style="width:40%"></colgroup>
        ${g.items.map(it => `<tr>
          <td style="text-align:left;white-space:normal;line-height:1.4;padding:5px 8px"><span class="shk ${it.hit ? 'triggered' : 'ok'}">${it.hit ? '●' : '○'}</span> ${it.label}</td>
          <td class="num" style="padding:5px 8px;white-space:nowrap">${it.value}</td>
          <td style="color:var(--ink3);font-size:11.5px;white-space:normal;line-height:1.4;padding:5px 8px">${it.threshold}</td></tr>`).join('')}
      </table>
    </div>`;
  el.innerHTML = `
    <div class="shk-head"><span class="shk-verdict">双向确认：${C.state || '—'}</span></div>
    <div style="display:flex;flex-direction:column;gap:16px;margin-top:6px">
      ${col('风险升级（向全市场扩散）', C.risk, 'up')}
      ${col('修复确认（止跌与反向 Vanna）', C.repair, 'down')}
    </div>
    <div class="mini" style="color:var(--ink3);font-size:11px;margin-top:5px">${C.note || ''}</div>`;
}

/* ══════════ ⑨ 通胀与实际利率 ══════════ */
function alignTo(dates, rows) {
  const m = new Map((rows || []).map(r => [r[0], r[1]]));
  return dates.map(d => (m.has(d) ? m.get(d) : null));
}

function renderInflation(I, t) {
  const ids = ['ch-be-oil', 'ch-real-gold', 'ch-goldoil', 'ch-cpi-10y'];
  if (!I || !I.series) {
    $('infl-desc').textContent = '该快照不含通胀模块（20261102 起启用）。';
    ids.forEach(id => { const el = $(id); if (el) el.style.display = 'none'; });
    return;
  }
  const S = I.series;
  const LEG = { top: 2, itemWidth: 14, itemHeight: 8, icon: 'roundRect', textStyle: { color: t.text, fontSize: 11 } };
  $('infl-note').textContent = I.source ? `${I.source} · ${I.note || ''}` : (I.note || '');
  const AX2 = { ...AX, splitLine: { show: false } };

  // ① 盈亏平衡 vs WTI
  const be = S.be10 || [];
  const beDates = be.map(r => r[0]);
  const c1 = makeChart('ch-be-oil');
  if (c1) {
    c1.setOption({
      tooltip: { ...TIP, trigger: 'axis' },
      legend: { ...LEG, data: ['10Y 盈亏平衡(%)', 'WTI($)'] },
      grid: { left: 52, right: 58, top: 34, bottom: 26 },
      xAxis: { type: 'category', data: beDates, ...AX },
      yAxis: [
        { type: 'value', name: '%', scale: true, ...AX },
        { type: 'value', name: '$', scale: true, ...AX2 },
      ],
      series: [
        { name: '10Y 盈亏平衡(%)', type: 'line', showSymbol: false, color: t.gold, itemStyle: { color: t.gold }, data: be.map(r => r[1]),
          lineStyle: { color: t.gold, width: 1.5 } },
        { name: 'WTI($)', type: 'line', yAxisIndex: 1, showSymbol: false, color: t.accent, itemStyle: { color: t.accent },
          data: alignTo(beDates, S.wti), lineStyle: { color: t.accent, width: 1.4 } },
      ],
    });
  }

  // ② 实际利率 vs 黄金
  const real = S.real10 || [];
  const rDates = real.map(r => r[0]);
  const c2 = makeChart('ch-real-gold');
  if (c2) {
    c2.setOption({
      tooltip: { ...TIP, trigger: 'axis' },
      legend: { ...LEG, data: ['10Y 实际利率(%)', '黄金($)'] },
      grid: { left: 52, right: 62, top: 34, bottom: 26 },
      xAxis: { type: 'category', data: rDates, ...AX },
      yAxis: [{ type: 'value', name: '%', scale: true, ...AX },
              { type: 'value', name: '$', scale: true, ...AX2 }],
      series: [
        { name: '10Y 实际利率(%)', type: 'line', showSymbol: false, color: t.accent, itemStyle: { color: t.accent }, data: real.map(r => r[1]),
          lineStyle: { color: t.accent, width: 1.5 } },
        { name: '黄金($)', type: 'line', yAxisIndex: 1, showSymbol: false, color: t.gold, itemStyle: { color: t.gold },
          data: alignTo(rDates, S.gold), lineStyle: { color: t.gold, width: 1.4 } },
      ],
    });
  }

  // ③ 金油比 vs 标普（归一化=100）
  const go = S.gold_oil_idx || [];
  const gDates = go.map(r => r[0]);
  const c3 = makeChart('ch-goldoil');
  if (c3) {
    c3.setOption({
      tooltip: { ...TIP, trigger: 'axis' },
      legend: { ...LEG, data: ['金油比(归一)', '标普500(归一)'] },
      grid: { left: 48, right: 20, top: 34, bottom: 26 },
      xAxis: { type: 'category', data: gDates, ...AX },
      yAxis: { type: 'value', scale: true, ...AX },
      series: [
        { name: '金油比(归一)', type: 'line', showSymbol: false, color: t.gold, itemStyle: { color: t.gold }, data: go.map(r => r[1]),
          lineStyle: { color: t.gold, width: 1.5 } },
        { name: '标普500(归一)', type: 'line', showSymbol: false, color: t.sub, itemStyle: { color: t.sub },
          data: alignTo(gDates, S.spx_idx), lineStyle: { color: t.ink2, width: 1.3, type: 'dashed' } },
      ],
    });
  }

  // ④ CPI 同比 vs 10Y 名义（月度）
  const cpi = S.cpi_yoy || [];
  const months = cpi.map(r => r[0]);
  const nomByMonth = {};
  (S.nom10 || []).forEach(([d, v]) => {
    const m = d.slice(0, 7);
    (nomByMonth[m] = nomByMonth[m] || []).push(v);
  });
  const nomMonthly = months.map(m => {
    const arr = nomByMonth[m];
    return arr && arr.length ? +(arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(2) : null;
  });
  const c4 = makeChart('ch-cpi-10y');
  if (c4) {
    c4.setOption({
      tooltip: { ...TIP, trigger: 'axis' },
      legend: { ...LEG, data: ['CPI 同比(%)', '10Y 名义(%)'] },
      grid: { left: 48, right: 20, top: 34, bottom: 26 },
      xAxis: { type: 'category', data: months, ...AX },
      yAxis: { type: 'value', name: '%', scale: true, ...AX },
      series: [
        { name: 'CPI 同比(%)', type: 'line', showSymbol: false, color: t.up, itemStyle: { color: t.up }, data: cpi.map(r => r[1]),
          lineStyle: { color: t.up, width: 1.5 } },
        { name: '10Y 名义(%)', type: 'line', showSymbol: false, color: t.accent, itemStyle: { color: t.accent }, data: nomMonthly,
          lineStyle: { color: t.accent, width: 1.4 } },
      ],
    });
  }
}

function renderBreadthValuation(DATA, t) {
  const B = DATA.breadth, V = DATA.valuation, E = DATA.events;
  if (!B && !V && !E) {
    $('bv-desc').innerHTML = '该快照为旧版结构，不含广度/估值/事件模块（20261023 起启用）。';
    ['breadth-cards', 'ch-breadth', 'val-cards', 'ch-pe', 'event-table'].forEach(id => {
      const el = $(id); if (el) el.style.display = 'none';
    });
    return;
  }
  if (B) {
    const advPct = B.adv_ratio;
    $('breadth-cards').innerHTML = `
      <div class="card"><div class="k"><span>上涨 / 下跌家数</span></div>
        <div class="v num"><span class="up">${B.adv}</span> / <span class="down">${B.dec}</span></div>
        <div class="s">上涨占 ${fmt(advPct, 1)}% · 平盘 ${B.flat} 只 · 覆盖 ${B.covered}/${B.universe}</div></div>
      <div class="card"><div class="k"><span>20 日均线上方</span></div>
        <div class="v num">${fmt(B.pct_above_20, 1)}%</div>
        <div class="s">短期广度：>60% 偏强、<40% 偏弱</div></div>
      <div class="card"><div class="k"><span>50 日均线上方</span></div>
        <div class="v num">${fmt(B.pct_above_50, 1)}%</div>
        <div class="s">中期广度</div></div>
      <div class="card"><div class="k"><span>200 日均线上方</span></div>
        <div class="v num">${fmt(B.pct_above_200, 1)}%</div>
        <div class="s">长期趋势参与度</div></div>
      <div class="card"><div class="k"><span>52 周新高 / 新低</span></div>
        <div class="v num"><span class="up">${B.hi_52w}</span> / <span class="down">${B.lo_52w}</span></div>
        <div class="s">${B.date} · ${B.note}</div></div>`;
    const upEl = $('breadth-upgrade');
    if (upEl) upEl.innerHTML = `<b>数据口径</b>：${B.universe_label || '—'}（覆盖 ${B.covered}/${B.universe}）` +
      (B.upgrade ? ` · <span style="color:var(--ink2)">升级入口：${B.upgrade}</span>` : '') +
      (B.cross_day && B.cross_day.comparable === false
        ? `<br><b>口径切换，跨日不可比</b>：${B.cross_day.note}（对比 ${B.cross_day.base_date}：${B.cross_day.prev_universe_key || '—'} → ${B.cross_day.cur_universe_key || '—'}）`
        : '');
    const bc = makeChart('ch-breadth');
    if (bc) {
      const labels = ['上涨占比', '20日线上方', '50日线上方', '200日线上方'];
      const vals = [advPct, B.pct_above_20, B.pct_above_50, B.pct_above_200];
      bc.setOption({
        tooltip: { ...TIP, valueFormatter: v => v == null ? '—' : v + '%' },
        grid: { left: 96, right: 40, top: 12, bottom: 20 },
        xAxis: { type: 'value', max: 100, ...AX },
        yAxis: { type: 'category', data: labels, ...AX },
        series: [{ type: 'bar', barMaxWidth: 22,
          data: vals.map(v => ({ value: v, itemStyle: { color: t.gold, opacity: 0.75 } })),
          label: { show: true, position: 'right', fontSize: 11, color: t.text,
                   formatter: p => p.value == null ? '—' : p.value.toFixed(1) + '%' },
          markLine: { silent: true, symbol: 'none', label: { show: false },
            lineStyle: { color: t.split, type: 'dashed' },
            data: [{ xAxis: 50 }] } }]
      });
    }
  }
  if (V) {
    $('val-cards').innerHTML = `
      <div class="card"><div class="k"><span>标普500 滚动 PE</span></div>
        <div class="v num">${fmt(V.pe)}</div>
        <div class="s">${V.pe_date} · 10 年分位 <b>${fmt(V.pe_pct10y, 0)}%</b></div></div>
      <div class="card"><div class="k"><span>盈利收益率（1/PE）</span></div>
        <div class="v num">${fmt(V.earnings_yield)}%</div>
        <div class="s">股票的「现金回报率」，与债息直接比较</div></div>
      <div class="card"><div class="k"><span>10Y 实际利率</span></div>
        <div class="v num">${fmt(V.real10)}%</div>
        <div class="s">无风险实际回报基准</div></div>
      <div class="card"><div class="k"><span>盈利收益率 − 10Y 实际利率（估值利差）</span></div>
        <div class="v num ${cls(V.erp_vs_real)}">${fmt(V.erp_vs_real)}pp</div>
        <div class="s">按公式命名：这是估值比较指标，<b>不是</b>预期股票超额回报；十年分位主要来自月度 PE</div></div>`;
    const pc = makeChart('ch-pe');
    if (pc && V.hist?.length) {
      pc.setOption({
        tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => v == null ? '—' : v },
        grid: { left: 44, right: 20, top: 14, bottom: 24 },
        xAxis: { type: 'category', data: V.hist.map(p => p.date), ...AX },
        yAxis: { type: 'value', scale: true, ...AX },
        series: [{ type: 'line', data: V.hist.map(p => p.pe), showSymbol: false,
          lineStyle: { color: t.gold, width: 1.6 }, areaStyle: { color: t.gold, opacity: 0.06 },
          markLine: { silent: true, symbol: 'none', label: { show: false },
            lineStyle: { color: t.split, type: 'dashed' },
            data: [{ yAxis: V.pe, lineStyle: { color: t.ink, type: 'dotted' } }] } }]
      });
    }
  }
  if (E && E.items?.length) {
    const typeName = { fomc: 'FOMC', macro: '数据', auction: '拍卖', earnings: '财报' };
    // 2026-12-04：固定周窗口（锚点＝最近周六）。每日滚动会让「未来两周催化」变成噪声，
    // 周六上午刷新一次才是「本周关注清单」。窗口内已过的事件保留但灰显，保留上下文。
    const snapDate = (state.cur || '').replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3');
    const iso = dt => dt.toISOString().slice(0, 10);
    let wStart = null, wEnd = null;
    if (snapDate) {
      const base = new Date(snapDate + 'T12:00:00');
      if (!isNaN(base)) {
        const back = (base.getDay() + 1) % 7;        // 周六→0, 周日→1, 周一→2 … 周五→6
        const s = new Date(base); s.setDate(base.getDate() - back);
        const e = new Date(s.getTime() + 7 * 86400000);
        wStart = iso(s); wEnd = iso(e);
      }
    }
    const rows = wStart ? E.items.filter(x => x.date >= wStart && x.date < wEnd) : E.items;
    const lastDay = wEnd ? new Date(new Date(wEnd + 'T12:00:00').getTime() - 86400000).toISOString().slice(5, 10) : null;
    const wkEl = $('catalyst-week');
    if (wkEl) {
      wkEl.innerHTML = wStart
        ? `本周期 <b>${wStart.slice(5)} → ${lastDay}</b>（每周六上午更新）· 共 ${rows.length} 项`
        : '';
    }
    $('event-table').innerHTML =
      '<tr><th>日期</th><th>类型</th><th>事件</th><th>细节</th></tr>' +
      (rows.length ? rows.map(x => {
        const past = snapDate && x.date < snapDate;
        return `<tr${past ? ' style="opacity:.45"' : ''}>
        <td>${x.date.slice(5)}</td>
        <td><span class="evt ${x.type}">${typeName[x.type] || x.type}</span></td>
        <td>${x.label}</td>
        <td style="text-align:left;color:var(--ink2)">${x.detail}${x.time ? ' · ' + x.time : ''}</td></tr>`;
      }).join('') : '<tr><td colspan="4" style="color:var(--ink3)">本周期暂无日程</td></tr>');
  } else {
    $('event-table').innerHTML = '<tr><td style="color:var(--ink3)">近期无已公布日程</td></tr>';
  }
}

/* ══════════ ⑥b ETF 结构比值 ══════════ */
function renderEtfRatios(E, t) {
  const el = $('etf-ratio-table');
  if (!el) return;
  if (!E || !E.rows?.length) {
    el.innerHTML = '<tr><td style="color:var(--ink3)">该快照不含 ETF 比值（20261118 起启用）</td></tr>';
    const n0 = $('etf-ratio-note'); if (n0) n0.textContent = '';
    return;
  }
  const zCls = z => z == null ? '' : (z >= 1.5 ? 'up' : z <= -1.5 ? 'down' : '');
  el.innerHTML =
    '<colgroup><col style="width:158px"><col style="width:80px"><col style="width:74px">' +
    '<col style="width:74px"><col style="width:60px"><col></colgroup>' +
    '<tr><th>比值</th><th>读数</th><th>5 日</th><th>20 日</th><th>z60</th><th>含义</th></tr>' +
    E.rows.map(r => `<tr>
      <td style="text-align:left"><b>${r.name}</b><br><span style="color:var(--ink3);font-size:11px">${r.num} / ${r.den}</span></td>
      <td class="num">${fmt(r.last, 4)}</td>
      <td class="num ${cls(r.d5)}">${sgn(r.d5)}${fmt(r.d5)}%</td>
      <td class="num ${cls(r.d20)}">${sgn(r.d20)}${fmt(r.d20)}%</td>
      <td class="num ${zCls(r.z60)}">${r.z60 == null ? '—' : (r.z60 > 0 ? '+' : '') + r.z60.toFixed(2)}</td>
      <td style="text-align:left;color:var(--ink2)">${r.meaning}${r.last == null ? ' · 样本不足' : ''}</td></tr>`).join('');
  const note = $('etf-ratio-note');
  if (note) note.textContent = `${E.as_of || ''} · ${E.note || ''}`;
}

/* ══════════ ⑩ 原油与成品油 ══════════ */
function renderOil(O, t) {
  const desc = $('oil-desc');
  if (desc && !renderOil._desc) renderOil._desc = desc.innerHTML;
  const hide = ['oil-cards', 'ch-crack', 'oil-inv-table', 'oil-regime', 'oil-gaps'];
  /* 切回旧快照时隐藏、再切回新快照时要恢复显示，否则一旦隐藏就永久消失 */
  hide.forEach(id => { const el = $(id); if (el) el.style.display = ''; });
  if (!O) {
    if (desc) desc.innerHTML = '该快照不含原油模块（20261118 起启用）。';
    hide.forEach(id => { const el = $(id); if (el) el.style.display = 'none'; });
    return;
  }
  if (desc && renderOil._desc) desc.innerHTML = renderOil._desc;
  const p = O.price || {}, c = O.crack || {}, g = c.gasoline || {}, d = c.distillate || {};
  const q = v => v == null ? '—' : v.toFixed(0) + '% 分位';
  $('oil-cards').innerHTML = `
    <div class="card"><div class="k"><span>WTI 原油</span><span class="${cls(p.wti_d1)} num">${sgn(p.wti_d1)}${fmt(p.wti_d1)}%</span></div>
      <div class="v num">$${fmt(p.wti)}</div>
      <div class="s num">5日 ${sgn(p.wti_d5)}${fmt(p.wti_d5)}% · 20日 ${sgn(p.wti_d20)}${fmt(p.wti_d20)}%</div>
      ${sparkline(p.wti_spark)}</div>
    <div class="card"><div class="k"><span>Brent − WTI</span><span class="${cls(p.brent_wti_d20)} num">${sgn(p.brent_wti_d20)}${fmt(p.brent_wti_d20)}%</span></div>
      <div class="v num">$${fmt(p.brent_wti)}</div>
      <div class="s">跨区价差 · 20 日变化（价差本身 %）· Brent $${fmt(p.brent)}</div>
      ${sparkline(p.brent_wti_spark)}</div>
    <div class="card"><div class="k"><span>汽油裂解</span><span class="${cls(g.d20)} num">${sgn(g.d20)}${fmt(g.d20)}%</span></div>
      <div class="v num">$${fmt(g.value)}</div>
      <div class="s">美元/桶 · 5 年 ${q(g.pct5y)} · 5日 ${sgn(g.d5)}${fmt(g.d5)}%</div>
      ${sparkline(g.spark)}</div>
    <div class="card"><div class="k"><span>馏分油裂解</span><span class="${cls(d.d20)} num">${sgn(d.d20)}${fmt(d.d20)}%</span></div>
      <div class="v num">$${fmt(d.value)}</div>
      <div class="s">美元/桶 · 5 年 ${q(d.pct5y)} · 5日 ${sgn(d.d5)}${fmt(d.d5)}%</div>
      ${sparkline(d.spark)}</div>`;

  const cc = makeChart('ch-crack');
  if (cc) {
    const n = Math.max((g.spark || []).length, (d.spark || []).length);
    const labels = Array.from({ length: n }, (_, i) => i === n - 1 ? '最新' : `T-${n - 1 - i}`);
    cc.setOption({
      tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => v == null ? '—' : '$' + Number(v).toFixed(2) },
      legend: { data: ['汽油裂解', '馏分油裂解'], textStyle: { color: t.text }, icon: 'roundRect',
                itemWidth: 12, itemHeight: 8, top: 0 },
      grid: { left: 56, right: 20, top: 30, bottom: 24 },
      xAxis: { type: 'category', data: labels, ...AX },
      yAxis: { type: 'value', scale: true, ...AX, axisLabel: { color: t.sub, fontSize: 11, formatter: v => '$' + v } },
      series: [
        { name: '汽油裂解', type: 'line', showSymbol: false, data: g.spark,
          color: t.gold, itemStyle: { color: t.gold }, lineStyle: { color: t.gold, width: 1.6 } },
        { name: '馏分油裂解', type: 'line', showSymbol: false, data: d.spark,
          color: t.ink, itemStyle: { color: t.ink }, lineStyle: { color: t.ink, width: 1.6 } },
      ]
    });
  }

  $('oil-inv-table').innerHTML =
    '<colgroup><col style="width:200px"><col><col><col><col><col style="width:92px"></colgroup>' +
    '<tr><th>指标</th><th>最新</th><th>4 周</th><th>同比</th><th>vs 前 5 年</th><th>数据日</th></tr>' +
    (O.inventories || []).map(x => `<tr>
      <td style="text-align:left">${x.name} <span style="color:var(--ink3);font-size:11px">${x.unit}</span></td>
      <td class="num">${x.value == null ? '—' : x.value.toLocaleString('en-US', { maximumFractionDigits: 1 })}</td>
      <td class="num ${cls(x.m4)}">${sgn(x.m4)}${fmt(x.m4)}%</td>
      <td class="num ${cls(x.yoy)}">${sgn(x.yoy)}${fmt(x.yoy)}%</td>
      <td class="num ${cls(x.dev5y)}">${sgn(x.dev5y)}${fmt(x.dev5y)}%</td>
      <td class="num" style="color:var(--ink3)">${x.date ? x.date.slice(5) : '—'}</td></tr>`).join('');

  const flowRows = O.refinery_ops || [];
  const flowEl = $('oil-flow-table');
  if (flowEl) {
    flowEl.innerHTML = flowRows.length
      ? '<colgroup><col style="width:200px"><col><col><col><col><col style="width:92px"></colgroup>' +
        '<tr><th>指标</th><th>最新</th><th>4 周</th><th>同比</th><th>vs 前 5 年</th><th>数据日</th></tr>' +
        flowRows.map(x => `<tr>
          <td style="text-align:left">${x.name} <span style="color:var(--ink3);font-size:11px">${x.unit}</span></td>
          <td class="num">${x.value == null ? '—' : x.value.toLocaleString('en-US', { maximumFractionDigits: x.unit === '%' ? 1 : 2 })}</td>
          <td class="num ${cls(x.m4)}">${sgn(x.m4)}${fmt(x.m4)}%</td>
          <td class="num ${cls(x.yoy)}">${sgn(x.yoy)}${fmt(x.yoy)}%</td>
          <td class="num ${cls(x.dev5y)}">${sgn(x.dev5y)}${fmt(x.dev5y)}%</td>
          <td class="num" style="color:var(--ink3)">${x.date ? x.date.slice(5) : '—'}</td></tr>`).join('')
      : '<tr><td style="text-align:left;color:var(--ink3)">该快照不含炼厂运行数据（20261120 起启用）</td></tr>';
  }

  const V = O.verdict || {};
  $('oil-regime').innerHTML =
    `<div class="shk-verdict">${V.label || '—'}</div>
     <div class="mini" style="color:var(--ink2);margin:2px 0 10px">${V.desc || ''}</div>` +
    (O.scenarios || []).map(s => `
      <div class="oil-sc ${s.score >= 2 && s.score / s.items.length >= 0.6 ? 'on' : ''}">
        <div class="oil-sc-h"><b>${s.name}</b><span class="sc">${s.score}/${s.items.length} 条件成立</span></div>
        <table class="oil-tb">
          <colgroup><col style="width:150px"><col style="width:110px"><col style="width:170px"><col style="width:64px"></colgroup>
          <tr><th>观测项</th><th>当前</th><th>成立条件</th><th>状态</th></tr>
          ${s.items.map(it => `<tr>
            <td>${it.label}</td>
            <td class="num">${it.value}</td>
            <td style="text-align:left;color:var(--ink2)">${it.threshold}</td>
            <td class="${it.hit ? 'up' : ''}">${it.hit ? '成立' : '未成立'}</td></tr>`).join('')}
        </table>
      </div>`).join('');

  $('oil-gaps').innerHTML = `<b>数据缺口</b>：${(O.gaps || []).map(x => '· ' + x).join('；')}。<br><b>口径</b>：${O.note || ''}`;
}

/* ══════════ AI 产业链景气跟踪（2026-12-23） ══════════
   学习《AI年度回顾与展望：从狂欢到算账》框架，只展示可数据化的维度：
   应用⇄硬件轮动、网安、存储成本代理、五大云厂 TTM Capex/FCF、回撤代理、融资（引用④）。
   无免费源的维度（ARR/GPU 租金/前瞻 EPS/ROIC−WACC/并网政策）列在 gaps，不造数。 */
function renderAiValueChain(VC, L, t) {
  const el = $('ai-value-chain');
  if (!el) return;
  if (!VC) { el.innerHTML = ''; return; }
  const pct = v => (v == null ? '—' : `${sgn(v)}${fmt(v)}%`);
  const pp = v => (v == null ? '—' : `${sgn(v)}${fmt(v)}pp`);
  const bnNum = v => (v == null ? '—' : Number(v).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }));
  const bn = v => (v == null ? '—' : `$${bnNum(v)}bn`);

  const rot = VC.rotation || {};
  const hw = rot.hardware || {}, ap = rot.apps || {}, cy = rot.cyber || {};
  const cost = VC.cost || {}, mu = cost.mu || {}, smh = cost.smh || {};
  const dd = VC.drawdown || {}, ddo = dd.sox || {}, ddm = dd.smh || {}, ddn = dd.nvda || {};
  const cap = VC.capex || {}, tot = cap.total || {};

  const cards = `
    <div class="cards c5">
      <div class="card"><div class="k"><span>应用 ⇄ 硬件（20日差）</span></div>
        <div class="v num ${cls(rot.apps_minus_hardware_20)}">${pp(rot.apps_minus_hardware_20)}</div>
        <div class="s">硬件 5日 ${pct(hw.d5)} / 20日 ${pct(hw.d20)} · 应用 5日 ${pct(ap.d5)} / 20日 ${pct(ap.d20)}</div>
        <div class="mini">正值 = 应用（云与软件 6 只等权）跑赢硬件（半导体+基建 13 只等权）→「从硬件转向应用」</div></div>
      <div class="card"><div class="k"><span>网络安全（相对应用）</span></div>
        <div class="v num ${cls(rot.cyber_minus_apps_20)}">${pp(rot.cyber_minus_apps_20)}</div>
        <div class="s">网安 5日 ${pct(cy.d5)} / 20日 ${pct(cy.d20)} · RS20 ${pp(cy.rs20)}</div>
        <div class="mini">${(rot.cyber_members || []).map(x => `${x.ticker} ${pct(x.d20)}`).join(' · ')}</div></div>
      <div class="card"><div class="k"><span>存储通胀（MU−SMH 20日）</span></div>
        <div class="v num ${cls(cost.mu_minus_smh_20)}">${pp(cost.mu_minus_smh_20)}</div>
        <div class="s">MU 5日 ${pct(mu.d5)} / 20日 ${pct(mu.d20)} · SMH 5日 ${pct(smh.d5)} / 20日 ${pct(smh.d20)}</div>
        <div class="mini">正值 = 存储跑赢半导体：上游议价权与成本压力上升</div></div>
      <div class="card"><div class="k"><span>云厂 TTM 资本开支</span><span style="font-size:11px;color:var(--ink3)">${cap.as_of || '—'}</span></div>
        <div class="v num">${tot.capex_bn == null ? '—' : bn(tot.capex_bn)}</div>
        <div class="s">同比 ${pct(tot.capex_yoy_pct)} · TTM FCF ${bn(tot.fcf_bn)}（较上年 ${tot.fcf_chg_bn == null ? '—' : `${sgn(tot.fcf_chg_bn)}${fmt(tot.fcf_chg_bn, 1)}bn`}）</div>
        <div class="mini">${tot.n || 0} 家合计${tot.negative_fcf_count ? ` · ${tot.negative_fcf_count} 家 FCF 为负` : ''} · 报告期见下表</div></div>
      <div class="card"><div class="k"><span>半导体回撤（距52周高）</span></div>
        <div class="v num ${cls(ddo.dd_pct)}">${pct(ddo.dd_pct)}</div>
        <div class="s">SOX 高点 ${ddo.high_date ? ddo.high_date.slice(5) : '—'} ${ddo.high == null ? '—' : fmt(ddo.high, 0)} · SMH ${pct(ddm.dd_pct)} · NVDA ${pct(ddn.dd_pct)}</div>
        <div class="mini">价格回撤代理：无前瞻 EPS 源，分不出「杀估值」还是「杀盈利」</div></div>
    </div>`;

  const rows = (cap.companies || []).map(c => `<tr>
    <td>${c.name} <span style="color:var(--ink3)">${c.ticker}</span></td>
    <td class="num" style="color:var(--ink3)">${c.period || '—'}</td>
    <td class="num">${bnNum(c.capex_bn)}</td>
    <td class="num ${cls(c.capex_yoy_pct)}">${c.capex_yoy_pct == null ? '—' : pct(c.capex_yoy_pct)}</td>
    <td class="num">${bnNum(c.cfo_bn)}</td>
    <td class="num ${cls(c.fcf_bn)}">${bnNum(c.fcf_bn)}</td>
    <td class="num ${cls(c.fcf_chg_bn)}">${c.fcf_chg_bn == null ? '—' : `${sgn(c.fcf_chg_bn)}${fmt(c.fcf_chg_bn, 1)}`}</td></tr>`).join('');
  const totalRow = (cap.companies || []).length ? `<tr>
    <td><b>合计</b></td><td class="num">—</td>
    <td class="num"><b>${bnNum(tot.capex_bn)}</b></td>
    <td class="num ${cls(tot.capex_yoy_pct)}">${tot.capex_yoy_pct == null ? '—' : pct(tot.capex_yoy_pct)}</td>
    <td class="num"><b>${bnNum(tot.cfo_bn)}</b></td>
    <td class="num ${cls(tot.fcf_bn)}"><b>${bnNum(tot.fcf_bn)}</b></td>
    <td class="num ${cls(tot.fcf_chg_bn)}">${tot.fcf_chg_bn == null ? '—' : `${sgn(tot.fcf_chg_bn)}${fmt(tot.fcf_chg_bn, 1)}`}</td></tr>` : '';

  const af = (L && L.ai_funding) || {};
  const fin = af.stage
    ? `融资端（见 ④ AI 融资链）：CP 利差 ${af.cp_spread_bp == null ? '—' : `${sgn(af.cp_spread_bp)}${fmt(af.cp_spread_bp)}bp`} · CCC−BB ${af.ccc_bb_bp == null ? '—' : `${fmt(af.ccc_bb_bp, 0)}bp`} · CRWV 60日 ${pct(af.crwv_d60)} · ${af.stage.d ? '④ 已启动' : '④ 未启动'} / ${af.stage.c ? '③ 已到' : '③ 未到'}`
    : '';

  el.innerHTML = `
    <h3 class="blk">AI 产业链景气跟踪 <span class="hint">需求/应用 → 成本/存储 → 资本开支 → 估值/回撤 → 融资 · 每日随快照</span></h3>
    ${cards}
    ${(cap.companies || []).length ? `<h3 class="blk">云厂资本开支与自由现金流 <span class="hint">五大云厂 · SEC XBRL 10-Q/10-K 单季拆解 → TTM · 单位十亿美元</span></h3>
    <table class="matrix">
      <tr><th>公司</th><th>报告期</th><th>TTM Capex</th><th>同比</th><th>TTM CFO</th><th>TTM FCF</th><th>FCF 较上年</th></tr>
      ${rows}${totalRow}
    </table>` : '<div class="mini" style="color:var(--ink3);margin:6px 0">云厂资本开支季频数据暂不可用（SEC 抓取失败，见 notes）</div>'}
    <div class="mini" style="color:var(--ink3);margin:10px 0 2px">${fin}${fin ? '。' : ''}未数据化：${(VC.gaps || []).join('；')}。</div>`;
}

/* ══════════ 渲染主流程 ══════════ */
/* ══════════ ⑪ 回调观察与信号验证（2026-12-24） ══════════ */
let PB_BT_KEY = 'spx';
let PB_LAST = null;

function renderPullback(P) {
  const t = TH();
  const box = $('pb-content'), empty = $('pb-empty');
  if (!box || !empty) return;
  if (!P) {
    box.style.display = 'none';
    empty.style.display = '';
    const eb = $('pb-empty-b');
    if (eb) eb.textContent = '该交易日快照早于本模块上线（2026-12-24），无回调观察与回测数据；历史快照不做事后回填。';
    ['ch-dj-pe-spx', 'ch-dj-pe-ndx', 'ch-pc-ma10'].forEach(id => { const el = $(id); if (el) el.style.display = 'none'; });
    return;
  }
  box.style.display = '';
  empty.style.display = 'none';
  PB_LAST = P;

  const pill = (st, metWord) => {
    const map = { met: (metWord || '已满足'), unmet: '未满足', no_data: '数据未齐（暂停判定）' };
    return `<span class="pb-pill ${st || 'no_data'}">${map[st] || '数据未齐'}</span>`;
  };
  const watchPill = st => pill(st, '触发');

  /* 双条件观察规则 */
  const w = P.watch_rules || {};
  const wSpx = (w.spx || {}), wNdx = (w.ndx || {});
  const pP = wSpx.panic || {}, pD = wSpx.deep || {};
  $('pb-watch-cards').innerHTML = `
    <div class="card"><div class="k"><span>恐慌观察 · SPX / VIX</span><span class="hint">分位 ≥90% 且 回撤 ≥10%</span></div>
      <div class="v">${watchPill(pP.status)}</div>
      <div class="s">VIX 5 年分位 ${fmt(pP.vol_pct, 2)}% · SPX 距 52 周高点回撤 ${fmt(pP.dd_pct, 2)}%</div></div>
    <div class="card"><div class="k"><span>深度恐慌观察 · SPX / VIX</span><span class="hint">分位 ≥97% 且 回撤 ≥20%</span></div>
      <div class="v">${watchPill(pD.status)}</div>
      <div class="s">两门槛必须同时满足；任一缺失即数据未齐，不当作未触发</div></div>`;
  const wRows = [];
  [['spx', 'SPX（配 VIX 分位）'], ['ndx', 'NDX（配 VXN 分位）']].forEach(([k, label]) => {
    const g = w[k] || {};
    [['panic', '恐慌观察', '≥90% / ≥10%'], ['deep', '深度恐慌', '≥97% / ≥20%']].forEach(([kk, nm, th]) => {
      const it = g[kk] || {};
      wRows.push(`<tr><td>${label} · ${nm}</td><td>${fmt(it.vol_pct, 2)}%</td><td>${fmt(it.dd_pct, 2)}%</td>
        <td style="text-align:left;color:var(--ink2)">分位 ${th.split(' / ')[0]} 且 回撤 ${th.split(' / ')[1]}</td><td>${watchPill(it.status)}</td></tr>`);
    });
  });
  $('pb-watch-table').innerHTML =
    '<tr><th>规则（标的 / 波动率口径）</th><th>波动率 5 年分位</th><th>距 52 周高点回撤</th><th>触发门槛</th><th>状态</th></tr>' +
    wRows.join('');

  /* 价格位置、均线、RSI */
  const pos = P.position || {};
  const mkPosCard = key => {
    const p = pos[key];
    if (!p) return '';
    const crossNames = Object.keys(p.rsi_cross_up || {}).filter(k => p.rsi_cross_up[k]).map(k => `上穿 ${k}`);
    return `<div class="card"><div class="k"><span>${p.name} 距 52 周高点回撤</span><span>${p.date}</span></div>
      <div class="v num">${fmt(p.dd_52w_pct)}%</div>
      <div class="s">RSI(14) <b>${fmt(p.rsi14)}</b>（${p.rsi_state || '—'}）· ${crossNames.length ? crossNames.join('、') : '无 RSI 上穿事件'}</div></div>`;
  };
  $('pb-pos-cards').innerHTML = mkPosCard('spx') + mkPosCard('ndx') +
    (() => {
      const s = pos.spx || {}, n = pos.ndx || {};
      return `<div class="card"><div class="k"><span>SPX 200 日 / 周 EMA 乖离</span></div>
        <div class="v num ${cls(s.bias_ema200_d_pct)}">${sgn(s.bias_ema200_d_pct)}${fmt(s.bias_ema200_d_pct)}%</div>
        <div class="s">200 日 ${sgn(s.bias_ema200_d_pct)}${fmt(s.bias_ema200_d_pct)}% · 200 周 ${sgn(s.bias_ema200_w_pct)}${fmt(s.bias_ema200_w_pct)}%（正=均线上方）</div></div>
        <div class="card"><div class="k"><span>NDX 200 日 / 周 EMA 乖离</span></div>
        <div class="v num ${cls(n.bias_ema200_d_pct)}">${sgn(n.bias_ema200_d_pct)}${fmt(n.bias_ema200_d_pct)}%</div>
        <div class="s">200 日 ${sgn(n.bias_ema200_d_pct)}${fmt(n.bias_ema200_d_pct)}% · 200 周 ${sgn(n.bias_ema200_w_pct)}${fmt(n.bias_ema200_w_pct)}%（正=均线上方）</div></div>`;
    })();
  const posRow = key => {
    const p = pos[key];
    if (!p) return '';
    const cross = Object.keys(p.rsi_cross_up || {}).filter(k => p.rsi_cross_up[k]).map(k => `上穿 ${k}`);
    return `<tr><td>${p.name}<div style="font-size:11px;font-weight:400;color:var(--ink3)">${p.date} · 样本 ${(p.sample_span || [])[0]} 起</div></td>
      <td>${fmt(p.price)}</td><td>${fmt(p.dd_52w_pct)}%</td><td>${fmt(p.dd_sample_high_pct)}%</td>
      <td class="${cls(p.bias_ema200_d_pct)}">${sgn(p.bias_ema200_d_pct)}${fmt(p.bias_ema200_d_pct)}%</td>
      <td class="${cls(p.bias_ema200_w_pct)}">${sgn(p.bias_ema200_w_pct)}${fmt(p.bias_ema200_w_pct)}%</td>
      <td>${fmt(p.rsi14)}（${p.rsi_state || '—'}）</td><td style="color:var(--ink2)">${cross.length ? cross.join('、') : '—'}</td></tr>`;
  };
  $('pb-pos-table').innerHTML =
    '<tr><th>标的 / 日期 / 样本起点</th><th>收盘</th><th>52 周回撤</th><th>样本高点回撤</th><th>200 日 EMA 乖离</th><th>200 周 EMA 乖离</th><th>RSI(14)</th><th>上穿事件</th></tr>' +
    posRow('spx') + posRow('ndx');

  /* 波动率档位与 VXN */
  const vol = P.vol || {}, vv = vol.vix || {}, vx = vol.vxn || {};
  $('pb-vol-cards').innerHTML = `
    <div class="card"><div class="k"><span>VIX（标普隐含波动）</span><span>${vv.date || '—'}</span></div>
      <div class="v num">${fmt(vv.value)}</div>
      <div class="s">${vv.tier_label || '—'} · 5 年分位 <b>${fmt(vv.pct5y, 2)}%</b> · 日涨跌 ${sgn(vv.d1)}${fmt(vv.d1)}%</div></div>
    <div class="card"><div class="k"><span>VXN（纳指 100 隐含波动）</span><span>${vx.date || '—'}</span></div>
      <div class="v num">${fmt(vx.value)}</div>
      <div class="s">${vx.tier_label || '—'} · 5 年分位 <b>${fmt(vx.pct5y, 2)}%</b> · 日涨跌 ${sgn(vx.d1)}${fmt(vx.d1)}%</div></div>
    <div class="card"><div class="k"><span>VXN − VIX 差值（同日口径）</span></div>
      <div class="v num">${vol.vxn_minus_vix == null ? '—' : fmt(vol.vxn_minus_vix)}</div>
      <div class="s">反映纳指相对标普的隐含波动溢价（两点差，非百分比）</div></div>
    <div class="card"><div class="k"><span>四档分界与分位口径</span></div>
      <div class="v" style="font-size:14px;line-height:1.6">VIX 20 / 25 / 30<br>VXN 25 / 30 / 35</div>
      <div class="s">分位窗口为近 1260 个交易日（不含当日）；档位仅作观察标尺</div></div>`;

  /* 估值（蛋卷独立口径） */
  const dj = P.valuation_dj, djCards = $('pb-val-cards'), valNote = $('pb-val-note');
  const cSpx = $('ch-dj-pe-spx'), cNdx = $('ch-dj-pe-ndx');
  if (!dj || (!dj.sp500 && !dj.ndx)) {
    djCards.innerHTML = '<div class="card"><div class="k"><span>蛋卷估值</span></div><div class="v num">—</div><div class="s">本快照未取到蛋卷估值（降级或历史回放不回填），不以 multpl 值替代</div></div>';
    if (cSpx) cSpx.style.display = 'none';
    if (cNdx) cNdx.style.display = 'none';
    if (valNote) valNote.textContent = '';
  } else {
    if (cSpx) cSpx.style.display = '';
    if (cNdx) cNdx.style.display = '';
    const vc = (lab, o, kind) => {
      if (!o) return `<div class="card"><div class="k"><span>${lab}</span></div><div class="v num">—</div><div class="s">未取到</div></div>`;
      if (kind === 'pe') {
        return `<div class="card"><div class="k"><span>${lab} PE-TTM</span><span>${o.band || ''}</span></div>
          <div class="v num">${fmt(o.pe)}</div>
          <div class="s">${o.date} · 10 年分位 <b>${fmt(o.pe_pct10y, 2)}%</b>（${o.band || '—'}）</div>
          <div class="mini">盈利收益率 ${fmt(o.earnings_yield)}% − 实际利率 ${fmt(dj.real10_ref)}% = <b>${fmt(o.erp_vs_real_dj)}pp</b></div></div>`;
      }
      return `<div class="card"><div class="k"><span>${lab} PB / 股息率</span><span>${o.date}</span></div>
        <div class="v num">${fmt(o.pb)}</div>
        <div class="s">PB 10 年分位 ${fmt(o.pb_pct10y, 1)}% · 股息率 ${fmt(o.div_yield_pct, 2)}% · ROE ${fmt(o.roe_pct, 1)}%</div></div>`;
    };
    djCards.innerHTML = vc('标普500', dj.sp500, 'pe') + vc('标普500', dj.sp500, 'pb') +
      vc('纳指100', dj.ndx, 'pe') + vc('纳指100', dj.ndx, 'pb');
    if (valNote) valNote.textContent = (dj.scale && dj.scale.basis ? '分位五档：' + dj.scale.basis + '。' : '') + (dj.note || '');

    const drawDj = (id, o, hist, lines, color) => {
      if (!o || !hist || !hist.length) { const el = $(id); if (el) el.style.display = 'none'; return; }
      const el = $(id); if (el) el.style.display = '';
      const ch = makeChart(id);
      if (!ch) return;
      const ml = [];
      if (lines) {
        if (lines.p30 != null) ml.push({ yAxis: lines.p30, name: '30分位', lineStyle: { color: t.down, type: 'dashed' }, label: { formatter: '30分位 ' + fmt(lines.p30, 2), color: t.text, fontSize: 10 } });
        if (lines.p50 != null) ml.push({ yAxis: lines.p50, name: '中位', lineStyle: { color: t.sub, type: 'dashed' }, label: { formatter: '中位 ' + fmt(lines.p50, 2), color: t.text, fontSize: 10 } });
        if (lines.p70 != null) ml.push({ yAxis: lines.p70, name: '70分位', lineStyle: { color: t.up, type: 'dashed' }, label: { formatter: '70分位 ' + fmt(lines.p70, 2), color: t.text, fontSize: 10 } });
      }
      ch.setOption({
        title: { text: o === dj.sp500 ? '标普500 PE-TTM 周线（蛋卷）' : '纳指100 PE-TTM 周线（蛋卷）', left: 6, top: 2,
                 textStyle: { fontSize: 12, fontWeight: 'normal', color: t.text } },
        tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => v == null ? '—' : Number(v).toFixed(2) },
        grid: { left: 44, right: 68, top: 32, bottom: 24 },
        xAxis: { type: 'category', data: hist.map(p => p[0]), ...AX },
        yAxis: { type: 'value', scale: true, ...AX },
        series: [{ name: 'PE-TTM', type: 'line', data: hist.map(p => p[1]), showSymbol: false,
          lineStyle: { color: color || t.gold, width: 1.6 }, itemStyle: { color: color || t.gold },
          markLine: { silent: true, symbol: 'none', data: ml } }]
      });
    };
    drawDj('ch-dj-pe-spx', dj.sp500, (dj.hist || {}).sp500, (dj.lines || {}).sp500, t.gold);
    drawDj('ch-dj-pe-ndx', dj.ndx, (dj.hist || {}).ndx, (dj.lines || {}).ndx, t.accent);
  }

  /* Put/Call 10 日均值与极值区间 */
  const pc = P.put_call || {}, pcr = pc.ref || {};
  const pcTh = pc.thresholds || [0.8, 0.95];
  $('pb-pc-cards').innerHTML = `
    <div class="card"><div class="k"><span>总 Put/Call</span></div>
      <div class="v num">${fmt(pc.total)}</div>
      <div class="s">源日期 ${pc.source_date || '—'}${pc.stale ? ' · <b style="color:var(--gold2)">早于报告日（滞后）</b>' : ' · 与报告日同日'}</div></div>
    <div class="card"><div class="k"><span>指数 / 股票 P/C</span></div>
      <div class="v num">${fmt(pc.index)} / ${fmt(pc.equity)}</div>
      <div class="s">仅在与总 P/C 同一源日期时展示，否则显示 —</div></div>
    <div class="card"><div class="k"><span>10 日均值（MA10）</span></div>
      <div class="v num">${fmt(pc.ma10, 3)}</div>
      <div class="s">截至 ${pc.ma10_as_of || '—'} · 真实日期序列 ${pc.n_days || 0} 个点</div></div>
    <div class="card"><div class="k"><span>MA10 所处区间</span></div>
      <div class="v" style="font-size:19px">${pc.zone || '数据未齐'}</div>
      <div class="s">StockCharts 默认：≤${pcTh[0]} 极低 / ≥${pcTh[1]} 极高</div></div>
    <div class="card"><div class="k"><span>近期 P10 / P90 参考</span></div>
      <div class="v num">${pcr.p10 == null ? '—' : fmt(pcr.p10, 3) + ' / ' + fmt(pcr.p90, 3)}</div>
      <div class="s">近 ${pcr.window_n || 0} 个均值的第 10 / 90 分位（满 252 个滚动）</div></div>`;
  const pcChartEl = $('ch-pc-ma10');
  if (pc.hist && pc.hist.length >= 10) {
    if (pcChartEl) pcChartEl.style.display = '';
    const allD = pc.hist.map(p => p[0]);
    const allMA = pc.hist.map((_, i) => i < 9 ? null : +(pc.hist.slice(i - 9, i + 1).reduce((a, b) => a + b[1], 0) / 10).toFixed(3));
    const tailN = Math.min(60, allD.length);
    const ds = allD.slice(-tailN), sRaw = pc.hist.map(p => p[1]).slice(-tailN), sMA = allMA.slice(-tailN);
    const chPc = makeChart('ch-pc-ma10');
    if (chPc) chPc.setOption({
      tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => v == null ? '—' : Number(v).toFixed(3) },
      legend: { textStyle: { color: t.text }, top: 0, data: ['总 Put/Call', '10 日均值'] },
      grid: { left: 40, right: 52, top: 30, bottom: 24 },
      xAxis: { type: 'category', data: ds, ...AX },
      yAxis: { type: 'value', scale: true, ...AX },
      series: [
        { name: '总 Put/Call', type: 'line', data: sRaw, showSymbol: false, lineStyle: { color: t.gold, width: 1, type: 'dotted' }, itemStyle: { color: t.gold } },
        { name: '10 日均值', type: 'line', data: sMA, showSymbol: false, lineStyle: { color: t.ink, width: 1.8 }, itemStyle: { color: t.ink },
          markLine: { silent: true, symbol: 'none', label: { fontSize: 10, color: t.text },
            data: [{ yAxis: pcTh[0], lineStyle: { color: t.down, type: 'dashed' }, label: { formatter: '极低 ≤' + pcTh[0] } },
                   { yAxis: pcTh[1], lineStyle: { color: t.up, type: 'dashed' }, label: { formatter: '极高 ≥' + pcTh[1] } }] } }
      ]
    });
  } else if (pcChartEl) pcChartEl.style.display = 'none';
  if ($('pb-pc-note')) $('pb-pc-note').textContent = pc.note || '';

  /* 当前组合信号 */
  const sig = P.signals || {}, sCfg = sig.config || {}, cur = sig.current || {};
  const cSpxSig = cur.spx || {}, cNdxSig = cur.ndx || {};
  const sLb = { met: '已满足', unmet: '未满足', no_data: '数据未齐（暂停判定）' };
  if ($('pb-sig-box')) $('pb-sig-box').innerHTML =
    `<div class="sb-t">当前组合信号（SPX 视角）：${sLb[cSpxSig.status] || '数据未齐'} · NDX 视角：${sLb[cNdxSig.status] || '数据未齐'}</div>
     <div class="sb-b">${sCfg.desc || ''}。SPX 满足 ${cSpxSig.met_count ?? '—'}/${cSpxSig.enabled_count ?? '—'} 项（缺失 ${cSpxSig.missing_count || 0} 项）。规则：${sig.policy || ''}</div>`;
  const opTxt = o => ({ '>': '>', '>=': '≥', '<': '<', '<=': '≤', '↑': '上穿' }[o] || o || '—');
  const sigRows = [];
  [['spx', 'SPX'], ['ndx', 'NDX']].forEach(([k, lab]) => {
    (cur[k]?.items || []).forEach(it => {
      sigRows.push(`<tr><td>${lab}</td><td style="text-align:left">${it.label}</td><td>${it.value == null ? '—' : it.value}</td>
        <td style="text-align:left;color:var(--ink2)">${opTxt(it.op)} ${it.level}${it.unit || ''}</td><td>${pill(it.state, '已满足')}</td></tr>`);
    });
  });
  if ($('pb-sig-table')) $('pb-sig-table').innerHTML =
    '<tr><th>视角</th><th>启用条件</th><th>当前值</th><th>触发规则</th><th>单条状态</th></tr>' + sigRows.join('');
  const cat = sig.catalog || [];
  const btN = cat.filter(x => x.backtestable).length;
  if ($('pb-sig-cat')) $('pb-sig-cat').textContent =
    `条件库共 ${cat.length} 项（市场情绪 / 价格回撤 / 技术指标 / 波动率分位 / 市场宽度 / 市场压力），其中 ${btN} 项有 10 年日频历史可回测。` +
    '市场宽度、VIX/VIX3M 期限比、HY OAS、Put/Call 仅列扩展目录，未纳入默认组合，以保证当前信号与历史回测条件完全一致。';

  renderPbBacktest(P);
}

function renderPbBacktest(P) {
  P = P || PB_LAST;
  if (!P || !P.backtest) return;
  const B = P.backtest, results = B.results || {}, presets = B.presets || [];
  const isSpx = PB_BT_KEY !== 'ndx';
  const bS = $('pb-bt-btn-spx'), bN = $('pb-bt-btn-ndx');
  if (bS && bN) {
    bS.className = 'dbtn' + (isSpx ? ' dbtn-pri' : '');
    bN.className = 'dbtn' + (!isSpx ? ' dbtn-pri' : '');
    bS.onclick = () => { PB_BT_KEY = 'spx'; renderPbBacktest(); };
    bN.onclick = () => { PB_BT_KEY = 'ndx'; renderPbBacktest(); };
  }
  const sp = (B.span || {})[isSpx ? 'spx' : 'ndx'] || {};
  if ($('pb-bt-span')) $('pb-bt-span').textContent =
    `回测区间 ${sp.signal_start || '—'} → ${sp.end || '—'}（${sp.window_days || '—'} 个交易日；预热起点 ${sp.data_start || '—'}）`;

  const hKeys = ['21', '63', '126', '252'];
  const hLabels = { '21': '1 个月（21 交易日）', '63': '3 个月（63 交易日）', '126': '6 个月（126 交易日）', '252': '1 年（252 交易日）' };
  const hCell = s => {
    s = s || {};
    if (!s.n) return `<div>—</div><div style="font-size:11px;color:var(--ink3)">满期 n=0${s.pending_n ? ` · 未满 ${s.pending_n}` : ''}</div>`;
    return `<div><b class="${cls(s.median_pct)}">${sgn(s.median_pct)}${fmt(s.median_pct)}%</b> <span style="font-size:11px;color:var(--ink3)">中位</span></div>
      <div style="font-size:11px;color:var(--ink3)">均 ${sgn(s.avg_pct)}${fmt(s.avg_pct)}% · 上涨占比 ${fmt(s.win_pct, 1)}%</div>
      <div style="font-size:11px;color:var(--ink3)">n=${s.n}${s.pending_n ? ` · 未满剔除 ${s.pending_n}` : ''}</div>`;
  };
  const rows = presets.map(p => {
    const r = ((results[isSpx ? 'spx' : 'ndx']) || {})[p.key] || {};
    const m = r.max_dd_1y || {};
    return `<tr><td>${p.name}<div style="font-size:11px;font-weight:400;color:var(--ink3)">${p.mode === 'all' ? '全部满足' : `至少满足 ${p.min} 项`} · ${(r.first_trigger || '—')} ～ ${(r.last_trigger || '—')}</div></td>
      <td>${r.n_triggers ?? 0}</td>
      ${hKeys.map(k => `<td>${hCell((r.horizons || {})[k])}</td>`).join('')}
      <td><div>${m.n ? `<b>${fmt(m.avg_pct)}%</b> <span style="font-size:11px;color:var(--ink3)">均</span>` : '—'}</div>
        <div style="font-size:11px;color:var(--ink3)">${m.n ? `中位 ${fmt(m.median_pct)}% · ` : '满期 '}n=${m.n}${m.pending_n ? ` · 未满 ${m.pending_n}` : ''}</div></td></tr>`;
  }).join('');
  if ($('pb-bt-table')) {
    $('pb-bt-table').style.minWidth = '980px';
    $('pb-bt-table').innerHTML =
      `<tr><th>预设（去重后触发）</th><th>触发次数</th>${hKeys.map(k => `<th>${hLabels[k]}</th>`).join('')}<th>1 年最大续跌（跌幅幅度）</th></tr>` + rows;
  }
  const R = B.rules || {};
  if ($('pb-bt-note')) $('pb-bt-note').textContent =
    [R.price_basis, R.asset_vol_map && (isSpx ? R.asset_vol_map.spx : R.asset_vol_map.ndx), R.dedup, R.missing, R.maturity, R.max_dd, R.scope].filter(Boolean).join('；') +
    '。样本 <20 次的预设统计波动大，历史表现不代表未来收益。';
}

function renderAll(DATA) {
  LAST = DATA;
  refreshPalette();
  charts.forEach(c => c.dispose());
  charts = [];
  const t = TH();

  document.title = `美股与美债复盘仪表盘 · ${DATA.date_display || DATA.date}`;
  $('mh-date').textContent = DATA.date_display || DATA.date;
  $('mh-gen').textContent = (DATA.generated_at || '—').replace('T', ' ').slice(0, 19);
  $('mh-chips').innerHTML = (DATA.meta_chips || []).map(x => `<span class="chip">${x}</span>`).join('');
  $('caliber-notes').innerHTML = (DATA.notes || []).map(n => `<li>${n}</li>`).join('');

  /* ① 隔夜速览 */
  const idx = DATA.market?.indices || [];
  const cross = DATA.market?.cross || [];
  $('idx-cards').innerHTML = idx.map(c => `
    <div class="card">
      <div class="k"><span>${c.name}</span><span class="${cls(c.d1)} num">${sgn(c.d1)}${fmt(c.d1)}%</span></div>
      <div class="v num">${c.price != null ? c.price.toLocaleString('en-US') : '—'}</div>
      <div class="s num">5日 ${sgn(c.d5)}${fmt(c.d5)}% · 20日 ${sgn(c.d20)}${fmt(c.d20)}%</div>
      ${sparkline(c.spark)}
    </div>`).join('');
  $('cross-cards').innerHTML = cross.map(c => `
    <div class="card">
      <div class="k"><span>${c.name}</span><span class="${cls(c.d1)} num">${sgn(c.d1)}${fmt(c.d1)}%</span></div>
      <div class="v num">${fmt(c.price)}</div>
      <div class="s num">5日 ${sgn(c.d5)}${fmt(c.d5)}%</div>
      ${sparkline(c.spark)}
    </div>`).join('');
  const spx = idx.find(i => i.key === 'SPX') || {};
  const vix = cross.find(i => i.key === 'VIX') || {};
  const tenY = DATA.rates?.curve?.values?.[DATA.rates.curve.tenors.indexOf('10 Yr')];
  $('ov-summary').innerHTML =
    `标普500 收 <b>${fmt(spx.price)}</b>（${sgn(spx.d1)}${fmt(spx.d1)}%），VIX <b>${fmt(vix.price)}</b>` +
    `，美债10Y <b>${fmt(tenY)}%</b>（财政部曲线 ${DATA.rates?.curve?.date || '—'}）· ` +
    `数据为美东 ${DATA.date_display} 交易日。`;

  /* ② 板块热力 + 轮动 */
  const grid = DATA.sectors?.grid || [];
  $('heat-grid').innerHTML = grid.map(c => `
    <div class="cell" style="${heatColor(c.d1)}" data-ticker="${c.ticker}">
      <span class="cn">${c.name}</span>
      <span class="cp num">${sgn(c.d1)}${fmt(c.d1)}%</span>
    </div>`).join('');
  const tip = $('heat-tip');
  $('heat-grid').querySelectorAll('.cell').forEach(el => {
    const c = grid.find(g => g.ticker === el.dataset.ticker);
    el.addEventListener('mousemove', e => {
      tip.style.display = 'block';
      tip.style.left = (e.clientX + 14) + 'px';
      tip.style.top = (e.clientY + 14) + 'px';
      tip.innerHTML = `<b>${c.name} ${c.ticker}</b><br>5日 ${sgn(c.d5)}${fmt(c.d5)}% · 20日 ${sgn(c.d20)}${fmt(c.d20)}% · 60日 ${sgn(c.d60)}${fmt(c.d60)}%<br>RS20（对标普超额）${sgn(c.rs20)}${fmt(c.rs20)}pp`;
    });
    el.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
  });

  const roll = DATA.sectors?.roll;
  const rollChart = makeChart('ch-roll');
  if (rollChart && roll && roll.rows.length) {
    // 5 日累计用复利（管线已给 cum）；缺失时退化为累加，仅作排序兜底
    const rows = [...roll.rows].map(r => ({
      ...r, rank: r.cum != null ? r.cum : r.cells.reduce((a, v) => a + (v || 0), 0)
    })).sort((a, b) => b.rank - a.rank);
    const data = [];
    rows.forEach((r, y) => r.cells.forEach((v, x) => data.push([x, y, v])));
    rollChart.setOption({
      tooltip: { ...TIP, formatter: p => `${rows[p.value[1]].name} ${roll.dates[p.value[0]]}<br>${p.value[2] == null ? '—' : sgn(p.value[2]) + fmt(p.value[2]) + '%'}<br><span style="opacity:.7">5日累计（复利）${rows[p.value[1]].cum == null ? '—' : sgn(rows[p.value[1]].cum) + fmt(rows[p.value[1]].cum) + '%'}</span>` },
      grid: { left: 70, right: 20, top: 10, bottom: 30 },
      xAxis: { type: 'category', data: roll.dates.map(d => d.slice(5)), ...AX },
      yAxis: { type: 'category', data: rows.map(r => r.name), ...AX },
      visualMap: { min: -3, max: 3, calculable: false, orient: 'horizontal', left: 'center', bottom: 0,
        inRange: { color: [t.hm[0], t.hm[1], t.hm[2]] }, textStyle: { color: t.text } },
      series: [{ type: 'heatmap', data,
        label: { show: true, fontSize: 10, color: t.text, formatter: p => p.value[2] == null ? '—' : fmt(p.value[2], 1) },
        itemStyle: { borderColor: t.split, borderWidth: 1 } }]
    });
  }

  /* ③ 七巨头与 AI 科技股 */
  const ai = DATA.ai_tech || { mag7: [], stocks: [], themes: [] };
  $('theme-pills').innerHTML = ai.themes.map((th2, i) => `
    <span class="rank-pill">${['🥇', '🥈', '🥉'][i] || ''} ${th2.name}
      <b class="${cls(th2.d5)} num">${sgn(th2.d5)}${fmt(th2.d5)}%</b>
      <span style="color:var(--ink3)">/ 20日 ${sgn(th2.d20)}${fmt(th2.d20)}% · 20日上涨 ${th2.up20_count}/${th2.member_count}</span>
    </span>`).join('');
  const hot = ai.themes[0];
  if (hot) $('ai-summary').innerHTML =
    `近5日最热主线：<b>${hot.name}</b>（等权 ${sgn(hot.d5)}${fmt(hot.d5)}%，20日内 ${hot.up20_count}/${hot.member_count} 只上涨）。` +
    `七巨头 + 三条 AI 主线等权篮子，按近5日排序。`;

  const themeChart = makeChart('ch-themes');
  if (themeChart && ai.themes.length) {
    themeChart.setOption({
      tooltip: { ...TIP },
      legend: { textStyle: { color: t.text }, top: 0 },
      grid: { left: 60, right: 20, top: 30, bottom: 24 },
      xAxis: { type: 'category', data: ai.themes.map(x => x.name), ...AX },
      yAxis: { type: 'value', name: '%', ...AX },
      series: [
        { name: '近5日', type: 'bar', data: ai.themes.map(x => x.d5),
          itemStyle: { color: p => (p.value >= 0 ? t.up : t.down) } },
        { name: '近20日', type: 'bar', data: ai.themes.map(x => x.d20),
          itemStyle: { color: p => (p.value >= 0 ? 'rgba(212,76,71,.45)' : 'rgba(15,123,108,.45)') } }
      ]
    });
  }

  /* 七巨头 + AI 主线分节表（2026-12-23 用户要求）：
     12-04 曾精简为每主题 1 只龙头，但龙头不代表主题（12-22 半导体等权 20日 +4.72%，
     唯一展示的 NVDA 却 −18.25%）。恢复全部成员，按主题分四节，节头带主题等权读数；
     NVDA/MSFT 同时属七巨头，只在 AI 节出现一次并加「七巨头」标签。 */
  const themeNameOf = { semis: 'AI半导体', cloud: 'AI云与软件', infra: 'AI基建与电力' };
  const themeByKey = new Map((ai.themes || []).map(x => [x.key, x]));
  const aiStocks = ai.stocks || [];
  const aiTickers = new Set(aiStocks.map(c => c.ticker));
  const mag7Tickers = new Set((ai.mag7 || []).map(c => c.ticker));
  const byD5 = (a, b) => (b.d5 ?? -99) - (a.d5 ?? -99);
  const rowOf = c => `<tr>
      <td>${c.lead ? '<span style="color:var(--ink3)">★ </span>' : ''}${c.name} <span style="color:var(--ink3)">${c.ticker}</span></td>
      <td style="text-align:left">${[c.lead ? '龙头' : '', mag7Tickers.has(c.ticker) ? '七巨头' : ''].filter(Boolean).map(x => `<span class="theme-tag">${x}</span>`).join(' ') || '<span style="color:var(--ink3)">—</span>'}</td>
      <td class="num">${c.price != null ? c.price.toLocaleString('en-US') : '—'}</td>
      <td class="num ${cls(c.d1)}">${sgn(c.d1)}${fmt(c.d1)}%</td>
      <td class="num ${cls(c.d5)}">${sgn(c.d5)}${fmt(c.d5)}%</td>
      <td class="num ${cls(c.d20)}">${sgn(c.d20)}${fmt(c.d20)}%</td>
      <td class="num ${cls(c.d60)}">${sgn(c.d60)}${fmt(c.d60)}%</td>
      <td class="num ${cls(c.rs20)}">${sgn(c.rs20)}${fmt(c.rs20)}</td></tr>`;
  const grpOf = (name, hint) => `<tr class="ai-grp"><td colspan="8"><b>${name}</b><span class="hint">${hint}</span></td></tr>`;
  const themeKeys = Object.keys(themeNameOf).filter(k => aiStocks.some(c => c.theme === k))
    .concat([...new Set(aiStocks.map(c => c.theme))].filter(k => !(k in themeNameOf)));
  let tableHtml = '<tr><th>名称</th><th style="text-align:left">标签</th><th>收盘</th><th>1日</th><th>5日</th><th>20日</th><th>60日</th><th>RS20(pp)</th></tr>';
  themeKeys.forEach(k => {
    const th2 = themeByKey.get(k) || {};
    const rows = aiStocks.filter(c => c.theme === k).sort(byD5);
    const meta = th2.d5 != null
      ? `等权 5日 ${sgn(th2.d5)}${fmt(th2.d5)}% · 20日 ${sgn(th2.d20)}${fmt(th2.d20)}% · 20日上涨 ${th2.up20_count}/${th2.member_count} · 展示 ${rows.length}/${th2.member_count} 只`
      : `展示 ${rows.length} 只`;
    tableHtml += grpOf(th2.name || themeNameOf[k] || k, meta) + rows.map(rowOf).join('');
  });
  const pureMag7 = (ai.mag7 || []).filter(c => !aiTickers.has(c.ticker)).sort(byD5);
  if (pureMag7.length) {
    tableHtml += grpOf('七巨头（非 AI 主线）', `${pureMag7.length} 只 · 不属于三条 AI 主线`)
      + pureMag7.map(c => rowOf({ ...c, lead: false })).join('');
  }
  const uh = $('ai-unified-hint');
  if (uh) uh.textContent = `共 ${aiStocks.length + pureMag7.length} 只（AI 主线 ${aiStocks.length} 只 + 非主线七巨头 ${pureMag7.length} 只）· 按主题分节，节内按近5日涨跌排序 · ★ 龙头 · RS20 = 近20日相对标普500超额（pp）`;
  $('ai-unified-table').innerHTML = tableHtml;
  /* AI 产业链景气跟踪（2026-12-23） */
  renderAiValueChain(DATA.ai_value_chain, DATA.liquidity, t);

  /* ④ 美元流动性与风险偏好 */
  renderLiquidity(DATA.liquidity, t, DATA.structure, DATA.etf_ratios);
  /* ⑤ 结构判别与观察池 */
  renderStructure(DATA.structure, t);
  /* ⑥ 真实广度 · ETF 比值 · 估值 · 事件 */
  renderBreadthValuation(DATA, t);
  renderEtfRatios(DATA.etf_ratios, t);
  renderStockVal();
  /* ⑨ 通胀与实际利率 */
  renderInflation(DATA.inflation, t);
  /* ⑩ 原油与成品油结构 */
  renderOil(DATA.oil, t);
  /* ⑪ 冲击诊断 */
  renderShock(DATA.shock);
  renderChecklist(DATA.checklist);
  /* ⑪ 回调观察与信号验证 */
  renderPullback(DATA.pullback);

  /* ⑤ 收益率曲线 */
  const R = DATA.rates;
  if (R && R.curve) {
    const sp = R.spreads || {};
    $('spread-cards').innerHTML = `
      <div class="spread-card"><div class="sk">2s10s 利差</div>
        <div class="sv num ${cls(sp.s2s10)}">${sgn(sp.s2s10)}${fmt(sp.s2s10)}%</div>
        <div class="ss">10Y − 2Y · ${sp.inverted ? '倒挂中' : '正常（未倒挂）'}</div></div>
      <div class="spread-card"><div class="sk">3M10Y 利差</div>
        <div class="sv num ${cls(sp.s3m10)}">${sgn(sp.s3m10)}${fmt(sp.s3m10)}%</div>
        <div class="ss">10Y − 3M · 衰退预测的经典口径</div></div>
      <div class="spread-card"><div class="sk">曲线状态</div>
        <div class="sv">${sp.inverted ? '⚠️ 倒挂' : '正常'}</div>
        <div class="ss">${R.curve.date} · 财政部日度</div></div>`;
    $('curve-desc').innerHTML =
      `当前 2s10s = <b>${sgn(sp.s2s10)}${fmt(sp.s2s10)}%</b>（${sp.inverted ? '倒挂' : '未倒挂'}）。` +
      `正常情况下长端高于短端；倒挂往往预示衰退。短端体现政策意志，长端体现市场预期。`;

    const curveChart = makeChart('ch-curve');
    if (curveChart) {
      const mk = (label, c, color, width, dash) => c && ({
        name: label, type: 'line', data: c.values, smooth: true, showSymbol: true, symbolSize: 5,
        lineStyle: { color, width, type: dash || 'solid' }, itemStyle: { color }
      });
      curveChart.setOption({
        tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => v == null ? '—' : v + '%' },
        legend: { textStyle: { color: t.text }, top: 0 },
        grid: { left: 46, right: 20, top: 30, bottom: 24 },
        xAxis: { type: 'category', data: R.curve.tenors, boundaryGap: false, ...AX },
        yAxis: { type: 'value', name: '%', scale: true, ...AX },
        series: [
          mk('当日 ' + R.curve.date, R.curve, t.up, 2.4),
          mk('1周前', R.curve_1w, t.accent, 1.4),
          mk('1月前', R.curve_1m, t.gold, 1.4),
          mk('1年前', R.curve_1y, t.sub, 1.2, 'dashed'),
        ].filter(Boolean)
      });
    }

    /* 关键期限矩阵：当日/1周/1月/1年前 + 周变动 */
    const pick = (c, tenor) => {
      if (!c || !c.tenors) return null;
      const i = c.tenors.indexOf(tenor);
      return i >= 0 ? c.values[i] : null;
    };
    const keyTenors = ['1 Mo', '3 Mo', '6 Mo', '1 Yr', '2 Yr', '5 Yr', '10 Yr', '30 Yr'];
    const bpDiff = (a, b) => (a == null || b == null) ? null : Math.round((a - b) * 100);
    $('curve-table').innerHTML =
      '<tr><th>期限</th><th>当日</th><th>1周前</th><th>1月前</th><th>1年前</th><th>周变动</th></tr>' +
      keyTenors.map(tn => {
        const cur = pick(R.curve, tn), w = pick(R.curve_1w, tn), m = pick(R.curve_1m, tn), y = pick(R.curve_1y, tn);
        const d = bpDiff(cur, w);
        return `<tr><td>${tn.replace(' Mo', '个月').replace(' Yr', '年')}</td>
          <td class="num">${fmt(cur)}%</td><td class="num">${fmt(w)}%</td>
          <td class="num">${fmt(m)}%</td><td class="num">${fmt(y)}%</td>
          <td class="num ${cls(d)}">${d == null ? '—' : sgn(d) + d + 'bp'}</td></tr>`;
      }).join('');

    const histChart = makeChart('ch-hist');
    if (histChart && R.hist_10y?.length) {
      histChart.setOption({
        tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => v == null ? '—' : v + '%' },
        legend: { textStyle: { color: t.text }, top: 0 },
        grid: { left: 46, right: 20, top: 30, bottom: 24 },
        xAxis: { type: 'category', data: R.hist_10y.map(p => p[0]), ...AX },
        yAxis: { type: 'value', name: '%', scale: true, ...AX },
        series: [
          { name: '10Y', type: 'line', data: R.hist_10y.map(p => p[1]), showSymbol: false,
            lineStyle: { color: t.up, width: 1.6 }, itemStyle: { color: t.up } },
          { name: '2Y', type: 'line', data: R.hist_2y.map(p => p[1]), showSymbol: false,
            lineStyle: { color: t.accent, width: 1.4 }, itemStyle: { color: t.accent } }
        ]
      });
    }

    /* ⑥ 三因子 */
    const tp10 = R.term_premium10;
    $('factor-cards').innerHTML = `
      <div class="card"><div class="k"><span>名义 10Y</span></div>
        <div class="v num">${fmt(R.curve.values[R.curve.tenors.indexOf('10 Yr')])}%</div>
        <div class="s">财政部日度 · ${R.curve.date}</div></div>
      <div class="card"><div class="k"><span>实际利率（视角A）</span></div>
        <div class="v num">${fmt(R.real10)}%</div>
        <div class="s">10Y TIPS · 含实际回报预期与流动性/风险溢价</div></div>
      <div class="card"><div class="k"><span>盈亏平衡通胀（视角A）</span></div>
        <div class="v num">${fmt(R.breakeven10)}%</div>
        <div class="s">名义 − 实际 · 含通胀预期与风险溢价</div></div>
      <div class="card"><div class="k"><span>期限溢价（视角B）</span></div>
        <div class="v num">${tp10 ? sgn(tp10.value) + fmt(tp10.value) + '%' : '—'}</div>
        <div class="s">${tp10 ? 'NY Fed ACM · ' + tp10.date + ' · 不与前三项相加' : 'ACM 获取失败'}</div></div>`;
    const fh = R.factor_hist || {};
    const fc = makeChart('ch-factors');
    if (fc && fh.nominal?.length) {
      const dates = fh.nominal.map(p => p[0]);
      const lookup = arr => { const m = Object.fromEntries(arr || []); return dates.map(d => m[d] ?? null); };
      fc.setOption({
        tooltip: { ...TIP, trigger: 'axis', valueFormatter: v => v == null ? '—' : v + '%' },
        legend: { textStyle: { color: t.text }, top: 0 },
        grid: { left: 46, right: 20, top: 30, bottom: 24 },
        xAxis: { type: 'category', data: dates, ...AX },
        yAxis: { type: 'value', name: '%', scale: true, ...AX },
        series: [
          { name: '名义10Y', type: 'line', data: fh.nominal.map(p => p[1]), showSymbol: false, lineStyle: { color: t.ink, width: 1.8 }, itemStyle: { color: t.ink } },
          { name: '实际利率', type: 'line', data: lookup(fh.real), showSymbol: false, lineStyle: { color: t.accent, width: 1.4 }, itemStyle: { color: t.accent } },
          { name: '通胀预期', type: 'line', data: lookup(fh.breakeven), showSymbol: false, lineStyle: { color: t.gold, width: 1.4 }, itemStyle: { color: t.gold } }
        ]
      });
      // 归因：近 5 日变动最大的因子
      const chg = arr => (arr && arr.length >= 6) ? (arr[arr.length - 1][1] - arr[arr.length - 6][1]) : null;
      const moves = [['实际利率', chg(fh.real)], ['通胀预期', chg(fh.breakeven)]].filter(x => x[1] != null);
      if (moves.length) {
        moves.sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
        const [nm, mv] = moves[0];
        $('factor-desc').innerHTML =
          `视角 A 的近 5 日主导项：<b>${nm}</b>（${sgn(mv)}${(mv * 100).toFixed(0)}bp）。名义 = 实际 + 盈亏平衡是恒等式；` +
          `期限溢价（ACM ${tp10 ? sgn(tp10.value) + fmt(tp10.value) + '%' : '—'}）属视角 B 的模型分解，<b>不与前两项相加</b>。` +
          `${nm === '实际利率' ? '实际利率变动可能反映实际回报预期，也含流动性与风险溢价变化，需结合 TIPS 流动性观察。' : '盈亏平衡变动可能反映通胀预期，也含通胀风险溢价与流动性因素。'}`;
      }
    }
  }

  /* ⑦ 研判 */
  if (DATA.calls && DATA.calls.cards) {
    const au = DATA.calls.audit || {};
    const nMis = (au.number_mismatches || []).length;
    const mf = DATA.calls.macro_frame;
    const relCls = r => (r === '高' ? 'high' : (r === '低' || r === '无关') ? 'low' : 'mid');
    const ref = mf && mf.snapshot_ref;

    // 市场侧参考读数（2026-11-30，方案 A）：始终显示，与 macro_frame 是否存在无关。
    // 写「美股如何响应」时先看这四个数；它们只是客观读数，不做方向判定。
    const ix0 = (DATA.structure || {}).index || {};
    const bd0 = DATA.breadth || {};
    const cr0 = (DATA.liquidity || {}).credit || {};
    const sideParts = [];
    if (ix0.spread != null) sideParts.push(`等权−市值 <b class="${cls(ix0.spread)}">${sgn(ix0.spread)}${fmt(ix0.spread)}pp</b>`);
    if (bd0.adv_ratio != null) sideParts.push(`广度 <b>${fmt(bd0.adv_ratio)}%</b>（${bd0.universe_label || '—'}）`);
    if (ix0.sector_up != null) sideParts.push(`板块 <b>${ix0.sector_up}/${ix0.sector_total || 11}</b>`);
    if (cr0.hy_oas_chg20 != null) sideParts.push(`HY OAS 20日 <b class="${cls(cr0.hy_oas_chg20)}">${sgn(cr0.hy_oas_chg20)}${fmt(cr0.hy_oas_chg20, 0)}bp</b>`);
    const sideHtml = sideParts.length ? `
      <div class="mkt-side">
        <span class="mkt-k">市场侧参考</span>
        <span class="mkt-v">${sideParts.join('　·　')}</span>
        <span class="mkt-n">客观读数，不代做归因</span>
      </div>` : '';

    const mfHtml = mf ? `
      <div class="macro-frame">
        <div class="mf-row"><span class="mf-k">今日数据</span><span class="mf-v">${mf.new_info || ''}</span></div>
        <div class="mf-row"><span class="mf-k">美股如何响应</span><span class="mf-v">${mf.market_response || ''}</span></div>
        ${mf.relevance ? `<div class="mf-row"><span class="mf-k">今日相关性</span><span class="mf-v"><span class="mf-rel ${relCls(mf.relevance)}">${mf.relevance}</span></span></div>` : ''}
        ${ref ? `<div class="mf-src">宏观依据引用：${ref.site || '观澜'} ${ref.as_of ? String(ref.as_of).slice(0, 16).replace('T', ' ') : ''}${ref.confidence ? ` · 置信度 ${ref.confidence}` : ''}${ref.url ? ` · <a href="${ref.url}" target="_blank" rel="noopener">原页</a>` : ''}</div>` : ''}
      </div>` : '';
    $('calls-body').innerHTML = sideHtml + mfHtml +
      `${DATA.calls.generated_by === 'rules-v1' ? '<div class="mini" style="color:var(--ink3);margin:-6px 0 10px">本日研判为<b>规则模板</b>自动生成（未经模型判读）；数据与阈值可核对，观点性判断请以人工复盘为准。</div>' : ''}` +
      `${nMis ? `<div class="mini" style="color:var(--ink3);margin:-6px 0 10px">数字复核：正文有 ${nMis} 处与快照字段不一致（可能引用历史日期），明细见 calls.audit。</div>` : ''}` +
      `<div class="call-cards">${DATA.calls.cards.map(c => `
        <div class="call-card"><span class="cc-tag ${c.cls}">${c.tag}</span>${c.h ? `<span class="cc-h">${c.h}</span>` : ''}
        ${c.target ? `<span class="cc-h">作用于：${c.target}${c.horizon ? ` · ${c.horizon}` : ''}</span>` : ''}
        <div class="cc-t">${c.t}</div><div class="cc-b">${c.b}</div><div class="cc-e">${c.e}</div>
        ${c.expire ? `<div class="cc-e" style="color:var(--ink3)">退出条件：${c.expire}</div>` : ''}</div>`).join('')}</div>` +
      (DATA.calls.sig ? `<div class="sig-box"><div class="sb-t">${DATA.calls.sig.t}</div><div class="sb-b">${DATA.calls.sig.b}</div></div>` : '');
  }
}

/* 信号存档统计（2026-11-20）：只回答「信号方向与后续收益是否一致」，
   不等价于组合收益——不含交易成本与仓位幅度 */
function renderSignalStats(st) {
  const el = $('signal-stats');
  if (!el) return;
  if (!st || !st.total_records) { el.innerHTML = ''; return; }
  const grp = (k, label) => {
    const t = (st.by_cls || {})[k] || {};
    const t1 = t.t1, t5 = t.t5;
    if (!t1) return '';
    const s = v => `${v > 0 ? '+' : ''}${v}%`;
    return `<b>${label}</b> T+1 ${s(t1.avg)}（${t1.n} 条，下跌 ${t1.down_rate}%）` +
           (t5 ? ` · T+5 ${s(t5.avg)}（下跌 ${t5.down_rate}%）` : '');
  };
  const parts = [grp('reduce', 'reduce'), grp('watch', 'watch'), grp('over', 'over')].filter(Boolean);
  el.innerHTML = `<b>信号存档</b>：${st.total_records} 条（已结算 ${st.settled_records}）` +
    (parts.length ? `<br>${parts.join(' · ')}` : '') +
    `<br><span style="color:var(--ink3)">${st.note || ''}</span>`;
}

/* ══════════ 数据加载与日期导航 ══════════ */
const state = { dates: [], cur: null, cache: {} };

async function fetchJson(url) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 20000);
  try {
    const r = await fetch(url, { signal: ctrl.signal, cache: 'no-cache' });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.json();
  } finally { clearTimeout(timer); }
}

async function loadDate(dateKey) {
  $('db-status').textContent = '加载中…';
  try {
    if (!state.cache[dateKey])
      state.cache[dateKey] = await fetchJson(`./data/snapshots/${dateKey}.json`);
    state.cur = dateKey;
    renderAll(state.cache[dateKey]);
    syncNav();
    renderMacroContext();   // 「是否覆盖本页盘面」随快照日期变化，切日期要重算
    $('db-status').textContent = `${dateKey} · 共 ${state.dates.length} 个交易日`;
  } catch (e) {
    $('db-status').textContent = `加载失败：${e.message}`;
  }
}

function syncNav() {
  const i = state.dates.indexOf(state.cur);
  $('nav-prev').disabled = i >= state.dates.length - 1;
  $('nav-next').disabled = i <= 0;
  $('date-sel').value = state.cur;
}

/* ─── 宏观背景（观澜判断卡，同域 fetch） ───────────────────────────
   设计：只显示「已发布的读数」，失败的处置是整块隐藏——
   宁可不显示，也不显示上一期的判断让人误以为是今天的。 */
const MACRO_CARD_URL = 'https://evanyfm.github.io/macro-workstation-site/data/judgment-card.json';

let MACRO_CARD = null;   // 判断卡缓存：切日期只重算文案，不重复请求观澜

async function renderMacroContext() {
  const el = $('macro-context-block');
  if (!el) return;
  try {
    if (!MACRO_CARD) {
      MACRO_CARD = await fetchJson(`${MACRO_CARD_URL}?t=${Date.now()}`);
    }
    const card = MACRO_CARD;
    if (!card || !card.period) throw new Error('判断卡结构不符');
    const esc = (s) => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    // 2026-11-30 修正两处：
    // ① 原来用 UTC 当天与 dataAsOf 比较（北京 00:00–08:00 误判，且本页是上一交易日快照，
    //    与观澜数据日按设计就不相等，结论恒为「非同日」）。改为判断是否覆盖本页盘面。
    // ② 原来引用 `DATA.date`——`DATA` 只是 renderAll 的局部参数，不是全局，
    //    抛 ReferenceError 后被 catch 吞掉，整块静默消失（线上一直没显示）。
    //    改用 state.cur（loadDate 写入的快照日期），并把调用移到 loadDate 之后。
    const snapDate = (state.cur || '').replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3');
    const covers = !!(snapDate && card.dataAsOf && String(card.dataAsOf) >= snapDate);
    const liq = (card.layers || []).find(l => l.key === 'liquidity');
    const crd = (card.layers || []).find(l => l.key === 'credit');
    const prc = (card.layers || []).find(l => l.key === 'pricing');
    const fmtLayer = (l) => l && l.items.length ? l.items.slice(0, 3).map(i => `${i.name} ${i.value}`).join('　') : '—';
    const next = (card.nextCheck || [])[0];

    el.innerHTML = `
      <div class="mc">
        <div class="mc-h">
          <span class="mc-t">宏观背景</span>
          <span class="mc-src">观澜 ${esc(card.period)}${covers ? '（覆盖本页）' : '（未覆盖）'}</span>
          <a class="mc-link" href="${esc(card.sourceUrl)}" target="_blank" rel="noreferrer">查看依据</a>
        </div>
        <div class="mc-r"><span class="mc-k">本期判断</span><span class="mc-v">${esc(card.judgements?.[0] || '—')}${(card.judgements || []).length > 1 ? ` <span style="color:var(--ink3)">（共 ${card.judgements.length} 条，见原页）</span>` : ''}</span></div>
        <div class="mc-r"><span class="mc-k">数据状态</span><span class="mc-v">${covers
          ? `宏观读数 ${esc(card.dataAsOf)}，覆盖本页盘面 ${snapDate}——下方美股响应对本卡可比。`
          : `宏观读数停在 ${esc(card.dataAsOf)}，早于本页盘面 ${snapDate || '—'}——下方美股响应不与本卡对账。`}</span></div>
        <div class="mc-r"><span class="mc-k">三层读数</span><span class="mc-v">流动性 ${esc(fmtLayer(liq))}<br>信用 ${esc(fmtLayer(crd))}<br>定价 ${esc(fmtLayer(prc))}</span></div>
        <div class="mc-r"><span class="mc-k">下个验证点</span><span class="mc-v">${next ? esc(`${next.date}　${next.name}`) : '官方日程暂无'}</span></div>
        <div class="mc-n">${esc(card.validityNote || '')}</div>
      </div>`;
  } catch (e) {
    // 取不到就撤掉整块：不显示比显示旧数据安全。
    // 但必须留痕——静默清空会让「变量写错」这类 bug 长期不可见
    // （2026-11-30：DATA 未定义导致整块消失，线上跑了一整天没人发现）。
    console.warn('[macro-context]', e);
    el.innerHTML = '';
    el.dataset.state = 'unavailable';
  }
}

async function boot() {
  refreshPalette();
  /* 个股估值分位：独立文件、失败不影响主流程 */
  fetchJson('./data/stock-valuation.json')
    .then(d => { STOCK_VAL = d; renderStockVal(); })
    .catch(() => renderStockVal());
  try {
    const meta = await fetchJson('./data/dashboard-meta.json');
    state.dates = meta.dates || [];
    if (!state.dates.length) throw new Error('无快照');
    $('date-sel').innerHTML = state.dates.map(d => `<option value="${d}">${d}</option>`).join('');
    renderSignalStats(meta.signalStats);
    await loadDate(state.dates[0]);
    /* 宏观背景：依赖 state.cur 才能判断是否覆盖本页盘面，必须放在 loadDate 之后 */
    renderMacroContext();
  } catch (e) {
    $('db-status').textContent = `初始化失败：${e.message}`;
  }
}

$('nav-prev').addEventListener('click', () => {
  const i = state.dates.indexOf(state.cur);
  if (i < state.dates.length - 1) loadDate(state.dates[i + 1]);
});
$('nav-next').addEventListener('click', () => {
  const i = state.dates.indexOf(state.cur);
  if (i > 0) loadDate(state.dates[i - 1]);
});
$('nav-latest').addEventListener('click', () => loadDate(state.dates[0]));
$('date-sel').addEventListener('change', e => loadDate(e.target.value));
$('themeBtn').addEventListener('click', () =>
  applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark', true));

/* 主站日夜切换联动（同域 iframe） */
try {
  if (window.parent !== window && window.parent.document) {
    new MutationObserver(() => {
      const th = window.parent.document.documentElement.getAttribute('data-theme');
      if (th && th !== document.documentElement.dataset.theme) applyTheme(th, false);
    }).observe(window.parent.document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  }
} catch (e) { /* 跨域忽略 */ }

boot();
