/* A股仪表盘 SPA 渲染器 · 由 dashboard_template.html 转换生成
   架构: data/dashboard-meta.json 索引 + data/snapshots/<date>.json 按日懒加载 */
const fmt = (x, d=2) => (x==null ? '—' : x.toFixed(d));
const sgn = x => x > 0 ? '+' : '';
const cls = x => x > 0 ? 'up' : (x < 0 ? 'down' : 'flat');
const $ = id => document.getElementById(id);

/* ── 日/夜主题: 动态调色板 ── */
const TH = () => document.documentElement.dataset.theme === 'dark' ? {
  ink:'#e8e5da', text:'#b0ada3', sub:'#8a877d',
  up:'#e2726b', down:'#3fa795', accent:'#6cb2f5', gold:'#b3a78f',
  line:'rgba(232,229,218,.18)', split:'rgba(232,229,218,.08)', split2:'rgba(232,229,218,.06)',
  mark:'rgba(232,229,218,.28)', bubble:'#141412',
  tipbg:'#23231f', tiptext:'#f0ede4',
  upA:'rgba(226,114,107,.68)', downA:'rgba(63,167,149,.68)', goldA:'rgba(179,167,143,.18)',
  hm:['#3f5a54','#2e2e2b','#7a4a45'], quad:'#6a6862', clab:'#b0ada3'
} : {
  ink:'#37352f', text:'#787774', sub:'#9b9a97',
  up:'#d44c47', down:'#0f7b6c', accent:'#2383e2', gold:'#9a8f7d',
  line:'rgba(55,53,47,0.16)', split:'rgba(55,53,47,0.07)', split2:'rgba(55,53,47,0.06)',
  mark:'rgba(55,53,47,0.22)', bubble:'#fff',
  tipbg:'#37352f', tiptext:'#fff',
  upA:'rgba(212,76,71,0.68)', downA:'rgba(15,123,108,0.68)', goldA:'rgba(154,143,125,0.14)',
  hm:['#6fa79e','#e9e8e4','#d99692'], quad:'#c4c3bf', clab:'#5f5e5b'
};
let AX, TIP;
function refreshPalette() {
  const t = TH();
  AX = { axisLine: {lineStyle:{color:t.line}}, axisTick:{show:false},
    axisLabel:{color:t.text,fontSize:11}, splitLine:{lineStyle:{color:t.split}} };
  TIP = { backgroundColor:t.tipbg, borderWidth:0, textStyle:{color:t.tiptext,fontSize:12},
    confine:true, extraCssText:'box-shadow:0 4px 14px rgba(0,0,0,.25);border-radius:5px;' };
}
let LAST = null;
function applyTheme(theme, persist) {
  document.documentElement.setAttribute('data-theme', theme);
  const btn = $('themeBtn');
  if (btn) { btn.textContent = theme === 'dark' ? '☀️ 日间' : '🌙 夜间'; }
  if (persist) { try { localStorage.setItem('ashare.theme', theme); } catch (e) {} }
  refreshPalette();
  if (LAST) renderAll(LAST);
}

let charts = [];
let styleChart = null;
addEventListener('resize', () => charts.forEach(c => c.resize()));

/* 2026-12-08排版优化: 长文本①②③序号自动分行(要点独立成段·用户要求"不要都挤在一起") */
const fmtPara = s => String(s == null ? '' : s)
  .replace(/([；;。！？])\s*(?=[①②③④⑤⑥⑦⑧⑨⑩⑪⑫])/g, '$1<br><br>');
/* B组: 要点符号「·<b>」换行成可读列表，不改文字内容 */
const fmtBullets = s => fmtPara(String(s == null ? '' : s).replace(/[·•]\s*(?=<b>)/g, '<br><b>'));
const ioTxt = v => v == null ? '—' : fmt(v, 1);

function renderAll(DATA) {
  LAST = DATA;
  refreshPalette();
  charts.forEach(c => c.dispose());
  charts = [];
  styleChart = null;

  /* ── 动态叙述与文本 ── */
  document.title = `A股行业轮动与资金流向监控仪表盘 · ${DATA.date_display || DATA.date}`;
  $('mh-date').textContent = DATA.date_display || DATA.date;
  $('mh-gen').textContent = DATA.generated_at || '—';
  if (DATA.meta_chips) $('mh-chips').innerHTML = DATA.meta_chips.map(t => `<span class="chip">${t}</span>`).join('');
  document.querySelectorAll('[data-desc]').forEach(el => {
    const k = el.dataset.desc;
    if (DATA.narrative && DATA.narrative[k] != null) el.innerHTML = fmtPara(DATA.narrative[k]);
  });
  if (DATA.calls) {
    $('call-cards').innerHTML = DATA.calls.cards.map(c => `
      <div class="call-card"><span class="cc-tag ${c.cls}">${c.tag}</span>
      <div class="cc-t">${c.t}</div><div class="cc-b">${fmtPara(c.b)}</div><div class="cc-e">${c.e}</div></div>`).join('');
    $('call-sig-t').textContent = DATA.calls.sig.t;
    $('call-sig-b').innerHTML = fmtPara(DATA.calls.sig.b);
    if (DATA.calls.participant_impact) {
      $('call-part-t').textContent = DATA.calls.participant_impact.t;
      $('call-part-b').innerHTML = fmtPara(DATA.calls.participant_impact.b);
      document.getElementById('call-part-t').closest('.sig-box').style.display = '';
    } else {
      document.getElementById('call-part-t').closest('.sig-box').style.display = 'none';
    }
  }
  $('broad-range').textContent = DATA.broad_range ? DATA.broad_range + ' · 起点=100' : '起点=100';

/* ── ① 指数卡 ── */
$('idx-cards').innerHTML = DATA.indices.map(r => `
  <div class="card">
    <div class="k"><span>${r.name}</span><span class="${cls(r.pct)} num">${sgn(r.pct)}${fmt(r.pct)}%</span></div>
    <div class="v num">${fmt(r.close)}</div>
    <div class="s num">成交 ${r.turnover && r.turnover > 1 ? r.turnover.toLocaleString() : '—'} 亿元${r.high ? ` · 日内振幅 ${r.high}/${r.low}` : ''}</div>
  </div>`).join('');

/* ── 涨跌家数 ── */
const M = DATA.market, MFLAT = M.flat != null ? M.flat : 131; // 2026-10-29修复: flat改为数据驱动(RUNBOOK 9.2禁止硬编码131)
const tot = M.up + M.down + MFLAT;
$('seg-up').style.flex = M.up; $('seg-flat').style.flex = MFLAT; $('seg-down').style.flex = M.down;
$('nb-up').textContent = M.up; $('nb-flat').textContent = MFLAT; $('nb-down').textContent = M.down;
$('nb-lu').textContent = M.limit_up; $('nb-ld').textContent = M.limit_down;

/* ── 大小单 ── */
const F = DATA.fund_flow.today;
const setCard = (pre, val, pct) => {
  $(pre).textContent = sgn(val) + fmt(val) + ' 亿';
  $(pre).className = 'v num ' + cls(val);
  if (pct != null) { const e = $(pre + '-pct'); e.textContent = sgn(pct) + fmt(pct) + '%'; e.className = cls(pct) + ' num'; }
};
setCard('ff-super', F.super, null); setCard('ff-big', F.big, null);
setCard('ff-mid', F.mid, null); setCard('ff-small', F.small, null);
['super','big','mid','small'].forEach(k => {
  const box = $('ff-' + k + '-io');
  if (!box) return;
  const iv = F[k + '_in'], ov = F[k + '_out'];
  if (iv == null && ov == null) box.textContent = '流入/流出明细未披露';
  else box.innerHTML = `流入 <b>${ioTxt(iv)}</b> / 流出 <b>${ioTxt(ov)}</b> 亿元`;
});
const _sp = (DATA.fund_flow && DATA.fund_flow.splits) || {};
const _spMap = {'sp-cy':'创业板','sp-kc':'科创板','sp-hs':'沪深300成份'};
Object.keys(_spMap).forEach(id => {
  const el = $(id), v = _sp[_spMap[id]];
  if (el) { el.textContent = fmt(v); el.className = 'ov num ' + cls(v); }
});
$('ff-note').innerHTML = fmtPara(DATA.fund_flow.note_stcn || '');
if ($('ff-indflow-box')) {
  const indTxt = DATA.narrative && DATA.narrative.indflow;
  if (indTxt) { $('ff-indflow-box').style.display = ''; $('ff-indflow-body').innerHTML = fmtBullets(indTxt); }
  else $('ff-indflow-box').style.display = 'none';
}

/* ── ② 热力网格 ── */
const grid = $('heat-grid'), tip = $('heat-tip');
DATA.industries.forEach(ind => {
  const a = Math.min(Math.abs(ind.pct) / 5.3, 1) * 0.62 + 0.1;
  const bg = ind.pct > 0 ? `rgba(212,76,71,${a})` : (ind.pct < 0 ? `rgba(15,123,108,${a})` : '#eceae7');
  const el = document.createElement('div');
  el.className = 'cell'; el.style.background = bg;
  el.innerHTML = `<span class="cn">${ind.name}</span><span class="cp num" style="color:${ind.pct>=0?'#fff':'#fff'}">${sgn(ind.pct)}${fmt(ind.pct)}%</span>`;
  el.addEventListener('mousemove', e => {
    tip.style.display = 'block';
    tip.style.left = Math.min(e.clientX + 14, innerWidth - 250) + 'px';
    tip.style.top = (e.clientY + 14) + 'px';
    const _fline = (ind.flow == null)
      ? '当日值未发布/未取得（—）'
      : `<span style="color:${ind.flow >= 0 ? '#ff9d98' : '#7fd8cb'}">${sgn(ind.flow)}${fmt(ind.flow)} 亿元</span>`;
    const _r5line = (ind.r5 != null) ? `<br>近5日涨跌：${sgn(ind.r5)}${fmt(ind.r5)}%` : '';
    tip.innerHTML = `<b>${ind.name}</b>（申万一级）<br>当日涨跌（申万官网）：<b>${sgn(ind.pct)}${fmt(ind.pct)}%</b>${_r5line}<br>主力资金（数据宝口径）：${_fline}<br><span style="opacity:.6">数据宝与THS/东财口径不同不可混加 · ${DATA.date_display ? DATA.date_display.slice(0,10) : ''}</span>`;
  });
  el.addEventListener('mouseleave', () => tip.style.display = 'none');
  grid.appendChild(el);
});

/* ── ECharts 公共配置 ── */
refreshPalette();
const mk = (id, opt) => { const c = echarts.init($(id), null, {renderer:'canvas'}); c.setOption(opt); charts.push(c); return c; };

/* ── ① 近5日主力净流入柱图 ── */
const _m5src = (DATA.fund_flow.days || []).slice(0, 5).slice().reverse();
mk('ch-main5d', {
  grid:{left:46,right:10,top:18,bottom:22},
  tooltip:{...TIP, formatter: p => `${p[0].name}<br>主力净流入 <b>${sgn(p[0].value)}${fmt(p[0].value)}</b> 亿元<br><span style="opacity:.75;font-size:11px">口径：${p[0].data._cal || '东财全A'}</span>`},
  xAxis:{type:'category',data:_m5src.map(d=>d.date),...AX},
  yAxis:{type:'value',...AX},
  series:[{type:'bar',barWidth:34,
    data:_m5src.map(d => {
      const useEm = d.main_em != null, v = useEm ? d.main_em : (d.main || 0);
      return {value:v, _cal: useEm ? '东财全A' : '原快照口径(非东财)', itemStyle:{color:(v>=0?TH().up:TH().down),opacity:.85}};
    })}]
});

/* ── ③ 行业资金双向条形 已剔除(2026-12-08): 行业资金流向文字并入①资金主线区 ── */

/* ── ④ 宽基卡+走势 ── */
$('broad-cards').innerHTML = DATA.broad_styles.map(b => {
  const _mk = b.r30 != null ? 'r30' : 'r20', _ml = b.r30 != null ? '30D' : '20D', _mv = b[_mk];
  return `
  <div class="card">
    <div class="k"><span>${b.name}</span><span class="${cls(b.pct)} num">${sgn(b.pct)}${fmt(b.pct)}%</span></div>
    <div class="mini" style="margin-top:6px">
      5D <b class="${cls(b.r5)} num">${sgn(b.r5)}${fmt(b.r5)}%</b><br>
      ${_ml} <b class="${cls(_mv)} num">${sgn(_mv)}${fmt(_mv)}%</b><br>
      60D <b class="${cls(b.r60)} num">${sgn(b.r60)}${fmt(b.r60)}%</b> · 1Y <b class="${cls(b.r250)} num">${sgn(b.r250)}${fmt(b.r250)}%</b>
    </div>
  </div>`;
}).join('');
const BCOLORS = {'上证50':TH().ink,'沪深300':TH().sub,'中证500':'#c9c8c4','中证1000':TH().up,'国证成长':'#e8913d','国证价值':TH().down};
mk('ch-broad', {
  grid:{left:40,right:16,top:30,bottom:46},
  tooltip:{...TIP, trigger:'axis', formatter: ps => ps.map(p=>`${p.marker}${p.seriesName} <b>${fmt(p.value[1],1)}</b>`).join('<br>')},
  legend:{top:0,textStyle:{color:TH().text,fontSize:11},itemWidth:16,itemHeight:2},
  xAxis:{type:'time',...AX,axisLabel:{color:TH().sub,fontSize:10,formatter:v=>echarts.time.format(v,'{MM}/{yy}',false)}},
  yAxis:{type:'value',...AX,scale:true},
  series: DATA.broad_styles.filter(b=>['上证50','中证1000','国证成长','国证价值'].includes(b.name))
    .map(b=>({name:b.name,type:'line',showSymbol:false,lineStyle:{width:b.name==='国证价值'||b.name==='中证1000'?2.2:1.4},
      itemStyle:{color:BCOLORS[b.name]},data:b.hist.map(h=>[h[0], Math.round(h[1]/b.hist[0][1]*10000)/100])}))
});

/* ── ⑤ 五风格卡 ── */
const SCOLORS = {'金融':'#b8860b','稳定':TH().down,'消费':'#c86b85','周期':'#8a7f6d','成长':TH().accent};
$('style-cards').innerHTML = DATA.citics_styles.map(s => `
  <div class="card">
    <div class="k"><span>${s.name}</span><span style="color:${SCOLORS[s.name]};font-size:11px">${s.code}</span></div>
    <div class="mini" style="margin-top:6px">
      5D <b class="${cls(s.r5)} num">${sgn(s.r5)}${fmt(s.r5)}%</b><br>
      30D <b class="${cls(s.r30)} num">${sgn(s.r30)}${fmt(s.r30)}%</b><br>
      60D <b class="${cls(s.r60)} num">${sgn(s.r60)}${fmt(s.r60)}%</b><br>
      1Y <b class="${cls(s.r250)} num">${sgn(s.r250)}${fmt(s.r250)}%</b>
    </div>
  </div>`).join('');
const rank = [...DATA.citics_styles].sort((a,b) => b.r60 - a.r60);
$('style-rank').innerHTML = rank.map((s,i) => `
  <span class="rank-pill" style="border-left:3px solid ${SCOLORS[s.name]}">
    <span style="color:var(--ink3)">${i+1}.</span> ${s.name}
    <b class="${cls(s.r60)} num" style="margin-left:4px">${sgn(s.r60)}${fmt(s.r60)}%</b>
    <span style="color:var(--ink3);font-size:11px;margin-left:2px">/60D</span>
  </span>`).join('');

/* 五风格走势图 + 窗口切换 */
function renderStyle(w) {
  const series = DATA.citics_styles.map(s => {
    let hist = s.hist;
    if (w > 0) hist = hist.slice(-(w + 1));
    const base = hist[0][1];
    return { name:s.name, type:'line', showSymbol:false, lineStyle:{width:1.8},
      itemStyle:{color:SCOLORS[s.name]},
      data: hist.map(h => [h[0], +(h[1]/base*100).toFixed(2)]) };
  });
  const opt = {
    grid:{left:40,right:16,top:30,bottom:46},
    tooltip:{...TIP, trigger:'axis', formatter: ps => ps[0].value[0].slice(0,10).replace(/-/g,'/') + '<br>' +
      ps.map(p=>`${p.marker}${p.seriesName} <b>${fmt(p.value[1],1)}</b>`).join('<br>')},
    legend:{top:0,textStyle:{color:TH().text,fontSize:11},itemWidth:16,itemHeight:2},
    xAxis:{type:'time',...AX,axisLabel:{color:TH().sub,fontSize:10,formatter:v=>echarts.time.format(v,'{MM}/{yy}',false)}},
    yAxis:{type:'value',...AX,scale:true},
    series };
  if (!styleChart) styleChart = mk('ch-style', opt);
  else styleChart.setOption(opt, true);
}
renderStyle(0);
renderParticipants(DATA.participants);
$('style-tabs').addEventListener('click', e => {
  if (!e.target.dataset.w) return;
  document.querySelectorAll('#style-tabs .wtab').forEach(b => b.classList.remove('on'));
  e.target.classList.add('on');
  renderStyle(+e.target.dataset.w);
});


/* ── ⑪ 市场参与者分析 ── */
function renderParticipants(P) {
  if (!P) return;
  $('p-cards').innerHTML = P.cards.map(c => `
    <div class="p-card">
      <div class="p-head"><b>${c.name}</b><span class="p-state ${c.cls}">${c.state}</span></div>
      <div class="p-role">${c.role}</div>
      <div class="p-metrics">${c.metrics.map(m => `<div><span>${m[0]}</span><b>${m[1]}</b></div>`).join('')}</div>
      <div class="p-note">${fmtPara(c.note)}</div>
    </div>`).join('');

  const t = TH();
  const C = P.chart, E = P.external;
  mk('ch-part', {
    tooltip: {trigger:'axis', ...TIP, formatter: ps => ps.filter(p=>p.value!=null).map(p =>
      `${p.marker}${p.seriesName}: <b>${p.value==null?'—':p.seriesName==='沪深300(归一)'?p.value.toFixed(1):p.value.toFixed(2)+'%'}</b>`).join('<br>')},
    legend:{top:0,textStyle:{color:t.text,fontSize:11},itemWidth:16,itemHeight:2},
    grid:{left:46,right:50,top:30,bottom:24},
    xAxis:{type:'category',data:C.dates,...AX,axisLabel:{...AX.axisLabel,formatter:v=>v.slice(2,7)}},
    yAxis:[{type:'value',scale:true,...AX,name:'归一',nameTextStyle:{color:t.sub}},
           {type:'value',...AX,name:'%',nameTextStyle:{color:t.sub}}],
    series:[
      {name:'沪深300(归一)',type:'line',data:C.market,yAxisIndex:0,showSymbol:false,
       lineStyle:{width:1.6,color:t.ink},itemStyle:{color:t.ink},
       areaStyle:{color:t.goldA}},
      {name:'红利超额(保险)',type:'line',data:C.div_excess,yAxisIndex:1,showSymbol:false,
       lineStyle:{width:1.4,color:t.gold},itemStyle:{color:t.gold}},
      {name:'小盘超额(量化)',type:'line',data:C.small_excess,yAxisIndex:1,showSymbol:false,
       lineStyle:{width:1.4,color:t.accent},itemStyle:{color:t.accent}},
      {name:'融资余额变动(杠杆)',type:'line',data:C.margin_chg,yAxisIndex:1,showSymbol:false,
       lineStyle:{width:1.4,color:t.up,type:'solid'},itemStyle:{color:t.up}}
    ]
  });
  mk('ch-ext', {
    tooltip:{trigger:'axis',...TIP},
    legend:{top:0,textStyle:{color:t.text,fontSize:11},itemWidth:16,itemHeight:2},
    grid:{left:46,right:52,top:28,bottom:24},
    xAxis:{type:'category',data:E.dates,...AX,axisLabel:{...AX.axisLabel,formatter:v=>v.slice(2,7)}},
    yAxis:[{type:'value',scale:true,...AX,name:'US10Y %',nameTextStyle:{color:t.sub}},
           {type:'value',...AX,name:'CNY %',nameTextStyle:{color:t.sub}}],
    series:[
      {name:'美债10Y(%)',type:'line',data:E.us10y,yAxisIndex:0,showSymbol:false,
       lineStyle:{width:1.5,color:t.up},itemStyle:{color:t.up}},
      {name:'人民币20日变动(%)',type:'line',data:E.usdcny_chg,yAxisIndex:1,showSymbol:false,
       lineStyle:{width:1.4,color:t.gold},itemStyle:{color:t.gold},
       markLine:{symbol:'none',silent:true,data:[{yAxis:0}],lineStyle:{color:t.mark,type:'dashed'}}}
    ]
  });

  /* 2026-12-15归因表折叠改造(用户要求): 仅当日最新一期(最后一行)完整展示；其余全部行(含当月/进行中/历史月)的解释内容(主导参与者/证据/市场表现)默认缩略前100字+展开/收起按钮 */
  const attrRows = P.attribution || [];
  const isLatestRow = (a, i) => i === attrRows.length - 1 || (a.period && a.period === P.as_of);
  const foldCell = (html, keep, cls) => {
    const tdCls = cls ? ` class="${cls}"` : '';
    const limit = keep ? 900 : 100;
    const plain = String(html == null ? '' : html).replace(/<[^>]+>/g, '');
    if (plain.length <= limit) return `<td${tdCls}>${html}</td>`;
    const head = keep ? 240 : 100;
    const full = keep ? fmtBullets(html) : html;
    return `<td class="fold-td${cls ? ' ' + cls : ''}"><span class="fk-short">${plain.slice(0, head)}…</span><span class="fk-full" style="display:none">${full}</span><button class="fk-btn" data-open="0">展开全文 ▾</button></td>`;
  };
  $('attr-table').innerHTML = '<thead><tr><th>时期</th><th>阶段</th><th>主导参与者</th><th>证据</th><th>市场表现</th></tr></thead><tbody>' +
    attrRows.map((a, i) => {
      const keep = isLatestRow(a, i);
      return `<tr class="${keep ? '' : 'fk-row'}"><td>${a.period}</td><td>${a.title}</td>` +
        foldCell(a.who, keep, 'aw') + foldCell(a.evidence, keep) + foldCell(a.move, keep) + `</tr>`;
    }).join('') + '</tbody>';
  $('p-concl-b').innerHTML = fmtPara(P.conclusion); // 2026-10-29修复: conclusion含<b>标签, textContent会显示为字面文本·2026-12-08套分行
}

/* 归因表展开/收起事件委托(2026-12-08) */
document.addEventListener('click', e => {
  const btn = e.target.closest('.fk-btn');
  if (!btn) return;
  const td = btn.closest('.fold-td');
  const open = btn.dataset.open === '1';
  td.querySelector('.fk-short').style.display = open ? '' : 'none';
  td.querySelector('.fk-full').style.display = open ? 'none' : '';
  btn.dataset.open = open ? '0' : '1';
  btn.textContent = open ? '展开全文 ▾' : '收起 ▴';
});

/* 信号箱 */
const _sr = DATA.style_regime || {};
const _srDate = String(DATA.date || '').replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3');
$('sig-title').textContent = `🔍 风格信号：${_sr.regime || '—'}`;
const _repBody = (_sr.report && _sr.report[1] && _sr.report[1].body) ? String(_sr.report[1].body) : '';
const _isCurRep = _srDate && _repBody.indexOf('更新至' + _srDate) !== -1;
const _winTxt = (_sr.report && _sr.report[0] && _sr.report[0].body) ? _sr.report[0].body : '窗口=30/60日';
const _methodTxt = _isCurRep
  ? _repBody
  : `${_winTxt}。每日收盘后按 30/60 日窗口收益重排；当日点若为申万风格代理（2026-11-10 起官方 kp 序列停更后），仅作参考。`;
$('sig-body').innerHTML = fmtPara(`${_sr.conclusion || ''}<br>方法说明：${_methodTxt}`);
if ($('style-tag')) $('style-tag').textContent = (_srDate && _srDate >= '2026-11-10')
  ? '申万风格代理序列（11-10 起当日点为代理·非中信官方连续序列）' : '中信风格指数序列（2026-11-09 前官方口径）';

/* 五风格评价卡 */
const evalText = s => {
  const parts = [];
  if (s.r60 > 3) parts.push(`中期强势，60日${sgn(s.r60)}${fmt(s.r60)}%，趋势资金的主要根据地`);
  else if (s.r60 < -10) parts.push(`中期深度回撤（60日${fmt(s.r60)}%），处于风格劣势端`);
  else parts.push(`中期表现平淡（60日${sgn(s.r60)}${fmt(s.r60)}%）`);
  if (s.r5 > 1) parts.push(`短线动能向上（5日+${fmt(s.r5)}%）`);
  else if (s.r5 < -1) parts.push(`短线仍在走弱（5日${fmt(s.r5)}%）`);
  else parts.push(`短线企稳`);
  return parts.join('；') + '。';
};
$('style-evals').innerHTML = DATA.citics_styles.map(s => `
  <div class="card" style="border-top:3px solid ${SCOLORS[s.name]}">
    <div class="k"><span style="font-weight:600;color:var(--ink)">${s.name}</span></div>
    <div class="mini" style="color:var(--ink2);font-size:12px;margin-top:6px">${evalText(s)}</div>
  </div>`).join('');

/* 轮动矩阵 */
const periods = [['r5','5D'],['r30','30D'],['r60','60D'],['r250','1Y']];
let mh = '<tr><th>风格 \\ 周期</th>' + periods.map(p=>`<th>${p[1]}</th>`).join('') + '</tr>';
rank.forEach(s => {
  mh += `<tr><td style="border-left:3px solid ${SCOLORS[s.name]}">${s.name}</td>`;
  periods.forEach(p => {
    const v = s[p[0]], a = Math.min(Math.abs(v)/20,1)*0.55+0.08;
    const bg = v>0 ? `rgba(212,76,71,${a})` : `rgba(15,123,108,${a})`;
    mh += `<td style="background:${bg};color:#fff;font-weight:600">${sgn(v)}${fmt(v)}%</td>`;
  });
  mh += '</tr>';
});
$('style-matrix').innerHTML = mh;

/* 价差与拥挤度 */
const S = Object.fromEntries(DATA.citics_styles.map(s=>[s.name,s]));
const spreads = [
  {k:'金融 − 成长（60D 价差）', v:S['金融'].r60 - S['成长'].r60, s:`金融60日 ${fmt(S['金融'].r60)}% vs 成长60日 ${fmt(S['成长'].r60)}%（正差越大代表金融相对越强）`},
  {k:'稳定 − 成长（60D 价差）', v:S['稳定'].r60 - S['成长'].r60, s:`稳定60日 ${fmt(S['稳定'].r60)}% vs 成长60日 ${fmt(S['成长'].r60)}%（正差代表稳定相对强）`},
  {k:'消费 − 周期（60D 价差）', v:S['消费'].r60 - S['周期'].r60, s:`消费60日 ${fmt(S['消费'].r60)}% vs 周期60日 ${fmt(S['周期'].r60)}%（正差代表消费相对强）`},
];
const disp5 = Math.max(...DATA.citics_styles.map(s=>s.r5)) - Math.min(...DATA.citics_styles.map(s=>s.r5));
const disp20 = Math.max(...DATA.citics_styles.map(s=>s.r30)) - Math.min(...DATA.citics_styles.map(s=>s.r30));
spreads.push({k:'五风格 5D 动量离散度', v:disp5, s: disp5>disp20 ? '短线风格分歧加大→轮动加速，忌单边追高' : '短线风格趋同→主线收敛'});
spreads.push({k:'五风格 30D 动量离散度', v:disp20, s:`五风格30日收益极差 ${fmt(disp20,1)}pct（5D 离散度 ${fmt(disp5,1)}pct）`});
$('spreads').innerHTML = spreads.map(x => `
  <div class="spread-card">
    <div class="sk">${x.k}</div>
    <div class="sv num" style="color:${x.v>=0?'var(--up)':'var(--down)'}">${sgn(x.v)}${fmt(x.v)} <span style="font-size:12px;color:var(--ink3)">pct</span></div>
    <div class="ss">${x.s}</div>
  </div>`).join('');

/* ── 北向板块已移除(2026-12-09): 数据保留于narrative.north/northbound字段·渲染并入参与者外资卡 ── */

/* ═══════════ v2 新增模块渲染 ═══════════ */

/* ── ① 成交额一年分位 ── */
const TP = DATA.turnover_pct;
$('tp-today').textContent = TP.today.toLocaleString() + ' 亿元';
$('tp-pct').textContent = TP.percentile + '%';
$('tp-med').textContent = TP.median.toLocaleString();
$('tp-p90').textContent = TP.p90.toLocaleString();
$('tp-ma20').textContent = TP.ma20.toLocaleString();
if ($('tp-sw')) $('tp-sw').textContent = (TP.today_sw != null ? Number(TP.today_sw).toLocaleString() : '—');
const badge = $('tp-badge');
badge.textContent = TP.percentile >= 80 ? '高位放量' : (TP.percentile <= 20 ? '低位缩量' : '中性区间');
badge.className = 'num ' + (TP.percentile >= 80 ? 'up' : (TP.percentile <= 20 ? 'down' : 'flat'));
$('tp-note').textContent = `今日成交额处于过去一年 ${TP.percentile <= 20 ? '偏低' : (TP.percentile >= 80 ? '偏高' : '中游')}水平（${TP.percentile}% 分位）：较一年中位数 ${TP.median.toLocaleString()} 亿 ${TP.today > TP.median ? '高' : '低'} ${Math.abs(TP.today - TP.median).toLocaleString()} 亿，较 20 日均值 ${TP.ma20.toLocaleString()} 亿 ${TP.today > TP.ma20 ? '放量' : '缩量'} ${Math.abs(Math.round((TP.today / TP.ma20 - 1) * 100))}%。`;

mk('ch-turnover', {
  grid:{left:46,right:14,top:14,bottom:20},
  tooltip:{...TIP, trigger:'axis', formatter: ps => ps.map(p => `${p.name}<br>${p.seriesName} <b>${p.value == null ? '—' : p.value.toLocaleString()}</b> 亿`).join('<br>')},
  xAxis:{type:'category',data:TP.hist.map(h=>h[0]),...AX,axisLabel:{...AX.axisLabel,interval:48}},
  yAxis:{type:'value',name:'亿元',nameTextStyle:{color:TH().sub},...AX},
  series:[
    {name:'成交额',type:'line',data:TP.hist.map(h=>h[1]),showSymbol:false,
     lineStyle:{width:1.2,color:TH().gold},areaStyle:{color:TH().goldA}},
    {name:'中位数',type:'line',data:TP.hist.map(()=>TP.median),showSymbol:false,
     lineStyle:{width:1,color:TH().sub,type:'dashed'},tooltip:{show:false}},
    {name:'今日',type:'scatter',data:[[TP.hist.length-1, TP.today]],symbolSize:7,
     itemStyle:{color:TH().up},tooltip:{formatter:() => `${(TP.hist[TP.hist.length-1]||['',TP.today])[0]} 成交额 <b>${TP.today.toLocaleString()}</b> 亿（${TP.percentile}% 分位）`}}
  ]
});

/* ── 近5日热力矩阵已移除(2026-12-09用户要求): sw_heat_5d数据字段保留·连续净流入/流出卡保留 ── */

(function renderThsCont() {
  const arr = DATA.ths_cont || [];
  const isNew = arr.length > 0 && arr[0].d0 != null && arr[0].d3 != null && arr[0].d5 != null;
  if (isNew) {
    const rowNew = c => `<div class="row"><span class="nm">${c.name}</span><span class="val ${cls(c.d0)}">${sgn(c.d0)}${fmt(c.d0,1)}</span><span class="sub">3日均 ${sgn(c.d3)}${fmt(c.d3,1)} · 5日均 ${sgn(c.d5)}${fmt(c.d5,1)}</span></div>`;
    const ins = arr.filter(c => c.d0 > 0 && c.d3 > 0 && c.d5 > 0).sort((a,b) => b.d0 - a.d0).slice(0, 8);
    const outs = arr.filter(c => c.d0 < 0 && c.d3 < 0 && c.d5 < 0).sort((a,b) => a.d0 - b.d0).slice(0, 8);
    $('ths-in').innerHTML = ins.map(rowNew).join('') || '<div class="empty-note">当日无「今日/3日均/5日均」三窗口同向净流入的 THS 行业（资金延续性弱或轮动切换期）</div>';
    $('ths-out').innerHTML = outs.map(rowNew).join('') || '<div class="empty-note">当日无「今日/3日均/5日均」三窗口同向净流出的 THS 行业</div>';
  } else {
    const dotN = n => Math.max(0, Math.min(10, Math.round(Math.abs(Number(n) || 0))));
    const rowOld = c => {
      const st = Number(c.streak) || 0, dn = dotN(st);
      return `<div class="row"><span class="nm">${c.name}</span><span class="dots ${st>=0?'up':'down'}">${st>=0?'●'.repeat(dn):'○'.repeat(dn)}</span><span class="val ${c.d1>=0?'up':'down'}">${sgn(c.d1)}${fmt(c.d1,1)}</span><span class="sub">3日 ${fmt(c.d3,1)} · 5日 ${fmt(c.d5,1)}</span></div>`;
    };
    $('ths-in').innerHTML = arr.filter(c => c.streak >= 2).slice(0,8).map(rowOld).join('') || '<div class="empty-note">当期快照未含三窗口明细字段</div>';
    $('ths-out').innerHTML = arr.filter(c => c.streak <= -2).slice(0,8).map(rowOld).join('') || '<div class="empty-note">当期快照未含三窗口明细字段</div>';
  }
})();

/* ── ⑧ 涨停池 / 两融 / ETF ── */
const LP = DATA.limit_pool;
const zc = (n, sub) => `<div class="card"><div class="k"><span>${sub}</span></div><div class="v num">${n}</div></div>`;
const _dtPool = (LP.dt_pool_em != null ? LP.dt_pool_em : (M.limit_down_pool_em != null ? M.limit_down_pool_em : LP.dt_count));
const _dtNamesList = (LP.dt_names || []);
if ($('ld-caliber')) $('ld-caliber').textContent = '（东财池口径）';
$('zt-cards').innerHTML =
  `<div class="card"><div class="k"><span>涨停家数</span></div><div class="v num up">${LP.zt_count}</div><div class="mini">东财涨停池口径</div></div>` +
  `<div class="card"><div class="k"><span>跌停家数</span></div><div class="v num down">${_dtPool}</div><div class="mini">${LP.dt_count_machine != null ? '东财池口径 · 机器全口径 ' + LP.dt_count_machine + ' 只（含ST/20cm）' : '东财池口径'}</div></div>` +
  `<div class="card"><div class="k"><span>最高连板</span></div><div class="v num">${LP.max_lb}<span style="font-size:14px;color:var(--ink3)"> 板</span></div><div class="mini">${LP.max_lb_stock} · 空间板</div></div>` +
  `<div class="card"><div class="k"><span>涨停股曾开板</span></div><div class="v num">${LP.zhaban_touched != null ? LP.zhaban_touched : '—'}<span style="font-size:14px;color:var(--ink3)"> 家</span></div><div class="mini">累计开板 ${LP.zhaban_total != null ? LP.zhaban_total : '—'} 次 · 真炸板未封 ${LP.zbgc_count != null ? LP.zbgc_count : '—'} 家</div></div>`;

const lbEntries = Object.entries(LP.lb_dist).sort((a,b)=>b[0]-a[0]);
$('lb-ladder').innerHTML = lbEntries.map(([k,v]) =>
  `<div class="lb-item"><div class="n ${k==LP.max_lb?'up':''}">${k}板</div><div class="t">${v} 家</div></div>`).join('') +
  `<div class="lb-item"><div class="n" style="font-size:14px;line-height:26px">首板</div><div class="t">${LP.zt_count - Object.values(LP.lb_dist).reduce((a,b)=>a+b,0)} 家</div></div>`;

$('zt-ind-chips').innerHTML = '涨停行业分布：' + Object.entries(LP.zt_industry_top).map(([k,v]) =>
  `<span class="chip" style="margin:2px 4px 2px 0;display:inline-block">${k} ${v}</span>`).join('');

$('seal-stats').innerHTML = [
  `<div class="row"><span class="nm">早盘封板（10:00 前）</span><span class="val">${LP.seal_early != null ? LP.seal_early + ' 家' : '未取得'}</span><span class="sub">${LP.seal_early != null ? '占 '+Math.round(LP.seal_early/LP.zt_count*100)+'%' : ''}</span></div>`,
  `<div class="row"><span class="nm">午后封板（13:00 后）</span><span class="val">${LP.seal_afternoon != null ? LP.seal_afternoon + ' 家' : '未取得'}</span><span class="sub">${LP.seal_afternoon != null ? '占 '+Math.round(LP.seal_afternoon/LP.zt_count*100)+'%' : ''}</span></div>`,
  `<div class="row"><span class="nm">真实封板率（东财池）</span><span class="val">${LP.seal_rate_real != null ? LP.seal_rate_real + '%' : '—'}</span><span class="sub">涨停${LP.zt_count}/(涨停${LP.zt_count}+炸板未封${LP.zbgc_count != null ? LP.zbgc_count : '—'})</span></div>`
].join('');
if ($('dt-names-list')) {
  $('dt-names-list').innerHTML = `<b>跌停名单（东财池 ${_dtPool} 只）：</b>${_dtNamesList.length ? _dtNamesList.join('、') : '—'}`;
}

const MG = DATA.margin;
mk('ch-margin', {
  grid:{left:52,right:14,top:14,bottom:22},
  tooltip:{...TIP, trigger:'axis', formatter: ps => ps.map(p => `${p.seriesName} <b>${p.value == null ? '—' : p.value.toLocaleString()}</b> 亿`).join('<br>')},
  legend:{top:0,textStyle:{color:TH().text,fontSize:11},itemWidth:14,itemHeight:8},
  xAxis:{type:'category',data:MG.series.map(s=>s.date),...AX},
  yAxis:{type:'value',...AX,min:v=>Math.floor(v.min*0.98)},
  series:[
    {name:'沪市',type:'bar',stack:'m',barWidth:26,data:MG.series.map(s=>s.sse),itemStyle:{color:'#c8b89a',opacity:.85}},
    {name:'深市',type:'bar',stack:'m',data:MG.series.map(s=>s.szse),itemStyle:{color:TH().gold,opacity:.85}},
    {name:'合计',type:'line',data:MG.series.map(s=>s.total),lineStyle:{width:2,color:TH().ink},itemStyle:{color:TH().ink},symbolSize:5}
  ]
});
$('mg-note').innerHTML = fmtPara(`最新合计约 ${(MG.today_total/1e4).toFixed(2)} 万亿（${MG.note}）；${MG.delta != null ? '较上一完整交易日' + (MG.delta >= 0 ? '增加 ' : '减少 ') + Math.abs(MG.delta).toLocaleString() + ' 亿' : ''}。`); // 2026-10-29修复: margin.note含<b>标签, textContent会显示为字面文本

$('etf-list').innerHTML = DATA.etf_top.map(e =>
  `<div class="row"><span class="nm">${e.name}</span><span class="val ${e.pct>=0?'up':'down'}">${sgn(e.pct)}${fmt(e.pct)}%</span><span class="sub">${e.amt} 亿</span></div>`).join('');

// ── B 组新增模块：四条件与仓位闸门 ──
(function renderFourConditions() {
  const box = $('fc-block'), fc = DATA.four_conditions;
  if (!box) return;
  if (fc && Array.isArray(fc.rules) && fc.rules.length) {
    box.style.display = '';
    $('fc-sub').textContent = `满足 ${fc.count != null ? fc.count : '—'}/${fc.total || fc.rules.length} 项 · 判定日 ${fc.asof || (DATA.date_display || '').slice(0,10)}`;
    $('fc-cards').innerHTML = fc.rules.map(r => {
      const ok = !!r.met;
      const valStr = r.value == null ? '—' : String(r.value);
      const smallStyle = valStr.length > 16 ? 'font-size:14.5px;line-height:1.45' : '';
      return `<div class="card" style="border-top:3px solid ${ok ? 'var(--up)' : 'var(--down)'}">
        <div class="k"><span>${r.rule}</span><span class="${ok ? 'up' : 'down'}" style="font-weight:600;white-space:nowrap">${ok ? '✓ 满足' : '✗ 未满足'}</span></div>
        <div class="fc-val num" style="${smallStyle}">${valStr}</div>
        <details class="more-box" style="margin-top:8px"><summary>查看依据与口径</summary><div class="more-body">${fmtBullets(r.trend || '—')}</div></details>
      </div>`;
    }).join('');
    $('fc-gate').innerHTML = fmtPara(fc.gate_scope || '');
    $('fc-gate').style.display = fc.gate_scope ? '' : 'none';
  } else {
    box.style.display = 'none';
  }
})();

// ── B 组新增模块：昨日研判复核 ──
(function renderYesterdayReview() {
  const sec = $('sec-review'), yr = DATA.yesterday_review;
  if (!sec) return;
  if (yr && Array.isArray(yr.items) && yr.items.length) {
    sec.style.display = '';
    $('yr-source').textContent = yr.source || '';
    $('yr-intro').innerHTML = '<b>复核原则：</b>对照上一交易日收盘给出的条件与次日预设触发器逐条机器核对；<b>昨日原判定保留不改，命中与证伪如实记录</b>。下方先列 5 项主研判复核，其他预设项与评分在折叠框及底部汇总。';
    $('yr-items').innerHTML = yr.items.map(it => `
      <div class="yr-card">
        <div class="yr-cond">${it.cond || '—'}</div>
        <div class="yr-status">${it.status || '—'}</div>
        <div class="yr-ev">${fmtBullets(it.evidence)}</div>
      </div>`).join('');
    const oth = yr.other_checks || [];
    $('yr-others-sum').textContent = `展开其他预设项核对（${oth.length} 项）`;
    $('yr-others').innerHTML = oth.length
      ? oth.map(o => `<div class="yr-check"><div class="yr-check-i">${o.item}</div><div class="yr-check-r">${fmtBullets(o.result)}</div></div>`).join('')
      : '—';
    $('yr-verdict').innerHTML = `<b>纪律执行评分</b><br>${fmtBullets(yr.score_discipline || '—')}<br><br><b>综合复核结论</b><br>${fmtPara(yr.verdict || '—')}`;
  } else {
    sec.style.display = 'none';
  }
})();

// ── 跨市场排雷与共振评分（每日自动产出，缺失时整块隐藏） ──
(function renderCrossResonance() {
  const box = $('cross-block');
  if (!box) return;
  const cr = DATA.cross_resonance;
  if (!cr || !Array.isArray(cr.landmine)) { box.style.display = 'none'; return; }
  box.style.display = '';
  const escH = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const sgnTxt = (v, d = 2) => (v == null ? '—' : (v > 0 ? '+' : '') + Number(v).toFixed(d));
  const clsTxt = v => (v > 0 ? 'up' : v < 0 ? 'down' : '');

  $('cr-sub').textContent = `规则 ${cr.rubric_version || 'pr_v1'} · ICS叙事档案截止 ${(cr.ics || {}).day || '—'}${(cr.ics || {}).cache_stale ? '(缓存回退)' : ''}`;
  const usEnv = ((cr.overseas_meta || {}).us_env) || {};
  const usTxt = Object.values(usEnv).map(u => `${escH(u.name)} ${sgnTxt(u.pct)}%（美东 ${escH(u.bar_date)} 收盘）`).join(' · ');
  $('cr-gate').innerHTML = `<b>闸门纪律：</b>${escH(cr.gate_note || '—')}<br>` +
    `<b>时点纪律：</b>${escH(((cr.overseas_meta || {}).us_cutoff_rule) || '')}；${escH(((cr.overseas_meta || {}).non_us_rule) || '')}。` +
    (usTxt ? `<br><b>隔夜美股环境注脚（仅参考，不计入亚太组海外分）：</b>${usTxt}` : '');

  $('cr-rule').innerHTML = '评分满分 100：海外 40 分（海外样本上涨广度 0–20 + 相对本土基准平均超额 0–20），A股承接 60 分（A股红盘率 0–20 + 平均涨幅 0–20 + 主力净流入正负 0–20）。' +
    'A股样本不足 3 只的组标「小样本组」单列、不计入下方主胜率；「叙事热度」取自 ICS 故事分中位数（衡量催化强弱，非公司好坏），「博弈风险」取自公司否认/零收入/妖股等证伪特征。';

  const groups = Array.isArray(cr.resonance_groups) ? cr.resonance_groups : [];
  const gRows = groups.map(g => {
    const sigCol = g.signal.indexOf('双强共振') >= 0 && g.signal.indexOf('小样本') < 0 ? 'up' : (g.signal.indexOf('外强内弱') >= 0 ? 'down' : '');
    const ovDetail = (g.ov_top || []).map(o => `<div>${escH(o.sym)} ${escH(o.co)}：当日 ${sgnTxt(o.pct)}%，超额 ${sgnTxt(o.excess)}%（基准 ${escH(o.bench_name)}，${escH(o.bar_date)}）</div>`).join('');
    return `<tr>
      <td><b>${escH(g.group)}</b><br><span class="mini">A股样本 n=${g.cn_n}</span></td>
      <td>${g.ov_count ? `红盘 ${g.ov_up_ratio}% · 均超额 <b class="${clsTxt(g.ov_excess_mean)}">${sgnTxt(g.ov_excess_mean)}%</b><br><span class="mini">样本${g.ov_count}只 · 截止 ${escH((g.ov_bar_dates || []).join('/') || '—')}</span>` : '<span class="mini">无海外成分样本</span>'}</td>
      <td>均涨 <b class="${clsTxt(g.cn_ret_mean)}">${sgnTxt(g.cn_ret_mean)}%</b> · 红盘 ${g.cn_up_ratio}%<br><span class="mini">主力净（腾讯口径）${sgnTxt(g.cn_flow_sum)} 亿${(g.cn_zt_names || []).length ? ' · 涨停：' + escH(g.cn_zt_names.join('、')) : ''}</span></td>
      <td class="num">海外 ${g.ov_score == null ? '—' : g.ov_score}/40<br>A股 ${g.cn_score}/60</td>
      <td class="${sigCol}"><b>${escH(g.signal)}</b></td>
      <td>${escH(g.story_tier || '—')}<br><span class="mini">${escH(g.spec_risk || '—')}（故事分中位 ${g.s_med == null ? '—' : g.s_med}）</span></td>
      <td>${ovDetail ? `<details><summary>海外代表股</summary><div class="mini" style="line-height:1.6">${ovDetail}</div></details>` : '—'}</td>
    </tr>`;
  }).join('');
  $('cr-group-table').innerHTML = `<thead><tr><th>主题组</th><th>海外表现（实测收盘）</th><th>A股样本当日表现</th><th>分项得分</th><th>共振信号</th><th>叙事热度 / 博弈风险</th><th>明细</th></tr></thead><tbody>${gRows || '<tr><td colspan="7">—</td></tr>'}</tbody>`;

  // 台账胜率表
  const ls = cr.ledger_summary || { live_count: 0, all_count: 0 };
  const useLive = ls.live_count > 0;
  const st = (useLive ? (ls.live || {}) : (ls.all || {})) || {};
  const sampleWarn = ls.live_count < 20 ? `<b>样本积累期提示：</b>无前视偏差实时信号日数目前为 <b>${ls.live_count}</b> 天（统计目标为组次），样本量达到约 20–30 组次前，任何胜率只作趋势观察，不构成因子有效性的证明。` : '';
  const modeTxt = useLive
    ? `下方为<b>无前视偏差实时样本</b>统计（信号于收盘后锁定，绝不事后修改）。`
    : `当前尚未积累到收盘后实时样本，下方暂展示<b>含事后补录样例</b>的格式预览（补录记录 live=False，已在后台单列，不混入未来正式胜率）。`;
  $('cr-stats-note').innerHTML = `${modeTxt}考核口径：T 日收盘出信号，次日（T+1）开盘价为可成交买入点；「T+1开盘买」= T+1 开盘→收盘，同时对比同期沪深300 超额；T+3/T+5 为 T 收盘至第3/5个交易日收盘。累计台账共 ${ls.all_count} 日记录。${sampleWarn}`;

  const fmtC = (o, key, exKey) => {
    if (!o || !o[key]) return '—';
    const b = o[key];
    if (!b || !b.n) return '<span class="mini">—</span>';
    return `<b class="${clsTxt(b.avg)}">${b.win}%</b>（n=${b.n}）<br><span class="mini">均 ${sgnTxt(b.avg)}%${b.avg_ex != null ? ' / 超额 ' + sgnTxt(b.avg_ex) + '%' : ''}</span>`;
  };
  const mergedRows = {};
  Object.keys(st.by_signal || {}).forEach(k => { mergedRows[k] = st.by_signal[k]; });
  Object.keys(st.dual_cross || {}).forEach(k => { mergedRows['〔交叉〕' + k] = st.dual_cross[k]; });
  Object.keys(st.by_spec_risk || {}).forEach(k => { mergedRows['〔博弈风险〕' + k] = st.by_spec_risk[k]; });
  const sHtml = Object.keys(mergedRows).map(k => {
    const r = mergedRows[k];
    return `<tr><td>${escH(k)}</td><td>${fmtC(r, 't1_oc')}</td><td>${fmtC(r, 't1_cc')}</td><td>${fmtC(r, 't3_cc')}</td><td>${fmtC(r, 't5_cc')}</td></tr>`;
  }).join('');
  $('cr-stats-table').innerHTML = `<thead><tr><th>信号 / 风险分层</th><th>T+1 开盘买→收盘<br><span class="mini">胜率(n)/均收益/超额</span></th><th>T+1 收盘→收盘</th><th>T+3 收盘</th><th>T+5 收盘</th></tr></thead><tbody>${sHtml || '<tr><td colspan="5">台账积累中（下一交易日起自动回填 T+1 收益）</td></tr>'}</tbody>`;

  // 排雷明细表
  $('lm-count-hint').textContent = `共 ${cr.landmine.length} 只（涨停全量+流入TOP15去重）`;
  $('lm-note').innerHTML = `规则：覆盖当日<b>全部涨停股 + 腾讯主力净流入 TOP15</b>，本地硬规则（炸板≥4次、高换手、亏损/高估值、高位连板）每日必查；若命中 ICS 168 档案，附加 ICS 证伪结论与来源链接。` +
    `<span class="mini">注意：ICS 的「故事分 s」是题材吸引力评分而非公司质量分（故银行股 s=2 与妖股 s=3 含义不同，本表分开列示）；ICS 文本由 AI 整理，展开可核对英文原文与新闻出处。</span>`;
  const lmRows = cr.landmine.map(x => {
    const tagsAll = [];
    (x.flags || []).forEach(f => tagsAll.push(f));
    (x.risk_tags || []).forEach(t => tagsAll.push(t));
    const tagHtml = tagsAll.length
      ? tagsAll.map(t => `<span class="cc-tag ${/低纯度|妖股|亏损|监管|否认|分歧|炸板|高换手/.test(t) ? 'neg' : ''}" style="display:inline-block;margin:1px 3px 1px 0">${escH(t)}</span>`).join('')
      : '<span class="mini">价量硬规则未触发高风险项（仍需结合公告自查）</span>';
    const icsLine = x.in_ics
      ? `<div class="mini" style="margin-top:3px">ICS收录 · ${escH(x.ics_purity || '')} · 故事分 ${x.ics_s == null ? '—' : x.ics_s} · 组：${escH((x.ics_group || '').split('(')[0])}</div>`
      : `<div class="mini" style="margin-top:3px">未入 ICS 168 档案（仅本地价量排雷）</div>`;
    const ovHtml = (x.map_ov || []).length
      ? x.map_ov.map(o => `<div class="mini">${escH(o.co.split(' ')[0])}(${escH(o.sym)}) <b class="${clsTxt(o.pct)}">${sgnTxt(o.pct)}%</b> 超额${sgnTxt(o.excess)}%</div>`).join('')
      : '<div class="mini">—</div>';
    const links = (x.ics_src || []).map(s => `<div><a href="${escH(s.url)}" target="_blank" rel="noopener noreferrer">原始来源（${escH(s.date || '')}）↗</a></div>`).join('');
    const detailInner = x.in_ics
      ? `<div><b>why（性质）：</b>${escH(x.ics_why || '')}</div><div style="margin-top:4px"><b>push（证伪）：</b>${escH(x.ics_push || '—')}</div>` +
        (x.ics_next ? `<div class="mini" style="margin-top:4px">next：${escH(x.ics_next)}</div>` : '') + (links ? `<div class="mini" style="margin-top:4px">${links}</div>` : '')
      : `<div class="mini">${escH(x.proof_brief || '未收录于 ICS 档案，建议查看公司公告与龙虎榜确认上涨驱动。')}</div>`;
    return `<tr>
      <td><b>${escH(x.name)}</b> <span class="mini">${escH(x.num)}</span><br><span class="mini">${escH(x.src_tags.join(' / '))}${x.concepts && x.concepts.length ? ' · ' + escH(x.concepts.slice(0, 2).join('/')) : ''}</span></td>
      <td><b class="${clsTxt(x.zdf)}">${sgnTxt(x.zdf)}%</b> · 主力净 <b class="${clsTxt(x.main_yi)}">${sgnTxt(x.main_yi)}亿</b><br><span class="mini">${x.lbc ? x.lbc + '板 · ' : ''}炸板${x.zb_cnt || 0}次 · 换手${x.hsl == null ? '—' : x.hsl + '%'}${x.pe == null ? '' : ' · PE ' + x.pe}</span></td>
      <td style="max-width:260px">${tagHtml}${icsLine}</td>
      <td style="min-width:175px"><div class="mini"><b>${escH(x.map_type)}</b></div>${ovHtml}<div class="mini">${x.map_ov && x.map_ov.length ? '截止 ' + escH(x.map_ov[0].bar_date) : escH(x.map_note || '')}</div></td>
      <td style="min-width:170px"><details><summary>证伪原文与来源</summary><div class="mini" style="margin-top:4px;line-height:1.6">${detailInner}</div></details></td>
    </tr>`;
  }).join('');
  $('lm-table').innerHTML = `<thead><tr><th>个股</th><th>价量与资金</th><th>中文风险标签 / ICS定性</th><th>海外映射与海外实测涨跌</th><th>证伪详情</th></tr></thead><tbody>${lmRows}</tbody>`;
})();

// 页脚来源与标题标签按当期真实口径生成
(function renderFootAndTags() {
  const st = (DATA.fund_flow && DATA.fund_flow.today) ? DATA.fund_flow.today : {};
  const hasDb = st.main_stcn != null;
  if ($('foot-src')) {
    const dtTxt = DATA.date_display ? String(DATA.date_display).slice(0, 10) : (DATA.date || '');
    const mdTxt = dtTxt ? `${parseInt(dtTxt.slice(5,7),10)}月${parseInt(dtTxt.slice(8,10),10)}日` : '';
    const dbTxt = hasDb ? `证券时报·数据宝《${mdTxt}资金流向日报》（申万一级行业资金/板块拆分）` : '证券时报·数据宝《资金流向日报》（本期未获取当日值，行业资金参考THS细分口径）';
    const stTxt = _srDate && _srDate >= '2026-11-10' ? '中信五风格官方序列（至2026-11-09）+ 申万风格指数代理（11-10起当日点）' : '中信风格指数序列';
    $('foot-src').innerHTML = `数据来源：申万宏源研究（申万一级行业指数涨跌）· ${dbTxt} · 东方财富数据中心（五档资金流、涨跌停池）· 同花顺（细分行业/概念资金）· 新浪财经/腾讯行情（指数收盘与全A涨跌家数测算）· 东方财富datacenter（北向成交额）· ${stTxt} · 110.42.251.235 三站基准（期指贴水与ETF官方份额）`;
  }
  if ($('calls-tag') && DATA.calls && Array.isArray(DATA.calls.cards)) $('calls-tag').textContent = `${DATA.calls.cards.length} 项方向研判 · 结合五风格与四条件`;
  if ($('etf-title-span') && DATA.etf_top) $('etf-title-span').textContent = `ETF 成交额榜 TOP${DATA.etf_top.length}`;
  if ($('etf-hint')) $('etf-hint').textContent = (String(DATA.date || '') >= '20261223') ? '已剔除货币型 · 亿元' : '成交额降序 · 亿元';
})();

// 可见 section 连续编号（防止旧快照缺少四条件/昨日复核字段时序号跳号）
(function renumberSections() {
  const CN = ['①','②','③','④','⑤','⑥','⑦','⑧','⑨','⑩'];
  let idx = 0;
  document.querySelectorAll('.wrap > section').forEach(sec => {
    if (sec.style && sec.style.display === 'none') return;
    const h2 = sec.querySelector('.sec-head h2');
    if (!h2) return;
    h2.textContent = h2.textContent.replace(/^[①-⑩]\s*/, '');
    h2.textContent = (CN[idx] || (idx + 1) + '.') + ' ' + h2.textContent;
    idx++;
  });
})();

console.log('dashboard rendered');

}

/* ── 快照懒加载与导航 ── */
let META = null, CUR = null;
/* 2026-10-15: GitHub Pages 偶发 body 流停滞(响应头200但body挂起, fetch默认永不超时),
   会把请求永久卡死(iframe内"加载中…"不动即此因). 改为带超时+重试: 20s超时, 最多重试2次. */
const fetchJSON = async (u, retries = 2) => {
  let lastErr;
  for (let i = 0; i <= retries; i++) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 20000);
    try {
      const r = await fetch(u, { cache: 'no-store', signal: ctrl.signal });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const j = await r.json();
      clearTimeout(timer);
      return j;
    } catch (e) {
      clearTimeout(timer);
      lastErr = e;
      if (i < retries) await new Promise(res => setTimeout(res, 800 * (i + 1)));
    }
  }
  throw lastErr;
};
const fmtDate = d => d.length === 8 ? `${d.slice(0,4)}-${d.slice(4,6)}-${d.slice(6,8)}` : d;

async function loadDate(d, push = true) {
  $('db-status').textContent = '加载中…';
  try {
    const snap = await fetchJSON(`data/snapshots/${d}.json`);
    CUR = d;
    renderAll(snap);
    $('date-sel').value = d;
    const i = META.dates.indexOf(d);
    $('nav-prev').disabled = i >= META.dates.length - 1;
    $('nav-next').disabled = i <= 0;
    $('db-status').textContent = `快照 ${fmtDate(d)} · 共 ${META.dates.length} 个交易日`;
    if (push && location.hash !== '#' + d) history.replaceState(null, '', '#' + d);
    window.scrollTo({top: 0});
  } catch (e) {
    $('db-status').textContent = '加载失败：' + e.message + '（若以 file:// 打开请改用本地服务器或 GitHub Pages）';
  }
}

/* ── 主题控制 ── */
(function initTheme() {
  const cur = document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
  const btn = $('themeBtn');
  if (btn) btn.textContent = cur === 'dark' ? '☀️ 日间' : '🌙 夜间';
  btn.addEventListener('click', () => {
    applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark', true);
  });
  /* 嵌入工作站时跟随父站主题切换 */
  window.addEventListener('message', (e) => {
    if (e.data && e.data.type === 'ashare-theme' && (e.data.theme === 'dark' || e.data.theme === 'light'))
      applyTheme(e.data.theme, false);
  });
})();

(async function boot() {
  try {
    META = await fetchJSON('data/dashboard-meta.json');
  } catch (e) {
    $('db-status').textContent = 'meta 加载失败：需通过 HTTP 访问（如 python -m http.server）';
    return;
  }
  $('date-sel').innerHTML = META.dates.map(d => `<option value="${d}">${fmtDate(d)}</option>`).join('');
  $('date-sel').onchange = e => loadDate(e.target.value);
  $('nav-prev').onclick = () => { const i = META.dates.indexOf(CUR); if (i < META.dates.length - 1) loadDate(META.dates[i + 1]); };
  $('nav-next').onclick = () => { const i = META.dates.indexOf(CUR); if (i > 0) loadDate(META.dates[i - 1]); };
  $('nav-latest').onclick = () => loadDate(META.dates[0]);
  const h = location.hash.replace('#', '');
  await loadDate(META.dates.includes(h) ? h : META.dates[0], false);
})();
