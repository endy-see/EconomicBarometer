import {
  disposeBookMindmap,
  disposeSixDimCharts,
  renderBookMindmapChart,
  renderChart,
  renderDailyMarketChart,
  setDailyMarketZoomDays,
  renderCompoundGrowthChart,
  renderForecastChart,
  renderMacroStrategyCharts,
  renderMarketBottomCharts,
  renderSixDimBondChart,
  renderSixDimEconomyChart,
  renderSixDimMarginBalChart,
  renderSixDimMarginNetChart,
  renderSixDimRadarChart,
  renderSixDimTechnicalChart,
  renderStatsAnalysisChart,
  resizeChart,
} from './charts.js';
import { createAiPanel } from './ai-panel.js';

const dom = {
  refreshAllBtn: document.getElementById('refresh-all-btn'),
  dataModePill: document.getElementById('data-mode-pill'),
  llmPulse: document.getElementById('llm-pulse'),
  llmStatusText: document.getElementById('llm-status-text'),
  primaryTabs: document.getElementById('primary-tabs'),
  secondaryTabs: document.getElementById('secondary-tabs'),
  tertiaryTabs: document.getElementById('tertiary-tabs'),
  navSearch: document.getElementById('nav-search'),
  addHoldingBtn: document.getElementById('add-holding-btn'),
  navList: document.getElementById('nav-list'),
  divider: document.getElementById('workspace-divider'),
  stageBreadcrumb: document.getElementById('stage-breadcrumb'),
  stageCode: document.getElementById('stage-code'),
  stageSourceNote: document.getElementById('stage-source-note'),
  stageTitle: document.getElementById('stage-title'),
  stageSubtitle: document.getElementById('stage-subtitle'),
  freqGroup: document.getElementById('freq-group'),
  logScaleBtn: document.getElementById('log-scale-btn'),
  rangeGroup: document.getElementById('range-group'),
  holdingActions: document.getElementById('holding-actions'),
  editHoldingBtn: document.getElementById('edit-holding-btn'),
  deleteHoldingBtn: document.getElementById('delete-holding-btn'),
  kpiGrid: document.getElementById('kpi-grid'),
  sixDimensionsView: document.getElementById('six-dimensions-view'),
  bookDetailView: document.getElementById('book-detail-view'),
  paperDetailView: document.getElementById('paper-detail-view'),
  macroStrategyView: document.getElementById('macro-strategy-view'),
  indexValuationView: document.getElementById('index-valuation-view'),
  marketBottomView: document.getElementById('market-bottom-view'),
  myEbookView: document.getElementById('my-ebook-view'),
  ebookJumpBookmarkBtn: document.getElementById('ebook-jump-bookmark-btn'),
  chartSection: document.getElementById('chart-section'),
  summarySection: document.getElementById('summary-section'),
  chartTitle: document.getElementById('chart-title'),
  windBoardGrid: document.getElementById('wind-board-grid'),
  expmaStrip: document.getElementById('expma-strip'),
  amoReadout: document.getElementById('amo-readout'),
  windSidePanel: document.getElementById('wind-side-panel'),
  windBarDate: document.getElementById('wind-bar-date'),
  windQuoteGrid: document.getElementById('wind-quote-grid'),
  windRatiosBlock: document.getElementById('wind-ratios-block'),
  windValuationBlock: document.getElementById('wind-valuation-block'),
  windForecastBlock: document.getElementById('wind-forecast-block'),
  windRatiosTable: document.getElementById('wind-ratios-table'),
  windValuationTable: document.getElementById('wind-valuation-table'),
  forecastChart: document.getElementById('forecast-chart'),
  returnCompCard: document.getElementById('return-comparison-card'),
  returnCompDate: document.getElementById('return-comp-date'),
  returnModeGroup: document.getElementById('return-mode-group'),
  returnCompThead: document.getElementById('return-comp-thead'),
  returnCompTbody: document.getElementById('return-comp-tbody'),
  mainChart: document.getElementById('main-chart'),
  stageSummary: document.getElementById('stage-summary'),
  stageHighlights: document.getElementById('stage-highlights'),
  detailThead: document.getElementById('detail-thead'),
  detailTbody: document.getElementById('detail-tbody'),
  compoundGrowthCard: document.getElementById('compound-growth-card'),
  compoundGrowthMeta: document.getElementById('compound-growth-meta'),
  compoundGrowthChart: document.getElementById('compound-growth-chart'),
  compoundGrowthCaption: document.getElementById('compound-growth-caption'),
  csi300CompoundCard: document.getElementById('csi300-compound-card'),
  csi300CompoundMeta: document.getElementById('csi300-compound-meta'),
  csi300CompoundChart: document.getElementById('csi300-compound-chart'),
  csi300CompoundCaption: document.getElementById('csi300-compound-caption'),
  divLowVolCompoundCard: document.getElementById('div-lowvol-compound-card'),
  divLowVolCompoundMeta: document.getElementById('div-lowvol-compound-meta'),
  divLowVolCompoundChart: document.getElementById('div-lowvol-compound-chart'),
  divLowVolCompoundCaption: document.getElementById('div-lowvol-compound-caption'),
  modal: document.getElementById('holding-modal'),
  modalTitle: document.getElementById('modal-title'),
  modalCloseBtn: document.getElementById('modal-close-btn'),
  modalCancelBtn: document.getElementById('modal-cancel-btn'),
  modalError: document.getElementById('modal-error'),
  holdingForm: document.getElementById('holding-form'),
  holdingId: document.getElementById('holding-id'),
  holdingKind: document.getElementById('holding-kind'),
  holdingCode: document.getElementById('holding-code'),
  holdingName: document.getElementById('holding-name'),
  holdingGroupLabel: document.getElementById('holding-group-label'),
  holdingGroup: document.getElementById('holding-group'),
  holdingSharesLabel: document.getElementById('holding-shares-label'),
  holdingShares: document.getElementById('holding-shares'),
  holdingCostLabel: document.getElementById('holding-cost-label'),
  holdingCost: document.getElementById('holding-cost'),
  holdingCurrentLabel: document.getElementById('holding-current-label'),
  holdingCurrent: document.getElementById('holding-current'),
  holdingDailyPct: document.getElementById('holding-daily-pct'),
  holdingNotes: document.getElementById('holding-notes'),
};

const aiPanel = createAiPanel({
  analyzeBtn: document.getElementById('ai-analyze-btn'),
  analysisBox: document.getElementById('ai-analysis-box'),
  chatMessages: document.getElementById('ai-chat-messages'),
  chatForm: document.getElementById('ai-chat-form'),
  chatInput: document.getElementById('ai-chat-input'),
  chatSubmit: document.getElementById('ai-chat-submit'),
  modelHint: document.getElementById('ai-model-hint'),
});

function collectStatsEls(prefix) {
  return {
    card: document.getElementById(`${prefix}-analysis-card`),
    meta: document.getElementById(`${prefix}-analysis-meta`),
    rangeGroup: document.getElementById(`${prefix}-range-group`),
    customDates: document.getElementById(`${prefix}-custom-dates`),
    startDate: document.getElementById(`${prefix}-start-date`),
    endDate: document.getElementById(`${prefix}-end-date`),
    metricGroup: document.getElementById(`${prefix}-metric-group`),
    freqSelect: document.getElementById(`${prefix}-freq-select`),
    viewGroup: document.getElementById(`${prefix}-view-group`),
    maSelect: document.getElementById(`${prefix}-ma-select`),
    exportBtn: document.getElementById(`${prefix}-export-btn`),
    subbarQuote: document.getElementById(`${prefix}-subbar-quote`),
    activeMetricTitle: document.getElementById(`${prefix}-active-metric-title`),
    modeGroup: document.getElementById(`${prefix}-mode-group`),
    modeValueBtn: document.getElementById(`${prefix}-mode-value-btn`),
    chartPanel: document.getElementById(`${prefix}-chart-panel`),
    metricsCol: document.getElementById(`${prefix}-metrics-col`),
    chart: document.getElementById(`${prefix}-analysis-chart`),
    tablePanel: document.getElementById(`${prefix}-table-panel`),
    detailThead: document.getElementById(`${prefix}-detail-thead`),
    detailTbody: document.getElementById(`${prefix}-detail-tbody`),
    caption: document.getElementById(`${prefix}-analysis-caption`),
  };
}

const csiStatsEls = collectStatsEls('stats');
const dlvStatsEls = collectStatsEls('dlv-stats');

function createStatsConfig(exportPrefix) {
  return {
    exportPrefix,
    range: '10Y',
    metric: 'dy',
    freq: 'week',
    view: 'chart',
    ma: 0,
    mode: 'value',
    customStart: '',
    customEnd: '',
    lastComputed: null,
  };
}

const state = {
  catalog: null,
  domainId: 'macro',
  categoryId: 'indices',
  subGroupId: 'pregnancy',
  itemId: null,
  range: 'ALL',
  freq: 'week',
  useLogScale: true,
  returnMode: 'annualized',
  filterText: '',
  currentDetail: null,
  macroStrategyYear: null,
  macroStrategyMonth: null,
  csiStats: createStatsConfig('000985'),
  dlvStats: createStatsConfig('H30269'),
};

function getActiveDomain() {
  return state.catalog?.domains.find((d) => d.id === state.domainId) || state.catalog?.domains[0];
}

function getActiveCategory() {
  const domain = getActiveDomain();
  return domain?.categories.find((c) => c.id === state.categoryId) || domain?.categories[0];
}

function formatChange(pct) {
  if (pct === undefined || pct === null || Number.isNaN(pct)) return { text: '--', cls: 'neutral' };
  const sign = pct > 0 ? '+' : '';
  return {
    text: `${sign}${Number(pct).toFixed(2)}%`,
    cls: pct > 0 ? 'up' : pct < 0 ? 'down' : 'neutral',
  };
}

function renderPrimaryTabs() {
  dom.primaryTabs.innerHTML = '';
  for (const domain of state.catalog.domains) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.role = 'tab';
    btn.textContent = domain.label;
    const selected = domain.id === state.domainId;
    btn.setAttribute('aria-selected', String(selected));
    btn.tabIndex = selected ? 0 : -1;
    btn.addEventListener('click', () => {
      state.domainId = domain.id;
      state.categoryId = domain.categories[0]?.id || '';
      state.filterText = '';
      dom.navSearch.value = '';
      renderNavigation(true);
    });
    dom.primaryTabs.appendChild(btn);
  }
}

function renderSecondaryTabs() {
  const domain = getActiveDomain();
  dom.secondaryTabs.innerHTML = '';
  for (const cat of domain.categories) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.role = 'tab';
    btn.textContent = cat.label;
    const selected = cat.id === state.categoryId;
    btn.setAttribute('aria-selected', String(selected));
    btn.tabIndex = selected ? 0 : -1;
    btn.addEventListener('click', () => {
      state.categoryId = cat.id;
      state.filterText = '';
      dom.navSearch.value = '';
      renderNavigation(true);
    });
    dom.secondaryTabs.appendChild(btn);
  }
}

function renderTertiaryTabs() {
  const cat = getActiveCategory();
  const groups = Array.isArray(cat?.subGroups) ? cat.subGroups : [];
  dom.tertiaryTabs.innerHTML = '';
  if (!groups.length) {
    dom.tertiaryTabs.hidden = true;
    return;
  }
  dom.tertiaryTabs.hidden = false;
  if (!groups.some((g) => g.id === state.subGroupId)) {
    state.subGroupId = groups[0].id;
  }
  for (const g of groups) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tertiary-tab';
    btn.role = 'tab';
    btn.textContent = g.label;
    const selected = g.id === state.subGroupId;
    btn.setAttribute('aria-selected', String(selected));
    btn.tabIndex = selected ? 0 : -1;
    btn.addEventListener('click', () => {
      state.subGroupId = g.id;
      state.filterText = '';
      dom.navSearch.value = '';
      renderTertiaryTabs();
      renderNavList(true);
    });
    dom.tertiaryTabs.appendChild(btn);
  }
}

let _funcMedBgPollTimer = null;
let _funcMedLastCompleted = -1;
let _funcMedBgTriggeredForVisit = false;

function stopFuncMedBgPoll() {
  if (_funcMedBgPollTimer) {
    clearInterval(_funcMedBgPollTimer);
    _funcMedBgPollTimer = null;
  }
}

async function refreshFuncMedSidebarSilently() {
  try {
    const resp = await fetch('/api/catalog');
    if (!resp.ok) return;
    const nextCat = await resp.json();
    state.catalog = nextCat;
    if (state.domainId === 'mine' && state.categoryId === 'functional-medicine') {
      renderNavList(false);
    }
  } catch (_) {
    // Silent background refresh
  }
}

function startFuncMedBgPoll() {
  if (_funcMedBgPollTimer) return;
  _funcMedBgPollTimer = setInterval(async () => {
    try {
      const resp = await fetch('/api/papers/translate-status');
      if (!resp.ok) return;
      const st = await resp.json();
      if (typeof st.completed === 'number' && st.completed !== _funcMedLastCompleted) {
        _funcMedLastCompleted = st.completed;
        await refreshFuncMedSidebarSilently();
      }
      if (!st.running) {
        stopFuncMedBgPoll();
      }
    } catch (_) {
      // Ignore transient poll errors
    }
  }, 5000);
}

async function triggerFuncMedBackgroundTranslation(forceTrigger = false) {
  if (_funcMedBgTriggeredForVisit && !forceTrigger) return;
  _funcMedBgTriggeredForVisit = true;
  try {
    const resp = await fetch('/api/papers/translate-missing', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    });
    if (!resp.ok) return;
    const st = await resp.json();
    _funcMedLastCompleted = st.completed ?? 0;
    if (st.running || st.started) {
      startFuncMedBgPoll();
    }
  } catch (_) {
    // Silent background trigger
  }
}

function renderNavList(autoSelectFirst = false) {
  const cat = getActiveCategory();
  dom.addHoldingBtn.hidden = !(state.domainId === 'mine' && cat?.editable);
  if (!cat) return;

  const isFuncMed = state.domainId === 'mine' && state.categoryId === 'functional-medicine';
  if (isFuncMed) {
    triggerFuncMedBackgroundTranslation(false);
  }

  const hasSubGroups = Array.isArray(cat.subGroups) && cat.subGroups.length > 0;
  const q = state.filterText.trim().toLowerCase();
  const items = cat.items.filter((item) => {
    if (hasSubGroups && item.subGroup !== state.subGroupId) return false;
    if (!q) return true;
    return (
      item.name.toLowerCase().includes(q) ||
      (item.code || '').toLowerCase().includes(q) ||
      (item.meta || '').toLowerCase().includes(q) ||
      (item.searchText || '').toLowerCase().includes(q)
    );
  });

  if (autoSelectFirst || !items.some((i) => i.id === state.itemId)) {
    state.itemId = items[0]?.id || null;
  }

  dom.navList.innerHTML = '';
  if (!items.length) {
    dom.navList.innerHTML = '<div class="nav-empty">当前分类下暂无匹配条目</div>';
    return;
  }

  for (const item of items) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.role = 'option';
    const isActive = item.id === state.itemId;
    btn.className = `nav-item${isActive ? ' active' : ''}`;
    btn.setAttribute('aria-selected', String(isActive));

    const hasChangePct = typeof item.changePct === 'number' && !Number.isNaN(item.changePct);
    const chg = hasChangePct ? formatChange(item.changePct) : { text: item.subRight || '', cls: 'flat' };
    const metaText = [item.code, item.meta, item.subBadge].filter(Boolean).join(' · ');

    btn.innerHTML = `
      <span class="nav-item-name"></span>
      <span class="nav-item-value"></span>
      <span class="nav-item-meta"></span>
      <span class="nav-item-change ${chg.cls}"></span>
    `;
    btn.querySelector('.nav-item-name').textContent = item.name;
    btn.querySelector('.nav-item-value').textContent = item.value;
    btn.querySelector('.nav-item-meta').textContent = metaText;
    btn.querySelector('.nav-item-change').textContent = chg.text;

    btn.addEventListener('click', () => {
      state.itemId = item.id;
      if (item.id === 'csi-all-share' || item.id === 'csi-all-share-tri') {
        state.range = 'ALL';
        state.freq = 'week';
      } else if (state.domainId === 'mine' && state.categoryId === 'stocks') {
        if (!['day', 'week', 'month'].includes(state.freq)) state.freq = 'day';
      } else if (state.range === '3Y' || state.range === '5Y') {
        state.range = '3M';
      }
      renderNavList(false);
      loadDetail();
    });

    if (isFuncMed) {
      const wrap = document.createElement('div');
      wrap.className = 'nav-item-wrap';
      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'nav-del-btn';
      delBtn.title = '看完删除（清除缓存）并从权威期刊补充最新文章';
      delBtn.setAttribute('aria-label', `删除 ${item.name} 并补充最新文章`);
      delBtn.textContent = '-';
      delBtn.addEventListener('click', async (ev) => {
        ev.stopPropagation();
        delBtn.disabled = true;
        delBtn.textContent = '…';
        try {
          const resp = await fetch('/api/papers/delete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id: item.id }),
          });
          if (!resp.ok) {
            const errData = await resp.json().catch(() => ({}));
            throw new Error(errData.error || `HTTP ${resp.status}`);
          }
          const resData = await resp.json();
          if (Array.isArray(resData.items)) {
            cat.items = resData.items;
          }
          const wasActive = state.itemId === item.id;
          renderNavList(wasActive);
          triggerFuncMedBackgroundTranslation(true);
        } catch (err) {
          delBtn.disabled = false;
          delBtn.textContent = '-';
          alert(`删除失败：${err.message || err}`);
        }
      });
      wrap.append(btn, delBtn);
      dom.navList.appendChild(wrap);
    } else {
      dom.navList.appendChild(btn);
    }
  }

  if (autoSelectFirst && state.itemId) {
    loadDetail();
  }
}

function renderNavigation(autoSelectFirst = false) {
  renderPrimaryTabs();
  renderSecondaryTabs();
  renderTertiaryTabs();
  renderNavList(autoSelectFirst);
}

let detailRequestSeq = 0;

async function loadDetail() {
  if (!state.itemId) return;
  const reqSeq = ++detailRequestSeq;
  const params = new URLSearchParams({
    domain: state.domainId,
    category: state.categoryId,
    id: state.itemId,
    range: state.range,
    freq: state.freq,
  });
  if (state.itemId === 'macro-strategy') {
    if (state.macroStrategyYear) params.set('year', String(state.macroStrategyYear));
    if (state.macroStrategyMonth) params.set('month', String(state.macroStrategyMonth));
  }
  try {
    const resp = await fetch(`/api/detail?${params.toString()}`, { cache: 'no-store' });
    const detail = await resp.json();
    if (reqSeq !== detailRequestSeq) return;
    if (!resp.ok) throw new Error(detail.error || '加载详情失败');
    state.currentDetail = detail;
    renderStage(detail);
  } catch (err) {
    if (reqSeq !== detailRequestSeq) return;
    dom.stageTitle.textContent = '加载失败';
    dom.stageSubtitle.textContent = err.message;
  }
}

function renderMiniTable(tableEl, tableData) {
  tableEl.innerHTML = '';
  if (!tableData?.columns?.length) return;
  const thead = document.createElement('thead');
  const htr = document.createElement('tr');
  for (const col of tableData.columns) {
    const th = document.createElement('th');
    th.textContent = col;
    htr.appendChild(th);
  }
  thead.appendChild(htr);
  tableEl.appendChild(thead);

  const tbody = document.createElement('tbody');
  for (const row of tableData.rows || []) {
    const tr = document.createElement('tr');
    for (const cell of row) {
      const td = document.createElement('td');
      td.textContent = cell;
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
  tableEl.appendChild(tbody);
}

function renderWindBoard(detail) {
  const isWind = Boolean(detail.isWindBoard && detail.windBoard);
  const showFreq = isWind || Boolean(detail.supportsFreq);
  const showLongRange = isWind || Boolean(detail.supportsLongRange);
  dom.windBoardGrid.classList.toggle('is-wind-board', isWind);
  dom.freqGroup.hidden = !showFreq;
  dom.logScaleBtn.hidden = !isWind;
  dom.expmaStrip.hidden = !isWind;
  dom.amoReadout.hidden = !isWind;
  dom.windSidePanel.hidden = !isWind;

  for (const btn of dom.rangeGroup.querySelectorAll('[data-wind-only="true"]')) {
    btn.hidden = !showLongRange;
  }

  if (showFreq) {
    const activeFreq = detail.freq || state.freq;
    for (const btn of dom.freqGroup.querySelectorAll('.freq-btn')) {
      btn.classList.toggle('active', btn.dataset.freq === activeFreq);
    }
  }

  if (!isWind) return;

  dom.logScaleBtn.textContent = `对数坐标: ${state.useLogScale ? '开' : '关'}`;
  dom.logScaleBtn.setAttribute('aria-pressed', String(state.useLogScale));

  const wb = detail.windBoard;
  dom.expmaStrip.innerHTML = '';
  const countChip = document.createElement('span');
  countChip.className = 'expma-chip';
  countChip.textContent = `[${wb.barCount}周期]`;
  dom.expmaStrip.appendChild(countChip);
  for (const item of wb.expmaLegend || []) {
    const span = document.createElement('span');
    span.className = 'expma-chip';
    span.style.color = item.color;
    span.textContent = `${item.name}: ${Number(item.value).toFixed(2)}`;
    dom.expmaStrip.appendChild(span);
  }

  dom.amoReadout.textContent = wb.amoReadout || '';
  dom.windBarDate.textContent = wb.barDate || '';

  const q = wb.quote || {};
  const quotePairs = [
    ['开盘', q.open?.toFixed(2)],
    ['最高', q.high?.toFixed(2), 'up'],
    ['最低', q.low?.toFixed(2), 'down'],
    ['振幅', `${q.amplitude?.toFixed(2)}%`],
    ['成交额', `${q.amountTrillion?.toFixed(2)}万亿`],
    ['成交量', `${q.volumeBillionLots?.toFixed(2)}亿手`],
    ['市盈率TTM', q.peTtm?.toFixed(2)],
    ['市净率LF', q.pbLf?.toFixed(2)],
    ['5日', `${q.ret5d >= 0 ? '+' : ''}${q.ret5d?.toFixed(2)}%`, q.ret5d >= 0 ? 'up' : 'down'],
    ['20日', `${q.ret20d >= 0 ? '+' : ''}${q.ret20d?.toFixed(2)}%`, q.ret20d >= 0 ? 'up' : 'down'],
    ['60日', `${q.ret60d >= 0 ? '+' : ''}${q.ret60d?.toFixed(2)}%`, q.ret60d >= 0 ? 'up' : 'down'],
    ['今年', `${q.retYtd >= 0 ? '+' : ''}${q.retYtd?.toFixed(2)}%`, q.retYtd >= 0 ? 'up' : 'down'],
    ['52周高', q.high52w?.toFixed(2)],
    ['52周低', q.low52w?.toFixed(2)],
  ];
  dom.windQuoteGrid.innerHTML = '';
  for (const [k, v, tone] of quotePairs) {
    const row = document.createElement('div');
    row.className = 'wind-quote-row';
    row.innerHTML = '<span class="k"></span><span class="v"></span>';
    row.querySelector('.k').textContent = k;
    const vEl = row.querySelector('.v');
    vEl.textContent = v ?? '--';
    if (tone) vEl.classList.add(tone);
    dom.windQuoteGrid.appendChild(row);
  }

  const showFundamentals = detail.showFundamentals !== false;
  dom.windRatiosBlock.hidden = !showFundamentals;
  dom.windValuationBlock.hidden = !showFundamentals;
  dom.windForecastBlock.hidden = !showFundamentals;

  if (showFundamentals) {
    renderMiniTable(dom.windRatiosTable, wb.keyRatios);
    renderMiniTable(dom.windValuationTable, wb.valuation);
    renderForecastChart(dom.forecastChart, wb.earningsForecast);
  }
}

function renderReturnComparison(detail) {
  const rc = detail.returnComparison;
  dom.returnCompCard.hidden = !rc;
  if (!rc) return;

  dom.returnCompDate.textContent = `最新交易日：${rc.latestDate} · 数据来源：中证指数官网`;
  for (const btn of dom.returnModeGroup.querySelectorAll('.return-mode-btn')) {
    btn.classList.toggle('active', btn.dataset.returnMode === state.returnMode);
  }

  dom.returnCompThead.innerHTML = '';
  const htr = document.createElement('tr');
  for (const col of rc.columns || []) {
    const th = document.createElement('th');
    th.textContent = col;
    htr.appendChild(th);
  }
  dom.returnCompThead.appendChild(htr);

  dom.returnCompTbody.innerHTML = '';
  for (const row of rc.rows || []) {
    const tr = document.createElement('tr');
    const nameTd = document.createElement('td');
    nameTd.textContent = row.name;
    tr.appendChild(nameTd);
    const vals = state.returnMode === 'cumulative' ? row.cumulative : row.annualized;
    for (const val of vals || []) {
      const td = document.createElement('td');
      const num = Number(val);
      td.textContent = `${num > 0 ? '+' : ''}${num.toFixed(2)}%`;
      if (num > 0) td.className = 'ret-up';
      else if (num < 0) td.className = 'ret-down';
      tr.appendChild(td);
    }
    dom.returnCompTbody.appendChild(tr);
  }
}

function renderCompoundGrowth(detail) {
  const cg = detail.compoundGrowth;
  const hasData = Boolean(cg && cg.dates?.length);
  dom.compoundGrowthCard.hidden = !hasData;
  if (hasData) {
    dom.compoundGrowthMeta.textContent = `基日 ${cg.baseDate}（${cg.baseValue.toFixed(2)} 点）至 ${cg.latestDate}（${cg.latestClose.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} 点 · 实际年化 ${cg.actualCagr >= 0 ? '+' : ''}${cg.actualCagr.toFixed(2)}%）· 精确按自然年复利对齐`;
    dom.compoundGrowthCaption.textContent = cg.caption || '';
    renderCompoundGrowthChart(dom.compoundGrowthChart, cg);
  }

  const csi300 = detail.csi300CompoundGrowth;
  const hasCsi300 = Boolean(csi300 && csi300.dates?.length);
  dom.csi300CompoundCard.hidden = !hasCsi300;
  if (hasCsi300) {
    dom.csi300CompoundMeta.textContent = `${csi300.indexName}（${csi300.code || '000300.SH'}）自 ${csi300.baseDate}（${csi300.baseValue.toFixed(2)} 点）至 ${csi300.latestDate}（${csi300.latestClose.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} 点 · 实际年化 ${csi300.actualCagr >= 0 ? '+' : ''}${csi300.actualCagr.toFixed(2)}%）· 数据来源：中证指数官网`;
    dom.csi300CompoundCaption.textContent = csi300.caption || '';
    renderCompoundGrowthChart(dom.csi300CompoundChart, csi300);
  }

  const dlv = detail.divLowVolCompoundGrowth;
  const hasDlv = Boolean(dlv && dlv.dates?.length);
  dom.divLowVolCompoundCard.hidden = !hasDlv;
  if (hasDlv) {
    dom.divLowVolCompoundMeta.textContent = `${dlv.indexName}（${dlv.code || 'H20269.CSI'}）自 ${dlv.baseDate}（${dlv.baseValue.toFixed(2)} 点）至 ${dlv.latestDate}（${dlv.latestClose.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} 点 · 实际年化 ${dlv.actualCagr >= 0 ? '+' : ''}${dlv.actualCagr.toFixed(2)}%）· 数据来源：中证指数官网`;
    dom.divLowVolCompoundCaption.textContent = dlv.caption || '';
    renderCompoundGrowthChart(dom.divLowVolCompoundChart, dlv);
  }
}

function isoWeekKey(dateStr) {
  const d = new Date(`${dateStr}T00:00:00Z`);
  const day = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - day);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  const weekNo = Math.ceil(((d - yearStart) / 86400000 + 1) / 7);
  return `${d.getUTCFullYear()}-W${String(weekNo).padStart(2, '0')}`;
}

function quantile(sorted, q) {
  if (!sorted.length) return 0;
  const pos = (sorted.length - 1) * q;
  const base = Math.floor(pos);
  const rest = pos - base;
  if (sorted[base + 1] !== undefined) {
    return sorted[base] + rest * (sorted[base + 1] - sorted[base]);
  }
  return sorted[base];
}

function computeStatsSeries(sa, cfg) {
  const metricObj = sa.metrics?.[cfg.metric] || sa.metrics?.dy;
  if (!metricObj) return null;

  const allDates = sa.dates || [];
  const allCloses = sa.closes || [];
  const allVals = metricObj.data || [];
  if (!allDates.length) return null;

  // 1. Slice by time range
  const lastDateStr = allDates[allDates.length - 1];
  const lastDate = new Date(`${lastDateStr}T00:00:00Z`);
  let startStr = allDates[0];
  let endStr = lastDateStr;

  if (cfg.range === '3Y' || cfg.range === '5Y' || cfg.range === '10Y') {
    const yrs = Number(cfg.range.replace('Y', ''));
    const d = new Date(lastDate);
    d.setUTCFullYear(d.getUTCFullYear() - yrs);
    startStr = d.toISOString().slice(0, 10);
  } else if (cfg.range === 'CUSTOM') {
    if (cfg.customStart) startStr = cfg.customStart;
    if (cfg.customEnd) endStr = cfg.customEnd;
  }

  const filtered = [];
  for (let i = 0; i < allDates.length; i += 1) {
    const dt = allDates[i];
    const v = allVals[i];
    if (dt >= startStr && dt <= endStr && typeof v === 'number' && !Number.isNaN(v)) {
      filtered.push({ date: dt, close: allCloses[i], val: v });
    }
  }
  if (!filtered.length) return null;

  // 2. Resample by freq (day / week / month)
  let points = filtered;
  if (cfg.freq === 'week' || cfg.freq === 'month') {
    const buckets = new Map();
    for (const row of filtered) {
      const key = cfg.freq === 'week' ? isoWeekKey(row.date) : row.date.slice(0, 7);
      buckets.set(key, row); // keep latest trading day in period
    }
    points = Array.from(buckets.values());
  }

  const dates = points.map((p) => p.date);
  const closes = points.map((p) => p.close);
  const values = points.map((p) => p.val);
  const sorted = [...values].sort((a, b) => a - b);

  const current = values[values.length - 1];
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  const variance = values.reduce((acc, v) => acc + (v - mean) ** 2, 0) / values.length;
  const std = Math.sqrt(variance) || 1e-6;
  const minVal = sorted[0];
  const maxVal = sorted[sorted.length - 1];
  const median = quantile(sorted, 0.5);
  const p20 = quantile(sorted, 0.2);
  const p80 = quantile(sorted, 0.8);
  const danger = metricObj.higherIsRisk ? p80 : p20;
  const opportunity = metricObj.higherIsRisk ? p20 : p80;
  const lessCount = sorted.filter((v) => v <= current).length;
  const percentile = (lessCount / sorted.length) * 100;
  const zScore = (current - mean) / std;

  // Point-in-time percentile relative to window distribution
  const percentiles = values.map((v) => {
    const cnt = sorted.filter((s) => s <= v).length;
    return Number(((cnt / sorted.length) * 100).toFixed(2));
  });

  // Moving average of metric
  const maPeriod = Number(cfg.ma) || 0;
  const maValues =
    maPeriod > 0
      ? values.map((_, idx) => {
          const from = Math.max(0, idx - maPeriod + 1);
          const slice = values.slice(from, idx + 1);
          return Number((slice.reduce((a, b) => a + b, 0) / slice.length).toFixed(2));
        })
      : [];

  return {
    metricObj,
    dates,
    closes,
    values,
    percentiles,
    maPeriod,
    maValues,
    stats: {
      current,
      percentile,
      danger,
      median,
      opportunity,
      indexClose: closes[closes.length - 1],
      max: maxVal,
      mean,
      min: minVal,
      stdPlus: mean + std,
      stdMinus: mean - std,
      zScore,
    },
  };
}

function renderCsiStatsCaption(sa, els, cfg) {
  const dyArr = sa.metrics?.dy?.data || [];
  const peArr = sa.metrics?.pe?.data || [];
  const dy = dyArr.length ? Number(dyArr[dyArr.length - 1]) : 2.3;
  const pe = peArr.length ? Number(peArr[peArr.length - 1]) : 18.5;
  const sp500Pe = Number(sa.sp500Pe) || 22.35;
  const h985 = Number(sa.h985LatestClose) || 6899.06;

  const baseReturn = dy + 5.0;
  const latestDate = new Date(`${sa.latestDate}T00:00:00Z`);
  const targetDate = new Date('2035-12-31T00:00:00Z');
  const yearsTo2035 = Math.max(1, (targetDate - latestDate) / (86400000 * 365.25));
  const yearsDisplay = Math.round(yearsTo2035);
  const valUpside = pe > 0 ? Math.max(0, (sp500Pe / pe - 1) * 100) : 0;
  const annualValBoost = pe > 0 && sp500Pe > pe ? ((sp500Pe / pe) ** (1 / yearsTo2035) - 1) * 100 : 0;
  const totalCagr = baseReturn + annualValBoost;
  const multiple = (1 + totalCagr / 100) ** yearsTo2035;
  const targetPoints = Math.round((h985 * multiple) / 100) * 100;

  els.caption.innerHTML = '';

  const p1 = document.createElement('p');
  p1.className = 'stats-caption-line';
  const link1 = document.createElement('button');
  link1.type = 'button';
  link1.className = 'stats-preset-link';
  link1.textContent = '（1）可选：10Y+股息率+统计分析';
  link1.addEventListener('click', () => {
    cfg.range = '10Y';
    cfg.metric = 'dy';
    cfg.view = 'chart';
    cfg.mode = 'value';
    if (state.currentDetail) renderStatsCard(state.currentDetail.statsAnalysis, els, cfg, renderCsiStatsCaption);
  });
  p1.appendChild(link1);
  p1.appendChild(
    document.createTextNode(
      `：用 ${dy.toFixed(2)}% 的股息率加上 5% 的业绩增长，长期中证全指的基础收益率就是 ${baseReturn.toFixed(2)}%。`,
    ),
  );

  const p2 = document.createElement('p');
  p2.className = 'stats-caption-line';
  const link2 = document.createElement('button');
  link2.type = 'button';
  link2.className = 'stats-preset-link';
  link2.textContent = '（2）可选：10Y+市盈率TTM+统计分析';
  link2.addEventListener('click', () => {
    cfg.range = '10Y';
    cfg.metric = 'pe';
    cfg.view = 'chart';
    cfg.mode = 'value';
    if (state.currentDetail) renderStatsCard(state.currentDetail.statsAnalysis, els, cfg, renderCsiStatsCaption);
  });
  p2.appendChild(link2);
  p2.appendChild(
    document.createTextNode(
      `：看估值变动，现在它的市盈率是 ${pe.toFixed(2)} 倍，标普500指数是 ${sp500Pe.toFixed(2)} 倍。中证全指代表 A 股全市场，标普 500 只代表美国的大盘股。所以，A 股全市场对标美国大盘股的比较方式，已经比较保守了。这里面有 ${valUpside.toFixed(1)}% 的空间。分摊到剩下的 ${yearsDisplay} 年上，大概就是每年 ${annualValBoost.toFixed(2)}% 左右。所以算下来也有 ${totalCagr.toFixed(2)}% 的年化回报。跟上面我们算的中证全指长期年化收益基本吻合。那么也就是说到 2035 年，也就是 ${yearsDisplay} 年之后，差不多有 ${multiple.toFixed(2)} 倍的涨幅，对应现在的中证全指全收益点位 ${h985.toFixed(2)} 点，差不多到时候能到达 ${targetPoints.toLocaleString()} 点的位置。`,
    ),
  );

  els.caption.appendChild(p1);
  els.caption.appendChild(p2);
}

function renderDlvStatsCaption(sa, els, cfg) {
  const dy10 = computeStatsSeries(sa, { ...cfg, range: '10Y', metric: 'dy', freq: 'week' });
  const pe10 = computeStatsSeries(sa, { ...cfg, range: '10Y', metric: 'pe', freq: 'week' });
  const dy = dy10 ? dy10.stats.current : 4.0;
  const dyPct = dy10 ? dy10.stats.percentile : 50.0;
  const pe = pe10 ? pe10.stats.current : 8.75;
  const peMean = pe10 ? pe10.stats.mean : 7.5;
  const pePct = pe10 ? pe10.stats.percentile : 50.0;
  const bond10y = Number(sa.bond10y) || 1.56;
  const csiAllPe = Number(sa.csiAllPe) || 16.36;
  const triClose = Number(sa.triLatestClose) || 25088.96;

  const spread = dy - bond10y;
  const baseTotalReturn = dy + 7.5; // 价格长期 7%~8% 中枢 + 股息率
  const discountPct = csiAllPe > 0 ? Math.max(0, (1 - pe / csiAllPe) * 100) : 0;
  const multiple10y = (1 + baseTotalReturn / 100) ** 10;
  const targetTri = Math.round((triClose * multiple10y) / 100) * 100;

  els.caption.innerHTML = '';

  const p1 = document.createElement('p');
  p1.className = 'stats-caption-line';
  const link1 = document.createElement('button');
  link1.type = 'button';
  link1.className = 'stats-preset-link';
  link1.textContent = '（1）可选：10Y+股息率+统计分析';
  link1.addEventListener('click', () => {
    cfg.range = '10Y';
    cfg.metric = 'dy';
    cfg.view = 'chart';
    cfg.mode = 'value';
    if (state.currentDetail) renderStatsCard(state.currentDetail.divLowVolStatsAnalysis, els, cfg, renderDlvStatsCaption);
  });
  p1.appendChild(link1);
  p1.appendChild(
    document.createTextNode(
      `：当前中证红利低波股息率为 ${dy.toFixed(2)}%（近 10 年分位 ${dyPct.toFixed(1)}%，高于 10 年期国债收益率 ${bond10y.toFixed(2)}% 约 ${spread >= 0 ? '+' : ''}${spread.toFixed(2)}%）。在价格指数长期 7%~8%（中枢 7.5%）增长的基础上叠加 ${dy.toFixed(2)}% 股息率，全收益长期基础年化回报约 ${baseTotalReturn.toFixed(2)}%，现金分红再投资让复利曲线更稳健。`,
    ),
  );

  const p2 = document.createElement('p');
  p2.className = 'stats-caption-line';
  const link2 = document.createElement('button');
  link2.type = 'button';
  link2.className = 'stats-preset-link';
  link2.textContent = '（2）可选：10Y+市盈率TTM+统计分析';
  link2.addEventListener('click', () => {
    cfg.range = '10Y';
    cfg.metric = 'pe';
    cfg.view = 'chart';
    cfg.mode = 'value';
    if (state.currentDetail) renderStatsCard(state.currentDetail.divLowVolStatsAnalysis, els, cfg, renderDlvStatsCaption);
  });
  p2.appendChild(link2);
  p2.appendChild(
    document.createTextNode(
      `：当前中证红利低波市盈率 TTM 为 ${pe.toFixed(2)} 倍（近 10 年均值 ${peMean.toFixed(2)} 倍、历史分位 ${pePct.toFixed(1)}%），相较中证全指（${csiAllPe.toFixed(2)} 倍）存在约 ${discountPct.toFixed(1)}% 的估值折价。低估值与高股息提供较厚安全边际，对应当前红利低波全收益点位 ${triClose.toFixed(2)} 点，若按 ${baseTotalReturn.toFixed(2)}% 年化复利测算，未来 10 年潜在涨幅约 ${multiple10y.toFixed(2)} 倍（约 ${targetTri.toLocaleString()} 点）。`,
    ),
  );

  els.caption.appendChild(p1);
  els.caption.appendChild(p2);
}

function renderStatsCard(sa, els, cfg, captionBuilder) {
  const hasData = Boolean(sa && sa.dates?.length);
  els.card.hidden = !hasData;
  if (!hasData) return;

  // Initialize custom date inputs once
  if (!cfg.customStart) {
    cfg.customStart = sa.dates[0];
    cfg.customEnd = sa.latestDate;
  }
  els.startDate.value = cfg.customStart;
  els.endDate.value = cfg.customEnd;
  els.customDates.hidden = cfg.range !== 'CUSTOM';

  // Sync active buttons
  for (const btn of els.rangeGroup.querySelectorAll('.stats-btn')) {
    btn.classList.toggle('active', btn.dataset.statsRange === cfg.range);
  }
  for (const btn of els.metricGroup.querySelectorAll('.stats-btn')) {
    btn.classList.toggle('active', btn.dataset.statsMetric === cfg.metric);
  }
  for (const btn of els.viewGroup.querySelectorAll('.stats-btn')) {
    btn.classList.toggle('active', btn.dataset.statsView === cfg.view);
  }
  for (const btn of els.modeGroup.querySelectorAll('.stats-mode-btn')) {
    btn.classList.toggle('active', btn.dataset.statsMode === cfg.mode);
  }
  els.freqSelect.value = cfg.freq;
  els.maSelect.value = String(cfg.ma);

  // Subbar quote
  const chg = Number(sa.latestChangePct) || 0;
  els.subbarQuote.textContent = `${Number(sa.latestClose).toFixed(2)}  ${chg >= 0 ? '+' : ''}${chg.toFixed(2)}%`;
  els.subbarQuote.className = `stats-subbar-quote ${chg >= 0 ? 'up' : 'down'}`;

  const computed = computeStatsSeries(sa, cfg);
  cfg.lastComputed = computed;
  if (!computed) return;

  const { metricObj, dates, closes, values, percentiles, maValues, maPeriod, stats } = computed;
  const srcLabel = sa.sourceLabel || '中证指数官网';
  els.meta.textContent = `最新交易日：${sa.latestDate} · 区间 ${dates[0]} 至 ${dates[dates.length - 1]}（${dates.length} 样本）· 数据来源：${srcLabel}`;
  els.activeMetricTitle.textContent = metricObj.label;
  els.modeValueBtn.textContent = metricObj.label;

  // Render left 12-row statistics column (plus ERP breakdown rows matching Wind)
  const fmt = (n) => Number(n).toFixed(2);
  const topRows = [['当前值', fmt(stats.current)]];
  if (cfg.metric === 'erp') {
    if (sa.latestEarningsYield !== undefined) {
      topRows.push(['1/市盈率(%)', fmt(sa.latestEarningsYield)]);
    }
    if (sa.bond10y !== undefined) {
      topRows.push([sa.bondLabel || '10年国债收益率', fmt(sa.bond10y)]);
    }
  }
  topRows.push(
    ['分位点', `${stats.percentile.toFixed(2)}%`],
    ['危险值', fmt(stats.danger)],
    ['中位数', fmt(stats.median)],
    ['机会值', fmt(stats.opportunity)],
    ['指数点位', Number(stats.indexClose).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })],
  );
  const bottomRows = [
    ['最大值', fmt(stats.max)],
    ['平均值', fmt(stats.mean)],
    ['最小值', fmt(stats.min)],
    ['标准差(+1)', fmt(stats.stdPlus)],
    ['标准差(-1)', fmt(stats.stdMinus)],
    ['z 分数', fmt(stats.zScore)],
  ];
  els.metricsCol.innerHTML = '';
  for (const [k, v] of topRows) {
    const row = document.createElement('div');
    row.className = 'stats-metric-row';
    row.innerHTML = `<span class="k"></span><span class="v"></span>`;
    row.querySelector('.k').textContent = k;
    row.querySelector('.v').textContent = v;
    els.metricsCol.appendChild(row);
  }
  const divider = document.createElement('div');
  divider.className = 'stats-metric-divider';
  els.metricsCol.appendChild(divider);
  for (const [k, v] of bottomRows) {
    const row = document.createElement('div');
    row.className = 'stats-metric-row';
    row.innerHTML = `<span class="k"></span><span class="v"></span>`;
    row.querySelector('.k').textContent = k;
    row.querySelector('.v').textContent = v;
    els.metricsCol.appendChild(row);
  }

  // Toggle chart vs table view
  const showTable = cfg.view === 'table';
  els.chartPanel.hidden = showTable;
  els.tablePanel.hidden = !showTable;

  if (showTable) {
    els.detailThead.innerHTML = `<tr><th>日期</th><th>${metricObj.label}</th><th>指数点位</th><th>历史分位点</th><th>z 分数</th></tr>`;
    els.detailTbody.innerHTML = '';
    const std = Math.max(1e-6, stats.stdPlus - stats.mean);
    for (let i = dates.length - 1; i >= Math.max(0, dates.length - 200); i -= 1) {
      const tr = document.createElement('tr');
      const z = (values[i] - stats.mean) / std;
      const cells = [
        dates[i],
        values[i].toFixed(2),
        closes[i].toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
        `${percentiles[i].toFixed(2)}%`,
        z.toFixed(2),
      ];
      for (const c of cells) {
        const td = document.createElement('td');
        td.textContent = c;
        tr.appendChild(td);
      }
      els.detailTbody.appendChild(tr);
    }
  } else {
    renderStatsAnalysisChart(els.chart, {
      dates,
      values,
      closes,
      percentiles,
      metricLabel: metricObj.label,
      higherIsRisk: Boolean(metricObj.higherIsRisk),
      mode: cfg.mode,
      stats,
      maValues,
      maPeriod,
    });
  }

  captionBuilder(sa, els, cfg);
}

function renderStatsAnalysis(detail) {
  renderStatsCard(detail.statsAnalysis, csiStatsEls, state.csiStats, renderCsiStatsCaption);
  renderStatsCard(detail.divLowVolStatsAnalysis, dlvStatsEls, state.dlvStats, renderDlvStatsCaption);
}

function bindStatsControls(els, cfg, getData, captionBuilder) {
  const rerender = (needResize = false) => {
    const sa = getData();
    if (sa) {
      renderStatsCard(sa, els, cfg, captionBuilder);
      if (needResize) resizeChart();
    }
  };
  for (const btn of els.rangeGroup.querySelectorAll('.stats-btn')) {
    btn.addEventListener('click', () => {
      cfg.range = btn.dataset.statsRange;
      rerender();
    });
  }
  els.startDate.addEventListener('change', () => {
    cfg.customStart = els.startDate.value;
    rerender();
  });
  els.endDate.addEventListener('change', () => {
    cfg.customEnd = els.endDate.value;
    rerender();
  });
  for (const btn of els.metricGroup.querySelectorAll('.stats-btn')) {
    btn.addEventListener('click', () => {
      cfg.metric = btn.dataset.statsMetric;
      rerender();
    });
  }
  els.freqSelect.addEventListener('change', () => {
    cfg.freq = els.freqSelect.value;
    rerender();
  });
  for (const btn of els.viewGroup.querySelectorAll('.stats-btn')) {
    btn.addEventListener('click', () => {
      cfg.view = btn.dataset.statsView;
      rerender(true);
    });
  }
  els.maSelect.addEventListener('change', () => {
    cfg.ma = Number(els.maSelect.value) || 0;
    rerender();
  });
  for (const btn of els.modeGroup.querySelectorAll('.stats-mode-btn')) {
    btn.addEventListener('click', () => {
      cfg.mode = btn.dataset.statsMode;
      rerender();
    });
  }
  els.exportBtn.addEventListener('click', () => {
    const c = cfg.lastComputed;
    if (!c) return;
    const header = `日期,${c.metricObj.label},指数点位,历史分位点(%)\n`;
    const body = c.dates.map((dt, i) => `${dt},${c.values[i]},${c.closes[i]},${c.percentiles[i]}`).join('\n');
    const blob = new Blob([`\uFEFF${header}${body}`], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${cfg.exportPrefix}_${c.metricObj.label}_${cfg.range}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  });
}

function signalToneClass(signal) {
  if (!signal) return 'tone-neutral';
  if (signal.includes('偏多')) return 'tone-positive';
  if (signal.includes('偏空') || signal.includes('偏热')) return 'tone-negative';
  if (signal.includes('偏冷')) return 'tone-cold';
  return 'tone-neutral';
}

function buildMiniStatsHtml(stats, metricKey, currentIndex) {
  const fmt = (n) => (typeof n === 'number' && !Number.isNaN(n) ? n.toFixed(2) : '--');
  const top = [['当前值', fmt(stats.current)]];
  if (metricKey === 'erp') {
    if (stats.earningsYield !== undefined) top.push(['1/市盈率(%)', fmt(stats.earningsYield)]);
    if (stats.bondYield10Y !== undefined) top.push(['10年国债收益率', fmt(stats.bondYield10Y)]);
  }
  top.push(
    ['分位点', `${fmt(stats.percentile)}%`],
    ['危险值', fmt(stats.danger)],
    ['中位数', fmt(stats.median)],
    ['机会值', fmt(stats.opportunity)],
    ['指数点位', Number(currentIndex || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })],
  );
  const bottom = [
    ['最大值', fmt(stats.max)],
    ['平均值', fmt(stats.mean)],
    ['最小值', fmt(stats.min)],
    ['标准差(+1)', fmt(stats.stdPlus1)],
    ['标准差(-1)', fmt(stats.stdMinus1)],
    ['z 分数', fmt(stats.zScore)],
  ];
  const rowHtml = ([k, v]) => `<div class="stats-metric-row"><span class="k">${k}</span><span class="v">${v}</span></div>`;
  return `${top.map(rowHtml).join('')}<div class="stats-metric-divider"></div>${bottom.map(rowHtml).join('')}`;
}

function renderSixDimStatsChart(container, sliceData, metricLabel, mode = 'value') {
  const vals = sliceData.values || [];
  const sorted = [...vals].sort((a, b) => a - b);
  const percentiles = vals.map((v) => {
    const cnt = sorted.filter((s) => s <= v).length;
    return Number(((cnt / Math.max(1, sorted.length)) * 100).toFixed(2));
  });
  const st = sliceData.stats || {};
  renderStatsAnalysisChart(container, {
    dates: sliceData.dates || [],
    values: vals,
    closes: sliceData.indexClose || [],
    percentiles,
    metricLabel,
    higherIsRisk: Boolean(sliceData.higherIsRisk),
    mode,
    stats: {
      danger: st.danger,
      median: st.median,
      opportunity: st.opportunity,
      mean: st.mean,
      stdPlus: st.stdPlus1,
      stdMinus: st.stdMinus1,
    },
    maValues: [],
    maPeriod: 0,
  });
}

function renderSixDimensions(detail) {
  disposeSixDimCharts();
  const root = dom.sixDimensionsView;
  root.innerHTML = '';

  const conclusion = detail.conclusion;
  const dims = detail.dimensions || [];

  // 1. TOP CONCLUSION CARD (first!)
  const concCard = document.createElement('section');
  concCard.className = 'card-block six-dim-conclusion-card';
  concCard.innerHTML = `
    <div class="six-dim-header-row">
      <div class="six-dim-title-group">
        <h2>${conclusion.title}</h2>
        <span class="six-dim-subtitle">${conclusion.subtitle}</span>
      </div>
      <div class="six-dim-badges">
        <span class="six-dim-signal-pill tone-accent">${conclusion.stance}</span>
        <span class="six-dim-signal-pill tone-neutral">中长期赔率 ${conclusion.longTermScore}</span>
        <span class="six-dim-signal-pill tone-neutral">右侧动量 ${conclusion.shortTermScore}</span>
      </div>
    </div>
    <div class="six-dim-conclusion-grid">
      <div id="six-dim-radar-chart" class="six-dim-radar-chart" role="img" aria-label="六维市场分析雷达图"></div>
      <div class="six-dim-summary-list" id="six-dim-summary-list"></div>
    </div>
    <div class="six-dim-note"></div>
    <div class="six-dim-source">
      <span>数据来源：${detail.dataSource}</span>
      <span>提示：点击右侧各维度条目可快速跳转至对应图表</span>
    </div>
  `;
  concCard.querySelector('.six-dim-note').textContent = conclusion.commentary;

  const summaryList = concCard.querySelector('#six-dim-summary-list');
  for (const d of dims) {
    const row = document.createElement('div');
    row.className = 'six-dim-summary-row';
    row.innerHTML = `
      <div class="six-dim-summary-left">
        <span class="six-dim-summary-idx">${d.order}</span>
        <span class="six-dim-summary-name">${d.radarLabel}</span>
      </div>
      <div class="six-dim-badges">
        <span class="six-dim-summary-status">${d.shortStatus.replace(/\n/g, ' · ')}</span>
        <span class="six-dim-signal-pill ${signalToneClass(d.signal)}">${d.signal}</span>
      </div>
    `;
    row.addEventListener('click', () => {
      const target = document.getElementById(`six-dim-card-${d.id}`);
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    summaryList.appendChild(row);
  }
  root.appendChild(concCard);

  // 2. SIX DIMENSION CARDS (top to bottom, 1 card per dimension)
  for (const d of dims) {
    const card = document.createElement('section');
    card.id = `six-dim-card-${d.id}`;
    card.className = 'card-block six-dim-card';

    const metricsHtml = (d.metrics || [])
      .map((m) => `<div class="six-dim-metric-chip"><span class="k">${m.label}</span><span class="v">${m.value}</span></div>`)
      .join('');

    let chartAreaHtml = '';
    if (d.chartType === 'statsPe') {
      chartAreaHtml = `
        <div class="six-dim-subbar">
          <div class="six-dim-tabs">
            <span class="six-dim-latest-badge"><b>中证全指 000985.CSI</b> · 上市以来（2005年至今）市盈率 TTM</span>
          </div>
          <div class="six-dim-tabs" data-pe-mode-group>
            <button type="button" class="six-dim-tab-btn active" data-mode="value">市盈率TTM</button>
            <button type="button" class="six-dim-tab-btn" data-mode="percentile">分位点</button>
            <button type="button" class="six-dim-tab-btn" data-mode="std">标准差</button>
          </div>
        </div>
        <div class="stats-chart-panel">
          <div class="stats-metrics-col">${buildMiniStatsHtml(d.chartData.stats, 'pe', d.chartData.currentIndex)}</div>
          <div class="stats-chart-wrap">
            <div id="six-dim-chart-valuation" class="six-dim-chart-box tall"></div>
          </div>
        </div>
      `;
    } else if (d.chartType === 'bondYield') {
      chartAreaHtml = `
        <div class="six-dim-subbar">
          <div class="six-dim-tabs" data-bond-tenor-group>
            <button type="button" class="six-dim-tab-btn active" data-tenor="y10">中国:国债收益率:10年</button>
            <button type="button" class="six-dim-tab-btn" data-tenor="y2">中国:国债收益率:2年</button>
          </div>
          <span class="six-dim-latest-badge" id="six-dim-bond-latest">最新值：<b>${d.chartData.latestY10}%</b>（${d.chartData.latestDate}）</span>
        </div>
        <div id="six-dim-chart-policy" class="six-dim-chart-box"></div>
      `;
    } else if (d.chartType === 'economyCycle') {
      chartAreaHtml = `
        <div class="six-dim-subbar">
          <div class="six-dim-tabs" data-eco-mode-group>
            <button type="button" class="six-dim-tab-btn active" data-eco-mode="pmi">中证全指 vs 制造业 PMI</button>
            <button type="button" class="six-dim-tab-btn" data-eco-mode="price">PPI / CPI 同比与非制造业 PMI</button>
          </div>
          <span class="six-dim-latest-badge">国家统计局月度官方序列（近 48 个月）</span>
        </div>
        <div id="six-dim-chart-economy" class="six-dim-chart-box tall"></div>
      `;
    } else if (d.chartType === 'assetCompareDual') {
      chartAreaHtml = `
        <div class="six-dim-dual-stack">
          <div class="six-dim-subpanel">
            <div class="six-dim-subbar">
              <span class="six-dim-latest-badge"><b>中证全指 000985.CSI · 近 10 年风险溢价（股债收益差）</b></span>
              <div class="six-dim-tabs" data-erp-mode-group>
                <button type="button" class="six-dim-tab-btn active" data-mode="value">风险溢价(%)</button>
                <button type="button" class="six-dim-tab-btn" data-mode="percentile">分位点</button>
                <button type="button" class="six-dim-tab-btn" data-mode="std">标准差</button>
              </div>
            </div>
            <div class="stats-chart-panel">
              <div class="stats-metrics-col">${buildMiniStatsHtml(d.chartData.erp.stats, 'erp', d.chartData.currentIndex)}</div>
              <div class="stats-chart-wrap">
                <div id="six-dim-chart-erp" class="six-dim-chart-box"></div>
              </div>
            </div>
          </div>
          <div class="six-dim-subpanel">
            <div class="six-dim-subbar">
              <span class="six-dim-latest-badge"><b>中证全指 000985.CSI · 近 10 年股息率（对比 10Y 国债收益率）</b></span>
              <div class="six-dim-tabs" data-dy-mode-group>
                <button type="button" class="six-dim-tab-btn active" data-mode="value">股息率(%)</button>
                <button type="button" class="six-dim-tab-btn" data-mode="percentile">分位点</button>
                <button type="button" class="six-dim-tab-btn" data-mode="std">标准差</button>
              </div>
            </div>
            <div class="stats-chart-panel">
              <div class="stats-metrics-col">${buildMiniStatsHtml(d.chartData.dy.stats, 'dy', d.chartData.currentIndex)}</div>
              <div class="stats-chart-wrap">
                <div id="six-dim-chart-dy" class="six-dim-chart-box"></div>
              </div>
            </div>
          </div>
        </div>
      `;
    } else if (d.chartType === 'marginDual') {
      chartAreaHtml = `
        <div class="six-dim-dual-stack">
          <div class="six-dim-subpanel">
            <div class="six-dim-subbar">
              <span class="six-dim-latest-badge"><b>中国：融资余额（万亿元）</b> · 近一年日度走势</span>
              <span class="six-dim-latest-badge">最新值：<b>${d.chartData.latestRzyeWan}万亿元</b>（${d.chartData.latestDate}）</span>
            </div>
            <div id="six-dim-chart-margin-bal" class="six-dim-chart-box compact"></div>
          </div>
          <div class="six-dim-subpanel">
            <div class="six-dim-subbar">
              <span class="six-dim-latest-badge"><b>融资交易额规模分析（频率：日）~ 期间净买入额（亿元）</b></span>
              <span class="six-dim-latest-badge">正值=净买入 · 负值=净偿还</span>
            </div>
            <div id="six-dim-chart-margin-net" class="six-dim-chart-box compact"></div>
          </div>
        </div>
      `;
    } else if (d.chartType === 'technicalMa') {
      chartAreaHtml = `
        <div class="six-dim-subbar">
          <span class="six-dim-latest-badge"><b>中证全指（000985.CSI）</b> · 近 120 交易日 K 线与 MA5 / MA10（加粗） / MA20 / MA60</span>
          <span class="six-dim-latest-badge">右侧动量趋势观察</span>
        </div>
        <div id="six-dim-chart-technical" class="six-dim-chart-box tall"></div>
      `;
    }

    card.innerHTML = `
      <div class="six-dim-header-row">
        <div class="six-dim-title-group">
          <h2>${d.title}</h2>
          <span class="six-dim-subtitle">${d.subtitle}</span>
        </div>
        <div class="six-dim-badges">
          <span class="six-dim-signal-pill ${signalToneClass(d.signal)}">${d.signal}</span>
        </div>
      </div>
      <div class="six-dim-metrics-strip">${metricsHtml}</div>
      ${chartAreaHtml}
      <div class="six-dim-note"></div>
      <div class="six-dim-source"><span>官方数据源：${d.source}</span></div>
    `;
    card.querySelector('.six-dim-note').textContent = d.commentary;
    root.appendChild(card);
  }

  // 3. Render all ECharts instances after DOM is mounted
  renderSixDimRadarChart(document.getElementById('six-dim-radar-chart'), conclusion);

  for (const d of dims) {
    if (d.chartType === 'statsPe') {
      const box = document.getElementById('six-dim-chart-valuation');
      renderSixDimStatsChart(box, d.chartData, '市盈率TTM', 'value');
      const grp = document.querySelector('#six-dim-card-valuation [data-pe-mode-group]');
      grp?.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-mode]');
        if (!btn) return;
        for (const b of grp.querySelectorAll('button')) b.classList.toggle('active', b === btn);
        renderSixDimStatsChart(box, d.chartData, '市盈率TTM', btn.dataset.mode);
      });
    } else if (d.chartType === 'bondYield') {
      const box = document.getElementById('six-dim-chart-policy');
      const latestEl = document.getElementById('six-dim-bond-latest');
      renderSixDimBondChart(box, d.chartData, 'y10');
      const grp = document.querySelector('#six-dim-card-policy [data-bond-tenor-group]');
      grp?.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-tenor]');
        if (!btn) return;
        for (const b of grp.querySelectorAll('button')) b.classList.toggle('active', b === btn);
        const tenor = btn.dataset.tenor;
        const val = tenor === 'y2' ? d.chartData.latestY2 : d.chartData.latestY10;
        if (latestEl) latestEl.innerHTML = `最新值：<b>${val != null ? `${val}%` : '--'}</b>（${d.chartData.latestDate}）`;
        renderSixDimBondChart(box, d.chartData, tenor);
      });
    } else if (d.chartType === 'economyCycle') {
      const box = document.getElementById('six-dim-chart-economy');
      renderSixDimEconomyChart(box, d.chartData, 'pmi');
      const grp = document.querySelector('#six-dim-card-economy [data-eco-mode-group]');
      grp?.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-eco-mode]');
        if (!btn) return;
        for (const b of grp.querySelectorAll('button')) b.classList.toggle('active', b === btn);
        renderSixDimEconomyChart(box, d.chartData, btn.dataset.ecoMode);
      });
    } else if (d.chartType === 'assetCompareDual') {
      const erpBox = document.getElementById('six-dim-chart-erp');
      const dyBox = document.getElementById('six-dim-chart-dy');
      renderSixDimStatsChart(erpBox, d.chartData.erp, '风险溢价(%)', 'value');
      renderSixDimStatsChart(dyBox, d.chartData.dy, '股息率(%)', 'value');

      const erpGrp = document.querySelector('#six-dim-card-assetCompare [data-erp-mode-group]');
      erpGrp?.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-mode]');
        if (!btn) return;
        for (const b of erpGrp.querySelectorAll('button')) b.classList.toggle('active', b === btn);
        renderSixDimStatsChart(erpBox, d.chartData.erp, '风险溢价(%)', btn.dataset.mode);
      });
      const dyGrp = document.querySelector('#six-dim-card-assetCompare [data-dy-mode-group]');
      dyGrp?.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-mode]');
        if (!btn) return;
        for (const b of dyGrp.querySelectorAll('button')) b.classList.toggle('active', b === btn);
        renderSixDimStatsChart(dyBox, d.chartData.dy, '股息率(%)', btn.dataset.mode);
      });
    } else if (d.chartType === 'marginDual') {
      renderSixDimMarginBalChart(document.getElementById('six-dim-chart-margin-bal'), d.chartData);
      renderSixDimMarginNetChart(document.getElementById('six-dim-chart-margin-net'), d.chartData);
    } else if (d.chartType === 'technicalMa') {
      renderSixDimTechnicalChart(document.getElementById('six-dim-chart-technical'), d.chartData);
    }
  }
}

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function renderBookDetail(detail) {
  disposeBookMindmap();
  const root = dom.bookDetailView;
  root.innerHTML = '';
  const b = detail.book;
  if (!b) return;

  // 0. Book Hero Card (Cover + Metadata + External Links)
  const hero = document.createElement('section');
  hero.className = 'card-block book-hero-card';
  const tagsHtml = (b.tags || []).map((t) => `<span class="book-tag-pill">${escapeHtml(t)}</span>`).join('');
  const linksHtml = [
    b.doubanUrl
      ? `<a class="book-ext-link" href="${escapeHtml(b.doubanUrl)}" target="_blank" rel="noopener noreferrer">豆瓣 ${escapeHtml(b.doubanRating || '详情')} ↗</a>`
      : '',
    b.sourceUrl
      ? `<a class="book-ext-link" href="${escapeHtml(b.sourceUrl)}" target="_blank" rel="noopener noreferrer">书语随行原页 ↗</a>`
      : '',
  ]
    .filter(Boolean)
    .join('');

  hero.innerHTML = `
    <div class="book-cover-wrap">
      ${
        b.coverUrl
          ? `<img src="${escapeHtml(b.coverUrl)}" alt="${escapeHtml(b.title)}" referrerpolicy="no-referrer" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'book-cover-fallback',textContent:this.alt}))" />`
          : `<div class="book-cover-fallback">${escapeHtml(b.title)}</div>`
      }
    </div>
    <div class="book-hero-meta">
      <div class="book-hero-top">
        <div class="book-hero-tags">
          <span class="book-tag-pill">#${escapeHtml(b.seqNo)}</span>
          ${tagsHtml}
        </div>
        <div class="book-ext-links">${linksHtml}</div>
      </div>
      <div class="book-meta-grid">
        <div class="book-meta-kv"><span class="k">作者</span><span class="v">${escapeHtml(b.author || '--')}</span></div>
        ${b.translator ? `<div class="book-meta-kv"><span class="k">译者</span><span class="v">${escapeHtml(b.translator)}</span></div>` : ''}
        <div class="book-meta-kv"><span class="k">出版社</span><span class="v">${escapeHtml(b.publisher || '--')}</span></div>
        <div class="book-meta-kv"><span class="k">出版年份</span><span class="v">${escapeHtml(b.publishYear || '--')}</span></div>
        <div class="book-meta-kv"><span class="k">精讲时长</span><span class="v">${escapeHtml(b.audioDuration || '--')}</span></div>
        ${b.publishAt ? `<div class="book-meta-kv"><span class="k">收录日期</span><span class="v">${escapeHtml(b.publishAt)}</span></div>` : ''}
      </div>
    </div>
  `;
  root.appendChild(hero);

  // Block 1: 内容简介
  const introCard = document.createElement('section');
  introCard.className = 'card-block';
  introCard.innerHTML = `
    <div class="book-block-header">
      <div class="book-block-title">
        <h2>内容简介</h2>
      </div>
    </div>
    <p class="book-intro-text"></p>
  `;
  introCard.querySelector('.book-intro-text').textContent = b.intro || '暂无内容简介。';
  root.appendChild(introCard);

  // Block 2: 核心要点脑图
  const mindmapCard = document.createElement('section');
  mindmapCard.className = 'card-block';
  mindmapCard.innerHTML = `
    <div class="book-block-header">
      <div class="book-block-title">
        <h2>核心要点脑图</h2>
        <span class="book-block-count">点击节点可折叠/展开 · 滚轮缩放 · 拖拽平移</span>
      </div>
      <div class="six-dim-tabs">
        <button type="button" class="six-dim-tab-btn active" data-mm-depth="3">全部展开</button>
        <button type="button" class="six-dim-tab-btn" data-mm-depth="1">收起至一级</button>
        <button type="button" class="six-dim-tab-btn" data-mm-reset="1">重置视图</button>
      </div>
    </div>
    <div id="book-mindmap-chart" class="book-mindmap-chart" role="img" aria-label="${escapeHtml(b.title)} 核心要点脑图"></div>
  `;
  root.appendChild(mindmapCard);

  // Block 3: 可纵向伸缩的章节总结
  const chapters = b.chapters || [];
  const chaptersCard = document.createElement('section');
  chaptersCard.className = 'card-block';
  chaptersCard.innerHTML = `
    <div class="book-block-header">
      <div class="book-block-title">
        <h2>章节总结</h2>
        <span class="book-block-count">共 ${chapters.length} 个核心章节 · 点击展开要点</span>
      </div>
      <div class="six-dim-tabs">
        <button type="button" class="six-dim-tab-btn" data-ch-action="expand-all">全部展开</button>
        <button type="button" class="six-dim-tab-btn" data-ch-action="collapse-all">全部收起</button>
      </div>
    </div>
    <div class="book-chapters-list" id="book-chapters-list"></div>
  `;
  const chListEl = chaptersCard.querySelector('#book-chapters-list');
  chapters.forEach((ch, idx) => {
    const item = document.createElement('div');
    const isOpen = idx === 0;
    item.className = `book-chapter-item${isOpen ? ' is-open' : ''}`;
    const numStr = String(ch.index ?? idx + 1).padStart(2, '0');
    const pts = ch.points || [];
    const ptsHtml = pts.map((p) => `<li>${escapeHtml(p)}</li>`).join('');
    item.innerHTML = `
      <button type="button" class="book-chapter-toggle" aria-expanded="${isOpen}">
        <div class="book-chapter-left">
          <span class="book-chapter-num">${numStr}</span>
          <span class="book-chapter-title">${escapeHtml(ch.title)}</span>
        </div>
        <div class="book-chapter-right">
          <span class="book-block-count">${pts.length} 条要点</span>
          <span class="book-chapter-chevron">▾</span>
        </div>
      </button>
      <div class="book-chapter-body"${isOpen ? '' : ' hidden'}>
        <ul class="book-chapter-points">${ptsHtml}</ul>
      </div>
    `;
    const toggleBtn = item.querySelector('.book-chapter-toggle');
    const bodyEl = item.querySelector('.book-chapter-body');
    toggleBtn.addEventListener('click', () => {
      const nextOpen = !item.classList.contains('is-open');
      item.classList.toggle('is-open', nextOpen);
      toggleBtn.setAttribute('aria-expanded', String(nextOpen));
      bodyEl.hidden = !nextOpen;
    });
    chListEl.appendChild(item);
  });

  chaptersCard.querySelector('[data-ch-action="expand-all"]')?.addEventListener('click', () => {
    for (const item of chListEl.querySelectorAll('.book-chapter-item')) {
      item.classList.add('is-open');
      item.querySelector('.book-chapter-toggle')?.setAttribute('aria-expanded', 'true');
      const body = item.querySelector('.book-chapter-body');
      if (body) body.hidden = false;
    }
  });
  chaptersCard.querySelector('[data-ch-action="collapse-all"]')?.addEventListener('click', () => {
    for (const item of chListEl.querySelectorAll('.book-chapter-item')) {
      item.classList.remove('is-open');
      item.querySelector('.book-chapter-toggle')?.setAttribute('aria-expanded', 'false');
      const body = item.querySelector('.book-chapter-body');
      if (body) body.hidden = true;
    }
  });
  root.appendChild(chaptersCard);

  // Block 4: 相关金句
  const quotes = b.quotes || [];
  const quotesCard = document.createElement('section');
  quotesCard.className = 'card-block';
  quotesCard.innerHTML = `
    <div class="book-block-header">
      <div class="book-block-title">
        <h2>相关金句</h2>
        <span class="book-block-count">${quotes.length} 条精选</span>
      </div>
    </div>
    ${
      quotes.length
        ? `<div class="book-quotes-grid">${quotes
            .map((q) => `<blockquote class="book-quote-card">“${escapeHtml(q)}”</blockquote>`)
            .join('')}</div>`
        : `<div class="book-empty-box"><span>该书暂未收录相关金句。</span></div>`
    }
  `;
  root.appendChild(quotesCard);

  // Block 5: 相关感悟
  const thoughts = b.thoughts || [];
  const thoughtsCard = document.createElement('section');
  thoughtsCard.className = 'card-block';
  thoughtsCard.innerHTML = `
    <div class="book-block-header">
      <div class="book-block-title">
        <h2>相关感悟</h2>
        <span class="book-block-count">${thoughts.length ? `${thoughts.length} 篇关联感悟` : '暂未关联每日感悟'}</span>
      </div>
    </div>
    ${
      thoughts.length
        ? `<div class="book-thoughts-grid">${thoughts
            .map(
              (t) => `
          <article class="book-thought-card">
            ${t.date ? `<span class="book-thought-date">${escapeHtml(t.date)}</span>` : ''}
            ${t.reason ? `<div class="book-thought-reason">${escapeHtml(t.reason)}</div>` : ''}
            <p class="book-thought-content">${escapeHtml(t.content)}</p>
          </article>`,
            )
            .join('')}</div>`
        : `<div class="book-empty-box">
            <span>书语随行原站暂未为《${escapeHtml(b.title)}》关联每日感悟，可点击下方「AI 研究助手」一键生成结合投资实战的深度阅读感悟。</span>
            <button type="button" class="six-dim-tab-btn" id="book-ask-ai-reflection">去 AI 助手生成感悟 ↓</button>
          </div>`
    }
  `;
  thoughtsCard.querySelector('#book-ask-ai-reflection')?.addEventListener('click', () => {
    const aiBtn = document.getElementById('ai-analyze-btn');
    if (aiBtn) {
      aiBtn.scrollIntoView({ behavior: 'smooth', block: 'center' });
      aiBtn.click();
    }
  });
  root.appendChild(thoughtsCard);

  // Render interactive mindmap chart after mounting DOM
  const mmContainer = document.getElementById('book-mindmap-chart');
  renderBookMindmapChart(mmContainer, b.mindmapTree, { initialTreeDepth: 3 });

  for (const btn of mindmapCard.querySelectorAll('[data-mm-depth]')) {
    btn.addEventListener('click', () => {
      for (const other of mindmapCard.querySelectorAll('[data-mm-depth]')) {
        other.classList.toggle('active', other === btn);
      }
      renderBookMindmapChart(mmContainer, b.mindmapTree, { initialTreeDepth: Number(btn.dataset.mmDepth) });
    });
  }
  mindmapCard.querySelector('[data-mm-reset]')?.addEventListener('click', () => {
    renderBookMindmapChart(mmContainer, b.mindmapTree, { initialTreeDepth: 3 });
    for (const btn of mindmapCard.querySelectorAll('[data-mm-depth]')) {
      btn.classList.toggle('active', btn.dataset.mmDepth === '3');
    }
  });
}

let paperTranslateSeq = 0;

function renderSimpleMarkdown(mdText) {
  const escaped = escapeHtml(mdText || '');
  const lines = escaped.split(/\r?\n/);
  const out = [];
  let inList = false;
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      if (inList) {
        out.push('</ul>');
        inList = false;
      }
      continue;
    }
    const formatted = line
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/`([^`]+)`/g, '<code>$1</code>');
    if (/^[-*•]\s+/.test(line) || /^\d+\.\s+/.test(line)) {
      if (!inList) {
        out.push('<ul>');
        inList = true;
      }
      out.push(`<li>${formatted.replace(/^([-*•]|\d+\.)\s+/, '')}</li>`);
    } else if (/^#{1,4}\s+/.test(line)) {
      if (inList) {
        out.push('</ul>');
        inList = false;
      }
      out.push(`<p><strong>${formatted.replace(/^#{1,4}\s+/, '')}</strong></p>`);
    } else {
      if (inList) {
        out.push('</ul>');
        inList = false;
      }
      out.push(`<p>${formatted}</p>`);
    }
  }
  if (inList) out.push('</ul>');
  return out.join('');
}

function renderPaperRightPane(rightBodyEl, paper, trData) {
  const isChinese = Boolean(trData?.isChinese ?? paper.isChinese);
  const zhTitle = trData?.zhTitle || paper.zhTitle || '';
  const zhAbstract = trData?.zhAbstract || paper.zhAbstract || '';
  const zhSections = trData?.zhSections || paper.zhSections || [];
  const aiInterpretation = trData?.aiInterpretation || paper.aiInterpretation || '';
  const model = trData?.model || paper.model || '';
  const translatedAt = trData?.translatedAt || paper.translatedAt || '';

  const parts = [];
  if (isChinese) {
    parts.push(`<div class="paper-zh-skip-banner">原文为中文，无需翻译 — 以下为您呈现功能医学 AI 深度解读</div>`);
  } else {
    if (zhTitle) {
      parts.push(`<h3 class="paper-orig-title">${escapeHtml(zhTitle)}</h3>`);
    }
    if (zhAbstract) {
      parts.push(`
        <div class="paper-section">
          <h3>摘要（中文翻译）</h3>
          ${zhAbstract
            .split(/\n+/)
            .filter((p) => p.trim())
            .map((p) => `<p>${escapeHtml(p)}</p>`)
            .join('')}
        </div>
      `);
    }
    if (Array.isArray(zhSections) && zhSections.length) {
      for (const sec of zhSections) {
        parts.push(`
          <div class="paper-section">
            <h3>${escapeHtml(sec.heading || '核心章节')}</h3>
            ${String(sec.content || '')
              .split(/\n+/)
              .filter((p) => p.trim())
              .map((p) => `<p>${escapeHtml(p)}</p>`)
              .join('')}
          </div>
        `);
      }
    }
  }

  parts.push(`
    <div class="paper-ai-block">
      <div class="paper-ai-block-head">
        <h3>AI 功能医学深度解读</h3>
        <span class="card-meta">${escapeHtml([model, translatedAt].filter(Boolean).join(' · '))}</span>
      </div>
      <div class="paper-ai-markdown">${renderSimpleMarkdown(aiInterpretation || '暂无解读内容')}</div>
    </div>
  `);

  rightBodyEl.innerHTML = parts.join('');
}

async function fetchPaperTranslation(pmcid, rightBodyEl, paper, force = false) {
  const seq = ++paperTranslateSeq;
  rightBodyEl.innerHTML = `
    <div class="paper-loading-box">
      ${paper.isChinese ? '原文为中文，正在生成功能医学 AI 深度解读…' : '正在调用大模型生成中文翻译与功能医学 AI 深度解读（完成后将自动缓存至本地 papers 目录）…'}
    </div>
  `;
  try {
    const resp = await fetch('/api/papers/translate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: pmcid, force }),
    });
    const data = await resp.json();
    if (seq !== paperTranslateSeq) return;
    if (!resp.ok) throw new Error(data.error || '翻译与解读失败');
    renderPaperRightPane(rightBodyEl, paper, data);
    if (data.zhTitle && state.currentDetail?.id === pmcid) {
      dom.stageTitle.textContent = data.zhTitle;
    }
  } catch (err) {
    if (seq !== paperTranslateSeq) return;
    rightBodyEl.innerHTML = `
      <div class="paper-loading-box">
        生成失败：${escapeHtml(err.message)}<br/>
        <button type="button" class="btn-secondary" style="margin-top:10px" id="paper-retry-tr-btn">重试翻译与解读</button>
      </div>
    `;
    rightBodyEl.querySelector('#paper-retry-tr-btn')?.addEventListener('click', () => {
      fetchPaperTranslation(pmcid, rightBodyEl, paper, true);
    });
  }
}

let paperVideoPollTimer = null;

function stopPaperVideoPoll() {
  if (paperVideoPollTimer) {
    clearInterval(paperVideoPollTimer);
    paperVideoPollTimer = null;
  }
}

function fmtDurationMinSec(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
}

function renderPaperVideoSection(videoHostEl, pmcid, mediaCopy, videoStatus) {
  if (!videoHostEl) return;
  const st = videoStatus || { running: false, ready: false, progressPct: 0 };
  const estStr = mediaCopy?.estimatedDurationSec ? fmtDurationMinSec(mediaCopy.estimatedDurationSec) : '约 05:00';
  const durStr = st.durationSec ? fmtDurationMinSec(st.durationSec) : estStr;

  let bodyHtml = '';
  if (st.running) {
    bodyHtml = `
      <div class="paper-video-progress">
        <div class="paper-video-progress-head">
          <span>${escapeHtml(st.stage || '正在合成科普视频…')}</span>
          <strong>${Number(st.progressPct || 0)}%</strong>
        </div>
        <div class="paper-video-bar"><div class="paper-video-bar-fill" style="width:${Math.max(4, Number(st.progressPct || 0))}%"></div></div>
        <p class="card-meta" style="margin:6px 0 0">统一视觉体系 720p 高清渲染 + 中文神经网络配音 + 同步字幕，约需 15~30 秒…</p>
      </div>
    `;
  } else if (st.ready && st.videoUrl) {
    const cacheBust = `&t=${Date.now()}`;
    bodyHtml = `
      <div class="paper-video-ready">
        <video class="paper-video-player" controls preload="metadata" src="${escapeHtml(st.videoUrl + cacheBust)}"></video>
        <div class="paper-video-meta-row">
          <span class="card-meta">时长：<b>${escapeHtml(durStr)}</b> · 大小：<b>${st.fileSizeMb ?? '--'} MB</b>${st.generatedAt ? ` · 生成于 ${escapeHtml(st.generatedAt)}` : ''}</span>
          <div class="paper-video-actions">
            <a class="paper-media-btn is-primary" href="${escapeHtml(st.downloadUrl || (st.videoUrl + '&download=1'))}" download="${escapeHtml(pmcid)}_functional_medicine.mp4">⬇ 导出下载 MP4</a>
            <button type="button" class="paper-media-btn" data-action="regen-video">↻ 重新生成视频</button>
          </div>
        </div>
      </div>
    `;
  } else {
    bodyHtml = `
      <div class="paper-video-empty">
        ${st.error ? `<p class="paper-video-error">上次生成失败：${escapeHtml(st.error)}</p>` : ''}
        <p class="card-meta" style="margin:0 0 10px">
          将上方完整文案与 8 镜脚本一键合成 <b>${escapeHtml(estStr)}</b> 严谨科普视频（1280×720 HD · 统一临床科普视觉风格 · 神经网络中文配音 · 逐句同步字幕）。
        </p>
        <div class="paper-video-controls">
          <label class="paper-voice-label">
            配音音色：
            <select class="paper-voice-select" id="paper-voice-select">
              <option value="zh-CN-XiaoxiaoNeural" selected>晓晓（温和专业女声）</option>
              <option value="zh-CN-YunxiNeural">云希（沉稳科普男声）</option>
              <option value="zh-CN-XiaoyiNeural">晓伊（清爽知性女声）</option>
            </select>
          </label>
          <button type="button" class="paper-media-btn is-primary" data-action="gen-video">🎬 生成并导出 5 分钟科普视频 (MP4)</button>
        </div>
      </div>
    `;
  }

  videoHostEl.innerHTML = `
    <div class="paper-video-box">
      <div class="paper-video-head">
        <h4>🎬 5 分钟严谨科普视频导出</h4>
        <span class="paper-lang-badge">风格一致 · 1280×720 MP4</span>
      </div>
      ${bodyHtml}
    </div>
  `;

  const startGen = async (force) => {
    const voiceSel = videoHostEl.querySelector('#paper-voice-select');
    const voice = voiceSel?.value || 'zh-CN-XiaoxiaoNeural';
    renderPaperVideoSection(videoHostEl, pmcid, mediaCopy, {
      running: true,
      ready: false,
      progressPct: 6,
      stage: '正在启动视频渲染任务…',
    });
    try {
      const resp = await fetch('/api/papers/video/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: pmcid, force, voice }),
      });
      const stData = await resp.json();
      if (!resp.ok) throw new Error(stData.error || '启动视频生成失败');
      renderPaperVideoSection(videoHostEl, pmcid, mediaCopy, stData);
      if (stData.running) {
        pollPaperVideoStatus(videoHostEl, pmcid, mediaCopy);
      }
    } catch (err) {
      renderPaperVideoSection(videoHostEl, pmcid, mediaCopy, {
        running: false,
        ready: false,
        progressPct: 0,
        error: err.message,
      });
    }
  };

  videoHostEl.querySelector('[data-action="gen-video"]')?.addEventListener('click', () => startGen(false));
  videoHostEl.querySelector('[data-action="regen-video"]')?.addEventListener('click', () => startGen(true));

  const videoEl = videoHostEl.querySelector('.paper-video-player');
  if (videoEl) {
    videoEl.muted = false;
    videoEl.volume = 1.0;
    videoEl.addEventListener('play', () => {
      if (videoEl.volume === 0) videoEl.volume = 1.0;
    });
  }
}

function pollPaperVideoStatus(videoHostEl, pmcid, mediaCopy) {
  stopPaperVideoPoll();
  paperVideoPollTimer = setInterval(async () => {
    if (state.currentDetail?.id !== pmcid) {
      stopPaperVideoPoll();
      return;
    }
    try {
      const resp = await fetch(`/api/papers/video/status?id=${encodeURIComponent(pmcid)}`, { cache: 'no-store' });
      if (!resp.ok) return;
      const st = await resp.json();
      renderPaperVideoSection(videoHostEl, pmcid, mediaCopy, st);
      if (!st.running) {
        stopPaperVideoPoll();
      }
    } catch (_) {
      // Ignore transient poll errors
    }
  }, 2000);
}

function renderPaperMediaPane(mediaBodyEl, paper, mediaCopy, videoStatus) {
  const pmcid = paper.pmcid;
  if (!mediaCopy) {
    mediaBodyEl.innerHTML = `
      <div class="paper-media-empty">
        <p>以<strong>资深营养师的深厚功能医学功底</strong>旁征博引，将本文核心发现整理为<strong>科学严谨、重点突出、高传播度</strong>的大众科普自媒体文案，并在下方导出风格统一的 <strong>5 分钟高清科普视频 (MP4)</strong>。</p>
        <button type="button" class="paper-media-btn is-primary" id="paper-gen-media-btn">✨ 生成自媒体科普文案</button>
      </div>
    `;
    mediaBodyEl.querySelector('#paper-gen-media-btn')?.addEventListener('click', () => {
      fetchPaperMediaCopy(pmcid, mediaBodyEl, paper, false);
    });
    return;
  }

  const tagsHtml = (mediaCopy.tags || [])
    .map((t) => `<span class="paper-media-tag">${escapeHtml(t)}</span>`)
    .join('');
  const altTitlesHtml = (mediaCopy.altTitles || []).length
    ? `<div class="paper-media-alts"><span>备选爆款标题：</span>${mediaCopy.altTitles.map((t, i) => `<div class="paper-media-alt-item">${i + 1}. ${escapeHtml(t)}</div>`).join('')}</div>`
    : '';
  const scenesHtml = (mediaCopy.scenes || [])
    .map(
      (sc) => `
      <div class="paper-scene-item">
        <div class="paper-scene-head">
          <span class="paper-scene-tag">${escapeHtml(sc.chapterTag || `0${sc.index}`)}</span>
          <strong>${escapeHtml(sc.headline || '')}</strong>
        </div>
        <div class="paper-scene-pts">${(sc.keyPoints || []).map((k) => `<span>• ${escapeHtml(k)}</span>`).join('')}</div>
        <p class="paper-scene-narr">${escapeHtml(sc.narration || '')}</p>
      </div>
    `,
    )
    .join('');

  mediaBodyEl.innerHTML = `
    <div class="paper-media-header-card">
      <div class="paper-media-title-label">主推吸睛标题</div>
      <h3 class="paper-media-hook">${escapeHtml(mediaCopy.hookTitle || '')}</h3>
      ${altTitlesHtml}
      <div class="paper-media-meta-tags">
        <span class="card-meta">目标受众：${escapeHtml(mediaCopy.targetAudience || paper.subGroupLabel)}</span>
        <span class="card-meta">口播字数：${mediaCopy.narrationChars || 0} 字 · 预计时长 ${fmtDurationMinSec(mediaCopy.estimatedDurationSec || 300)}</span>
      </div>
      <div class="paper-media-tags">${tagsHtml}</div>
    </div>

    <div class="paper-media-article-wrap">
      <div class="paper-ai-block-head">
        <h3>完整自媒体科普文案</h3>
        <div class="paper-media-toolbar">
          <button type="button" class="paper-media-btn" id="paper-copy-media-btn">📋 复制完整文案</button>
          <button type="button" class="paper-media-btn" id="paper-regen-media-btn">↻ 重新生成文案</button>
        </div>
      </div>
      <div class="paper-ai-markdown paper-media-article">${renderSimpleMarkdown(mediaCopy.fullArticle || '')}</div>
    </div>

    <details class="paper-scenes-details">
      <summary>查看 8 分镜视频脚本与口播逐字稿（共 ${(mediaCopy.scenes || []).length} 镜）</summary>
      <div class="paper-scenes-list">${scenesHtml}</div>
    </details>

    <div id="paper-video-section"></div>
  `;

  mediaBodyEl.querySelector('#paper-copy-media-btn')?.addEventListener('click', async (ev) => {
    const btn = ev.currentTarget;
    const fullText = [
      mediaCopy.hookTitle || '',
      '',
      mediaCopy.fullArticle || '',
      '',
      (mediaCopy.tags || []).join(' '),
    ].join('\n');
    try {
      await navigator.clipboard.writeText(fullText);
      btn.textContent = '✓ 已复制';
      setTimeout(() => {
        btn.textContent = '📋 复制完整文案';
      }, 1800);
    } catch {
      btn.textContent = '复制失败';
    }
  });

  mediaBodyEl.querySelector('#paper-regen-media-btn')?.addEventListener('click', () => {
    fetchPaperMediaCopy(pmcid, mediaBodyEl, paper, true);
  });

  const videoHost = mediaBodyEl.querySelector('#paper-video-section');
  renderPaperVideoSection(videoHost, pmcid, mediaCopy, videoStatus);
  if (videoStatus?.running) {
    pollPaperVideoStatus(videoHost, pmcid, mediaCopy);
  }
}

async function fetchPaperMediaCopy(pmcid, mediaBodyEl, paper, force = false) {
  mediaBodyEl.innerHTML = `
    <div class="paper-loading-box">
      正在以资深营养师的功能医学功底旁征博引，创作高传播度自媒体科普文案与 5 分钟 8 分镜视频脚本…
    </div>
  `;
  try {
    const resp = await fetch('/api/papers/media-copy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: pmcid, force }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || '自媒体文案生成失败');
    if (state.currentDetail?.id !== pmcid) return;
    paper.mediaCopy = data;
    const vResp = await fetch(`/api/papers/video/status?id=${encodeURIComponent(pmcid)}`, { cache: 'no-store' });
    const vStatus = vResp.ok ? await vResp.json() : paper.videoStatus;
    renderPaperMediaPane(mediaBodyEl, paper, data, vStatus);
  } catch (err) {
    mediaBodyEl.innerHTML = `
      <div class="paper-loading-box">
        文案生成失败：${escapeHtml(err.message)}<br/>
        <button type="button" class="paper-media-btn" style="margin-top:10px" id="paper-retry-media-btn">重试生成文案</button>
      </div>
    `;
    mediaBodyEl.querySelector('#paper-retry-media-btn')?.addEventListener('click', () => {
      fetchPaperMediaCopy(pmcid, mediaBodyEl, paper, true);
    });
  }
}

function renderPaperDetail(detail) {
  stopPaperVideoPoll();
  const p = detail.paper;
  const host = dom.paperDetailView;
  host.innerHTML = '';

  const metaBar = document.createElement('div');
  metaBar.className = 'paper-meta-bar';
  metaBar.innerHTML = `
    <div class="paper-meta-left">
      <span>本地原文路径：</span>
      <span class="paper-meta-path">${escapeHtml(p.localXmlPath || 'papers/')}</span>
      <span>${p.downloaded ? '（已自动下载至本地，每次打开自动加载）' : '（当前为在线摘要模式）'}</span>
    </div>
    <div class="paper-meta-actions">
      <a class="paper-link-btn" href="${escapeHtml(p.europepmcUrl)}" target="_blank" rel="noopener noreferrer">Europe PMC ↗</a>
      <a class="paper-link-btn" href="${escapeHtml(p.pmcUrl)}" target="_blank" rel="noopener noreferrer">PubMed Central ↗</a>
      ${p.doiUrl ? `<a class="paper-link-btn" href="${escapeHtml(p.doiUrl)}" target="_blank" rel="noopener noreferrer">DOI ↗</a>` : ''}
      <button type="button" class="paper-link-btn" id="paper-retranslate-btn">↻ 重新翻译与解读</button>
    </div>
  `;
  host.appendChild(metaBar);

  const splitGrid = document.createElement('div');
  splitGrid.className = 'paper-split-grid';

  // Left Pane: Original Paper
  const leftPane = document.createElement('section');
  leftPane.className = 'paper-pane';
  const abstractHtml = (p.abstractParagraphs || []).length
    ? `<div class="paper-section"><h3>Abstract / 摘要</h3>${p.abstractParagraphs.map((para) => `<p>${escapeHtml(para)}</p>`).join('')}</div>`
    : '';
  const sectionsHtml = (p.sections || []).length
    ? p.sections
        .map(
          (sec) => `
        <div class="paper-section">
          <h3>${escapeHtml(sec.heading || 'Section')}</h3>
          ${(sec.paragraphs || []).map((para) => `<p>${escapeHtml(para)}</p>`).join('')}
        </div>
      `,
        )
        .join('')
    : '<p class="card-meta">未解析到更多正文章节，请点击上方 Europe PMC / PubMed Central 链接查看完整排印版。</p>';

  leftPane.innerHTML = `
    <div class="paper-pane-head">
      <h2>论文原文 <span class="paper-lang-badge">${p.isChinese ? 'ZH 中文' : escapeHtml((p.language || 'ENG').toUpperCase())}</span></h2>
      <span class="card-meta">${escapeHtml(p.pmcid)} · ${p.sections?.length || 0} 个正文章节</span>
    </div>
    <div class="paper-pane-body">
      <h3 class="paper-orig-title">${escapeHtml(p.originalTitle)}</h3>
      ${p.authors ? `<p class="paper-authors">${escapeHtml(p.authors)}</p>` : ''}
      ${abstractHtml}
      ${sectionsHtml}
    </div>
  `;
  splitGrid.appendChild(leftPane);

  // Right Column: Chinese Translation + AI Interpretation, followed by Self-Media Copywriting & Video Export
  const rightCol = document.createElement('div');
  rightCol.className = 'paper-right-col';

  const rightPane = document.createElement('section');
  rightPane.className = 'paper-pane';
  rightPane.innerHTML = `
    <div class="paper-pane-head">
      <h2>${p.isChinese ? 'AI 深度解读（原文中文无需翻译）' : '中文翻译 + AI 深度解读'} <span class="paper-lang-badge">功能医学 · ${escapeHtml(p.subGroupLabel)}</span></h2>
      <span class="card-meta">${p.translationReady ? '已缓存' : '实时生成'}</span>
    </div>
    <div class="paper-pane-body" id="paper-right-body"></div>
  `;
  rightCol.appendChild(rightPane);

  const mediaPane = document.createElement('section');
  mediaPane.className = 'paper-pane paper-media-pane';
  mediaPane.innerHTML = `
    <div class="paper-pane-head">
      <h2>自媒体文案 <span class="paper-lang-badge">资深营养师视角 · 5分钟科普视频</span></h2>
      <span class="card-meta">${p.mediaCopy ? '已缓存' : '一键生成'}</span>
    </div>
    <div class="paper-pane-body paper-media-body" id="paper-media-body"></div>
  `;
  rightCol.appendChild(mediaPane);

  splitGrid.appendChild(rightCol);
  host.appendChild(splitGrid);

  const rightBodyEl = rightPane.querySelector('#paper-right-body');
  if (p.translationReady && p.aiInterpretation) {
    renderPaperRightPane(rightBodyEl, p, p);
  } else {
    fetchPaperTranslation(p.pmcid, rightBodyEl, p, false);
  }

  const mediaBodyEl = mediaPane.querySelector('#paper-media-body');
  renderPaperMediaPane(mediaBodyEl, p, p.mediaCopy || null, p.videoStatus || null);

  metaBar.querySelector('#paper-retranslate-btn')?.addEventListener('click', () => {
    fetchPaperTranslation(p.pmcid, rightBodyEl, p, true);
  });
}

function renderMacroStrategy(detail) {
  const root = dom.macroStrategyView;
  const sel = detail.selector || {};
  state.macroStrategyYear = sel.year;
  state.macroStrategyMonth = sel.month;

  const years = sel.available_years || [];
  const validMonths = new Set((sel.months_by_year || {})[String(sel.year)] || []);
  const allMonths = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];

  const macro = detail.macro || {};
  const st = detail.strategy || {};
  const peStats = st.comm_pe?.stats || {};
  const broadRows = st.broad_snapshot || [];
  const rebound = st.rebound_study || {};
  const clock = st.clock || {};
  const styleInterp = st.style_interpretation || {};

  const yearBtnsHtml = years
    .map(
      (y) =>
        `<button type="button" class="ms-pill-btn ${y === sel.year ? 'active' : ''}" data-ms-year="${y}">${y}年</button>`,
    )
    .join('');

  const monthBtnsHtml = allMonths
    .map((m) => {
      const enabled = validMonths.has(m);
      return `<button type="button" class="ms-pill-btn ${m === sel.month ? 'active' : ''}" data-ms-month="${m}" ${
        enabled ? '' : 'disabled'
      }>${m}月</button>`;
    })
    .join('');

  const nbsLinkHtml = sel.nbs_url
    ? `<a href="${escapeHtml(sel.nbs_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(
        sel.nbs_title || '国家统计局月度公报原文',
      )} ↗</a>`
    : '';

  const macroChartsHtml = (macro.charts || [])
    .map(
      (c) => `
      <div class="ms-chart-card">
        <h3>${escapeHtml(c.title)}</h3>
        <p class="ms-chart-sub">${escapeHtml(c.subtitle || '')}</p>
        <div id="${escapeHtml(c.id)}" class="ms-chart-box"></div>
      </div>`,
    )
    .join('');

  const industriesHtml = (macro.industries || []).length
    ? `<div class="ms-industry-grid">
        ${macro.industries
          .map((ind) => {
            const cls = ind.profit_yoy >= 0 ? 'up' : 'down';
            const sign = ind.profit_yoy >= 0 ? '+' : '';
            return `<div class="ms-ind-row"><span>${escapeHtml(ind.name)}</span><span class="ms-ind-val ${cls}">${sign}${ind.profit_yoy.toFixed(1)}%</span></div>`;
          })
          .join('')}
      </div>`
    : '';

  const macroParasHtml = (macro.paragraphs || []).map((p) => `<p>${escapeHtml(p)}</p>`).join('');
  const stratParasHtml = (st.paragraphs || []).map((p) => `<p>${escapeHtml(p)}</p>`).join('');

  const broadTableRows = broadRows
    .map((r) => {
      const cls = r.month_ret > 0 ? 'cell-up' : r.month_ret < 0 ? 'cell-down' : '';
      const sign = r.month_ret > 0 ? '+' : '';
      return `<tr>
        <td><strong>${escapeHtml(r.name)}</strong></td>
        <td>${escapeHtml(r.code)}</td>
        <td>${r.close != null ? r.close.toFixed(2) : '--'}</td>
        <td class="${cls}">${sign}${r.month_ret.toFixed(2)}%</td>
        <td>${r.avg_amount_yi != null ? `${r.avg_amount_yi.toFixed(1)}亿` : '--'}</td>
        <td>${r.pe != null ? `${r.pe.toFixed(2)}x` : '--'}</td>
      </tr>`;
    })
    .join('');

  const peStatItems = [
    ['最新日期', peStats.latest_date || '--'],
    ['当前 PE', peStats.current_pe != null ? `${peStats.current_pe}x` : '--'],
    ['历史分位点', peStats.percentile != null ? `${peStats.percentile}%` : '--'],
    ['历史中位数', peStats.median != null ? `${peStats.median}x` : '--'],
    ['历史平均值', peStats.mean != null ? `${peStats.mean}x` : '--'],
    ['标准差 (+1σ)', peStats.std_plus1 != null ? `${peStats.std_plus1}x` : '--'],
    ['标准差 (-1σ)', peStats.std_minus1 != null ? `${peStats.std_minus1}x` : '--'],
    ['最大值 / 最小值', peStats.max != null ? `${peStats.max} / ${peStats.min}` : '--'],
    ['Z 分数', peStats.z_score != null ? `${peStats.z_score >= 0 ? '+' : ''}${peStats.z_score}` : '--'],
    ['指数点位', peStats.close != null ? `${peStats.close}` : '--'],
  ]
    .map(([k, v]) => `<div class="ms-pe-stat-row"><span>${k}</span><strong>${escapeHtml(v)}</strong></div>`)
    .join('');

  const reboundHead = (rebound.columns || []).map((c) => `<th>${escapeHtml(c)}</th>`).join('');
  const reboundBody = (rebound.rows || [])
    .map((row) => `<tr>${row.map((cell, i) => `<td>${i === 0 ? `<strong>${escapeHtml(cell)}</strong>` : escapeHtml(cell)}</td>`).join('')}</tr>`)
    .join('');

  const renderStyleBox = (title, item) => {
    if (!item) return '';
    const tone = item.tone || 'neutral';
    return `
      <div class="ms-style-interp-box">
        <div class="ms-style-interp-head">
          <h4>${escapeHtml(title)}</h4>
          <span class="ms-style-zone-tag ${escapeHtml(tone)}">${escapeHtml(item.zone || '--')}</span>
        </div>
        <div class="ms-style-interp-item">
          <span class="ms-style-label">指标口径</span>
          <p>${escapeHtml(item.definition || '')}</p>
        </div>
        <div class="ms-style-interp-item">
          <span class="ms-style-label">当月定位</span>
          <p>${escapeHtml(item.status || '')}</p>
        </div>
        <div class="ms-style-interp-item">
          <span class="ms-style-label">客观评估</span>
          <p>${escapeHtml(item.implication || '')}</p>
        </div>
      </div>`;
  };

  const styleInterpHtml =
    styleInterp.grow_val || styleInterp.size_div
      ? `
    <div class="ms-commentary-card ms-style-interp-card">
      <h3>图9 &amp; 图10 · 市场风格分化客观解读（${sel.year}年${sel.month}月）</h3>
      <div class="ms-style-interp-grid">
        ${renderStyleBox('图9 · 成长 vs 价值分化', styleInterp.grow_val)}
        ${renderStyleBox('图10 · 大盘 vs 小盘分化', styleInterp.size_div)}
      </div>
      ${
        styleInterp.cross
          ? `<div class="ms-style-cross"><strong>双图交叉印证：</strong>${escapeHtml(
              styleInterp.cross.replace(/^双图交叉印证[：:]\s*/, ''),
            )}</div>`
          : ''
      }
    </div>`
      : '';

  const clockCardsHtml = (clock.quadrants || [])
    .map(
      (q) => `
      <div class="ms-clock-card ${q.id === clock.active ? 'active' : ''}">
        <div class="ms-clock-head">
          <span class="ms-clock-season">${escapeHtml(q.season)}</span>
          <span class="ms-clock-badge">${escapeHtml(q.regime)}${q.id === clock.active ? ' · 当月信号' : ''}</span>
        </div>
        <div class="ms-clock-style">${escapeHtml(q.style)}</div>
        <div class="ms-clock-assets">${escapeHtml(q.assets)}</div>
      </div>`,
    )
    .join('');

  root.innerHTML = `
    <div class="ms-period-bar" role="region" aria-label="年份与月份选择">
      <div class="ms-period-row">
        <span class="ms-period-label">选择年份</span>
        <div class="ms-pill-group" id="ms-year-pills">${yearBtnsHtml}</div>
      </div>
      <div class="ms-period-row">
        <span class="ms-period-label">选择月份</span>
        <div class="ms-pill-group" id="ms-month-pills">${monthBtnsHtml}</div>
      </div>
      <div class="ms-period-meta">
        <span>当前回溯视角：<strong>${sel.year}年${sel.month}月</strong>（所有走势图与行情解读严格回溯至该月末）</span>
        <span>统计局最新口径：<strong>${escapeHtml(sel.nbs_latest_ym || '--')}</strong>（发布日 ${escapeHtml(sel.nbs_pub_date || '--')}）</span>
        ${nbsLinkHtml}
      </div>
    </div>

    <div class="ms-section-banner">
      <h2>一、宏观 · 工业企业利润与库存周期</h2>
      <span>权威来源：国家统计局官网（www.stats.gov.cn）月度工业企业效益公报 &amp; PPI</span>
    </div>

    <div class="ms-grid-2">${macroChartsHtml}</div>

    <div class="ms-commentary-card">
      <h3>当月宏观行情解读（${sel.year}年${sel.month}月 · 统计局口径 ${escapeHtml(sel.nbs_latest_ym || '--')}）</h3>
      ${macroParasHtml}
      ${industriesHtml}
    </div>

    <div class="ms-section-banner">
      <h2>二、策略 · 资金面、科技估值与风格分化</h2>
      <span>权威来源：中证指数官网（csindex.com.cn）、沪深交易所两融官方数据、国证指数</span>
    </div>

    <div class="ms-grid-2">
      <div class="ms-chart-card">
        <h3>图5 · 电子与通信板块成交占比趋势（官方行业活跃度）</h3>
        <p class="ms-chart-sub">来源：中证电子(930652) &amp; 中证通信设备(931160) 占中证全指成交额比例（周度）</p>
        <div id="ms-sector-activity" class="ms-chart-box"></div>
      </div>
      <div class="ms-chart-card">
        <h3>图6a · 电子板块成交占比周度增减（资金切换节奏）</h3>
        <p class="ms-chart-sub">红柱表示周度成交占比上升（资金回流），绿柱表示占比回落（资金分流）</p>
        <div id="ms-sector-chg" class="ms-chart-box"></div>
      </div>
    </div>

    <div class="ms-grid-2">
      <div class="ms-chart-card">
        <h3>图6b · 主要宽基指数当月行情与估值截面（${sel.year}年${sel.month}月）</h3>
        <p class="ms-chart-sub">来源：中证指数官网 &amp; 交易所官方日频行情</p>
        <div class="table-scroll">
          <table class="detail-table">
            <thead>
              <tr><th>宽基指数</th><th>代码</th><th>月末收盘</th><th>当月涨跌幅</th><th>日均成交额</th><th>市盈率PE</th></tr>
            </thead>
            <tbody>${broadTableRows}</tbody>
          </table>
        </div>
      </div>
      <div class="ms-chart-card">
        <h3>图6c · A股两融周度净流入时序（亿元）</h3>
        <p class="ms-chart-sub">来源：沪深交易所官方两融余额（RPTA_RZRQ_LSHJ）周度净变化</p>
        <div id="ms-rzrq-flow" class="ms-chart-box"></div>
      </div>
    </div>

    <div class="ms-chart-card">
      <h3>图7 · 通信设备板块市盈率 PE 历史走势与分位点（中证全指通信设备 931160）</h3>
      <p class="ms-chart-sub">来源：中证指数官网 2017年至今官方日频 PE 与点位，含历史均值与 ±1 标准差参考线</p>
      <div class="ms-pe-layout">
        <aside class="ms-pe-stats">${peStatItems}</aside>
        <div id="ms-comm-pe" class="ms-chart-box tall"></div>
      </div>
    </div>

    <div class="ms-chart-card">
      <h3>${escapeHtml(rebound.title || '表8 · 科技板块历史回撤反弹统计')}</h3>
      <p class="ms-chart-sub">${escapeHtml(rebound.subtitle || '')}</p>
      <div class="table-scroll">
        <table class="detail-table">
          <thead><tr>${reboundHead}</tr></thead>
          <tbody>${reboundBody}</tbody>
        </table>
      </div>
    </div>

    <div class="ms-grid-2">
      <div class="ms-chart-card">
        <h3>图9 · 成长价值分化指标（2020年至今分位数 MA5）</h3>
        <p class="ms-chart-sub">国证成长(399370) − 国证价值(399371) 20日相对收益差历史分位数 MA5</p>
        <div id="ms-grow-val" class="ms-chart-box"></div>
      </div>
      <div class="ms-chart-card">
        <h3>图10 · 大小盘分化指标（2020年至今分位数 MA5）</h3>
        <p class="ms-chart-sub">沪深300(000300) − 中证2000(932000) 20日相对收益差历史分位数 MA5</p>
        <div id="ms-size-div" class="ms-chart-box"></div>
      </div>
    </div>

    ${styleInterpHtml}

    <div class="ms-chart-card">
      <h3>图11 · 宏观四季资产配置时钟 · ${escapeHtml(clock.label || '')}</h3>
      <p class="ms-chart-sub">${escapeHtml(clock.reason || '')}</p>
      <div class="ms-clock-grid">${clockCardsHtml}</div>
    </div>

    <div class="ms-commentary-card">
      <h3>当月策略行情解读与配置思考（${sel.year}年${sel.month}月）</h3>
      ${stratParasHtml}
    </div>

    <div class="ms-disclaimer">${escapeHtml(detail.disclaimer || '')}</div>
  `;

  // Bind year & month selector button events
  root.querySelectorAll('[data-ms-year]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const nextYear = Number(btn.dataset.msYear);
      if (nextYear === state.macroStrategyYear) return;
      state.macroStrategyYear = nextYear;
      const monthsForYear = (sel.months_by_year || {})[String(nextYear)] || [];
      if (!monthsForYear.includes(state.macroStrategyMonth)) {
        state.macroStrategyMonth = monthsForYear[monthsForYear.length - 1] || 12;
      }
      loadDetail();
    });
  });

  root.querySelectorAll('[data-ms-month]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const nextMonth = Number(btn.dataset.msMonth);
      if (nextMonth === state.macroStrategyMonth) return;
      state.macroStrategyMonth = nextMonth;
      loadDetail();
    });
  });

  renderMacroStrategyCharts(root, detail);
}

const IV_METRIC_BTNS = [
  { key: 'pe', label: '市盈率TTM' },
  { key: 'pb', label: '市净率LF' },
  { key: 'dy', label: '股息率' },
  { key: 'erp', label: '风险溢价' },
  { key: 'ps', label: '市销率TTM' },
  { key: 'pcf', label: '市现率TTM' },
];

const IV_MARKET_FILTERS = ['全部', 'A股宽基', 'A股红利', '成长科创', '港股', '美股'];

function buildIvCaption(item, sa, els, cfg) {
  if (!els.caption) return;
  const computed = cfg.lastComputed;
  const interp = item.interpretation || {};
  if (!computed) {
    els.caption.innerHTML = '';
    return;
  }
  const { metricObj, stats } = computed;
  const rangeLabel = cfg.range === 'ALL' ? '上市以来' : cfg.range === 'CUSTOM' ? '自定义区间' : `近${cfg.range}`;
  const unit = metricObj.unit || '';
  const liveLine = `当前动态窗口（${rangeLabel} · ${metricObj.label}）：最新值 ${stats.current.toFixed(2)}${unit}，分位点 ${stats.percentile.toFixed(2)}%，中位数 ${stats.median.toFixed(2)}${unit}，机会值 ${stats.opportunity.toFixed(2)}${unit}，危险值 ${stats.danger.toFixed(2)}${unit}，z 分数 ${stats.zScore >= 0 ? '+' : ''}${stats.zScore.toFixed(2)}。`;

  els.caption.innerHTML = `
    <div class="iv-interp-box">
      <div class="iv-interp-head">
        <span class="iv-interp-title">客观估值解读与投资建议</span>
        <span class="iv-zone-pill is-${escapeHtml(interp.zoneLevel || 'fair')}">${escapeHtml(interp.zoneLabel || '合理中枢区')}</span>
        <span class="iv-action-tag">${escapeHtml(interp.actionTag || '标准仓位观察')}</span>
      </div>
      <p class="iv-interp-live">${escapeHtml(liveLine)}</p>
      <div class="iv-interp-grid">
        <div class="iv-interp-item">
          <div class="iv-interp-k">① 走势线与估值分位解读</div>
          <div class="iv-interp-v">${escapeHtml(interp.lineReading || '')}</div>
        </div>
        <div class="iv-interp-item">
          <div class="iv-interp-k">② 多指标交叉验证（PE / PB / 股息率 / ERP）</div>
          <div class="iv-interp-v">${escapeHtml(interp.multiCheck || '')}</div>
        </div>
        <div class="iv-interp-item">
          <div class="iv-interp-k">③ 跨模块宏观与市场温度印证</div>
          <div class="iv-interp-v">${escapeHtml(interp.crossModule || '')}</div>
        </div>
        <div class="iv-interp-item is-advice">
          <div class="iv-interp-k">④ 客观投资建议与仓位纪律</div>
          <div class="iv-interp-v">${escapeHtml(interp.advice || '')}</div>
        </div>
      </div>
    </div>
  `;
}

function renderIndexValuation(detail) {
  const root = dom.indexValuationView;
  root.innerHTML = '';
  const iv = detail.indexValuation;
  if (!iv || !iv.indices?.length) {
    root.innerHTML = '<section class="card-block"><p>暂无各大指数估值分位数据。</p></section>';
    return;
  }

  const indices = iv.indices;
  const ctx = iv.crossContext || {};
  let activeMarket = '全部';

  // 1. Top overview & cross-market valuation matrix card
  const overviewCard = document.createElement('section');
  overviewCard.className = 'card-block iv-overview-card';
  const filterBtnsHtml = IV_MARKET_FILTERS.map((m) => {
    const cnt = m === '全部' ? indices.length : indices.filter((x) => x.market === m).length;
    return `<button type="button" class="iv-filter-btn${m === '全部' ? ' active' : ''}" data-iv-filter="${escapeHtml(m)}">${escapeHtml(m)} (${cnt})</button>`;
  }).join('');

  const jumpPillsHtml = indices
    .map(
      (it) =>
        `<button type="button" class="iv-jump-pill is-${escapeHtml(it.interpretation?.zoneLevel || 'fair')}" data-iv-jump="${escapeHtml(it.id)}" data-iv-market="${escapeHtml(it.market)}">${it.order}. ${escapeHtml(it.name)}</button>`,
    )
    .join('');

  const crossBadges = [
    `中债10Y：${iv.cn10y ?? '--'}%`,
    `美债10Y(FRED)：${iv.us10y ?? '--'}%`,
    ctx.sixDimScore != null ? `六维评分：${ctx.sixDimScore}分（${ctx.sixDimStatus || '--'}）` : null,
    ctx.csiAllPe != null ? `中证全指PE：${Number(ctx.csiAllPe).toFixed(2)}倍` : null,
    ctx.macroMonth ? `宏观策略锚点：${ctx.macroMonth}` : null,
  ]
    .filter(Boolean)
    .map((t) => `<span class="iv-ctx-pill">${escapeHtml(t)}</span>`)
    .join('');

  const matrixRowsHtml = indices
    .map((it) => {
      const sa = it.statsAnalysis;
      const s10 = it.summary10y;
      const interp = it.interpretation || {};
      const chg = Number(sa.latestChangePct || 0);
      const pmLabel = it.defaultMetric === 'dy' ? '股息率' : 'PE-TTM';
      return `
        <tr class="iv-matrix-row" data-iv-jump="${escapeHtml(it.id)}" data-iv-market="${escapeHtml(it.market)}">
          <td>${it.order}</td>
          <td><strong>${escapeHtml(it.name)}</strong> <span class="iv-code-muted">${escapeHtml(it.code)}</span></td>
          <td><span class="iv-mkt-tag">${escapeHtml(it.market)}</span></td>
          <td class="num">${Number(sa.latestClose).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} <span class="${chg >= 0 ? 'up' : 'down'}">${chg >= 0 ? '+' : ''}${chg.toFixed(2)}%</span></td>
          <td>${pmLabel}</td>
          <td class="num">${s10.pe.current.toFixed(2)} <span class="iv-pct-muted">(${s10.pe.percentile.toFixed(1)}%)</span></td>
          <td class="num">${s10.pb.current.toFixed(2)} <span class="iv-pct-muted">(${s10.pb.percentile.toFixed(1)}%)</span></td>
          <td class="num">${s10.dy.current.toFixed(2)}% <span class="iv-pct-muted">(${s10.dy.percentile.toFixed(1)}%)</span></td>
          <td class="num">${s10.erp.current >= 0 ? '+' : ''}${s10.erp.current.toFixed(2)}%</td>
          <td><span class="iv-zone-pill is-${escapeHtml(interp.zoneLevel || 'fair')}">${escapeHtml(interp.zoneLabel || '--')}</span></td>
        </tr>
      `;
    })
    .join('');

  overviewCard.innerHTML = `
    <div class="iv-overview-head">
      <div>
        <h2>全市场 15 大核心指数估值分位总览</h2>
        <p class="iv-overview-summary">${escapeHtml(iv.overallSummary || '')}</p>
      </div>
      <div class="iv-ctx-bar">${crossBadges}</div>
    </div>
    <div class="iv-filter-bar">${filterBtnsHtml}</div>
    <div class="iv-jump-bar">${jumpPillsHtml}</div>
    <div class="table-wrap iv-matrix-wrap">
      <table class="iv-matrix-table">
        <thead>
          <tr>
            <th>#</th>
            <th>指数名称</th>
            <th>板块</th>
            <th class="num">最新点位</th>
            <th>主观测</th>
            <th class="num">PE-TTM (10Y分位)</th>
            <th class="num">PB-LF (10Y分位)</th>
            <th class="num">股息率 (10Y分位)</th>
            <th class="num">风险溢价ERP</th>
            <th>10Y估值定位</th>
          </tr>
        </thead>
        <tbody>${matrixRowsHtml}</tbody>
      </table>
    </div>
  `;
  root.appendChild(overviewCard);

  // 2. Container for 15 Wind-style interactive valuation cards
  const cardsWrap = document.createElement('div');
  cardsWrap.className = 'iv-cards-wrap';
  root.appendChild(cardsWrap);

  const cardControllers = [];

  indices.forEach((item) => {
    const sa = item.statsAnalysis;
    const featured = new Set(item.featuredMetrics || []);
    const card = document.createElement('section');
    card.className = 'card-block stats-analysis-card iv-index-card';
    card.id = `iv-card-${item.id}`;
    card.dataset.ivMarket = item.market;

    const metricButtonsHtml = IV_METRIC_BTNS.map((m) => {
      const isFeat = featured.has(m.key);
      return `<button type="button" class="stats-btn${m.key === item.defaultMetric ? ' active' : ''}${isFeat ? ' is-featured' : ''}" data-stats-metric="${m.key}">${m.label}${isFeat ? '<span class="iv-feat-dot" title="文档重点复刻指标">●</span>' : ''}</button>`;
    }).join('');

    card.innerHTML = `
      <div class="section-header">
        <div class="iv-card-title-row">
          <span class="iv-order-badge">${String(item.order).padStart(2, '0')}</span>
          <h2>${escapeHtml(item.name)}（${escapeHtml(item.code)}）历史估值分位</h2>
          <span class="iv-mkt-tag">${escapeHtml(item.market)}</span>
          <span class="iv-zone-pill is-${escapeHtml(item.interpretation?.zoneLevel || 'fair')}">${escapeHtml(item.interpretation?.zoneLabel || '')}</span>
        </div>
        <span class="section-meta iv-meta"></span>
      </div>

      <div class="stats-toolbar">
        <div class="stats-tool-group">
          <span class="stats-tool-label">时间范围</span>
          <div class="stats-btn-group iv-range-group">
            <button type="button" class="stats-btn" data-stats-range="3Y">3Y</button>
            <button type="button" class="stats-btn" data-stats-range="5Y">5Y</button>
            <button type="button" class="stats-btn active" data-stats-range="10Y">10Y</button>
            <button type="button" class="stats-btn" data-stats-range="ALL">上市以来</button>
            <button type="button" class="stats-btn" data-stats-range="CUSTOM">自定义</button>
          </div>
          <div class="stats-custom-dates iv-custom-dates" hidden>
            <input type="date" class="iv-start-date" aria-label="开始日期" />
            <span>至</span>
            <input type="date" class="iv-end-date" aria-label="结束日期" />
          </div>
        </div>

        <div class="stats-tool-group">
          <div class="stats-btn-group iv-metric-group">${metricButtonsHtml}</div>
        </div>

        <div class="stats-tool-group">
          <span class="stats-tool-label">周期</span>
          <select class="stats-select iv-freq-select" aria-label="统计周期">
            <option value="week" selected>周</option>
            <option value="day">日</option>
            <option value="month">月</option>
          </select>
          <div class="stats-btn-group iv-view-group">
            <button type="button" class="stats-btn active" data-stats-view="chart">统计分析</button>
            <button type="button" class="stats-btn" data-stats-view="table">明细数据</button>
          </div>
          <span class="stats-tool-label">移动平均值</span>
          <select class="stats-select iv-ma-select" aria-label="移动平均值">
            <option value="0" selected>无</option>
            <option value="5">MA5</option>
            <option value="10">MA10</option>
            <option value="20">MA20</option>
            <option value="60">MA60</option>
          </select>
          <button type="button" class="stats-export-btn iv-export-btn" title="导出当前区间明细 CSV">导出CSV</button>
        </div>
      </div>

      <div class="stats-subbar">
        <div class="stats-subbar-left">
          <span class="stats-subbar-name">${escapeHtml(item.name)}</span>
          <span class="stats-subbar-code">${escapeHtml(item.code)}</span>
          <span class="stats-subbar-quote iv-subbar-quote">--</span>
          <span class="stats-subbar-tag">历史PE/PB · ${escapeHtml(item.role || '')}</span>
        </div>
      </div>

      <div class="stats-chart-bar">
        <span class="stats-active-metric iv-active-metric-title">市盈率TTM</span>
        <div class="stats-mode-tabs iv-mode-group">
          <button type="button" class="stats-mode-btn active iv-mode-value-btn" data-stats-mode="value">市盈率TTM</button>
          <button type="button" class="stats-mode-btn" data-stats-mode="percentile">分位点</button>
          <button type="button" class="stats-mode-btn" data-stats-mode="std">标准差</button>
        </div>
      </div>

      <div class="stats-body-grid iv-chart-panel">
        <aside class="stats-metrics-col iv-metrics-col" aria-label="统计指标摘要"></aside>
        <div id="iv-chart-${escapeHtml(item.id)}" class="stats-analysis-chart iv-chart" role="img" aria-label="${escapeHtml(item.name)}历史估值分位图"></div>
      </div>

      <div class="table-scroll stats-table-panel iv-table-panel" hidden>
        <table class="detail-table">
          <thead class="iv-detail-thead"></thead>
          <tbody class="iv-detail-tbody"></tbody>
        </table>
      </div>

      <div class="iv-caption-wrap"></div>
    `;

    cardsWrap.appendChild(card);

    const els = {
      card,
      meta: card.querySelector('.iv-meta'),
      rangeGroup: card.querySelector('.iv-range-group'),
      customDates: card.querySelector('.iv-custom-dates'),
      startDate: card.querySelector('.iv-start-date'),
      endDate: card.querySelector('.iv-end-date'),
      metricGroup: card.querySelector('.iv-metric-group'),
      freqSelect: card.querySelector('.iv-freq-select'),
      viewGroup: card.querySelector('.iv-view-group'),
      maSelect: card.querySelector('.iv-ma-select'),
      exportBtn: card.querySelector('.iv-export-btn'),
      subbarQuote: card.querySelector('.iv-subbar-quote'),
      modeGroup: card.querySelector('.iv-mode-group'),
      modeValueBtn: card.querySelector('.iv-mode-value-btn'),
      activeMetricTitle: card.querySelector('.iv-active-metric-title'),
      metricsCol: card.querySelector('.iv-metrics-col'),
      chartPanel: card.querySelector('.iv-chart-panel'),
      chart: card.querySelector('.iv-chart'),
      tablePanel: card.querySelector('.iv-table-panel'),
      detailThead: card.querySelector('.iv-detail-thead'),
      detailTbody: card.querySelector('.iv-detail-tbody'),
      caption: card.querySelector('.iv-caption-wrap'),
    };

    const cfg = {
      range: item.defaultRange || '10Y',
      metric: item.defaultMetric || 'pe',
      freq: 'week',
      view: 'chart',
      ma: 0,
      mode: 'value',
      customStart: null,
      customEnd: null,
      lastComputed: null,
      csvPrefix: item.id,
    };

    const captionFn = (saObj, elsObj, cfgObj) => buildIvCaption(item, saObj, elsObj, cfgObj);
    bindStatsControls(els, cfg, () => sa, captionFn);
    renderStatsCard(sa, els, cfg, captionFn);
    cardControllers.push({ item, card, els, cfg, sa, captionFn });
  });

  // Category filter behavior
  const applyMarketFilter = (market) => {
    activeMarket = market;
    overviewCard.querySelectorAll('[data-iv-filter]').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.ivFilter === market);
    });
    overviewCard.querySelectorAll('.iv-matrix-row, .iv-jump-pill').forEach((el) => {
      const show = market === '全部' || el.dataset.ivMarket === market;
      el.hidden = !show;
    });
    cardControllers.forEach(({ item, card }) => {
      card.hidden = !(market === '全部' || item.market === market);
    });
    setTimeout(() => resizeChart(), 30);
  };

  overviewCard.querySelectorAll('[data-iv-filter]').forEach((btn) => {
    btn.addEventListener('click', () => applyMarketFilter(btn.dataset.ivFilter));
  });

  overviewCard.querySelectorAll('[data-iv-jump]').forEach((el) => {
    el.addEventListener('click', () => {
      const id = el.dataset.ivJump;
      const target = document.getElementById(`iv-card-${id}`);
      if (!target) return;
      if (target.hidden && activeMarket !== '全部') {
        applyMarketFilter('全部');
      }
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });
}

let _ebookKeyHandler = null;
let _ebookResizeHandler = null;
let _ebookDocClickHandler = null;

function paginateEbookChapters(chapters, metrics) {
  const fontPx = metrics?.fontPx || 17;
  const lineH = fontPx * 1.92;
  const contentW = Math.min(820, Math.max(380, (metrics?.width || 760) - 88));
  const charsPerLine = Math.max(18, Math.floor(contentW / (fontPx * 1.03)));
  // Reserve space for top/bottom padding, running header, and page folio so 1 page ALWAYS fits in 1 screen with 0 scroll
  const bodyH = Math.max(360, (metrics?.height || 620) - 128);

  const pages = [];
  const chapterFirstPage = new Map();

  for (const ch of chapters) {
    chapterFirstPage.set(ch.index, pages.length);
    let buf = [];
    let usedH = 0;
    let partIdx = 0;

    const getMaxH = () => (partIdx === 0 ? bodyH - 72 : bodyH);

    const flush = () => {
      if (!buf.length) return;
      pages.push({
        chapterIndex: ch.index,
        chapterTitle: ch.title,
        isChapterStart: partIdx === 0,
        blocks: buf,
      });
      buf = [];
      usedH = 0;
      partIdx += 1;
    };

    const estimateBlockH = (b) => {
      const txt = b.text || '';
      if (b.type === 'h2') {
        const lines = Math.max(1, Math.ceil(txt.length / Math.max(12, Math.floor(charsPerLine * 0.82))));
        return lines * (fontPx * 1.18 * 1.55) + fontPx * 1.7;
      }
      if (b.type === 'h3') {
        const lines = Math.max(1, Math.ceil(txt.length / Math.max(14, Math.floor(charsPerLine * 0.92))));
        return lines * (fontPx * 1.05 * 1.55) + fontPx * 1.3;
      }
      if (b.type === 'quote') {
        const lines = Math.max(1, Math.ceil(txt.length / Math.max(14, charsPerLine - 3)));
        return lines * lineH + fontPx * 2.1;
      }
      const lines = Math.max(1, Math.ceil((txt.length + 2) / charsPerLine));
      return lines * lineH + fontPx * 0.95;
    };

    for (const origBlock of ch.blocks || []) {
      const maxH = getMaxH();
      const bh = estimateBlockH(origBlock);
      if (bh <= maxH) {
        if (buf.length > 0 && usedH + bh > maxH) {
          flush();
        }
        buf.push(origBlock);
        usedH += bh;
      } else {
        // Split very long paragraph cleanly along sentence boundaries so it never overflows a single page
        const text = origBlock.text || '';
        const maxCharsChunk = Math.max(120, Math.floor((maxH / lineH - 1.5) * charsPerLine));
        let cursor = 0;
        while (cursor < text.length) {
          let end = Math.min(text.length, cursor + maxCharsChunk);
          if (end < text.length) {
            const slice = text.slice(cursor, end);
            const lastStop = Math.max(slice.lastIndexOf('。'), slice.lastIndexOf('！'), slice.lastIndexOf('？'), slice.lastIndexOf('；'));
            if (lastStop > maxCharsChunk * 0.45) {
              end = cursor + lastStop + 1;
            }
          }
          const subBlock = { type: origBlock.type, text: text.slice(cursor, end) };
          const sh = estimateBlockH(subBlock);
          if (buf.length > 0 && usedH + sh > getMaxH()) {
            flush();
          }
          buf.push(subBlock);
          usedH += sh;
          cursor = end;
        }
      }
    }
    flush();
  }
  return { pages, chapterFirstPage };
}

function renderMyEbookView(detail) {
  disposeBookMindmap();
  if (_ebookKeyHandler) {
    window.removeEventListener('keydown', _ebookKeyHandler);
    _ebookKeyHandler = null;
  }
  if (_ebookResizeHandler) {
    window.removeEventListener('resize', _ebookResizeHandler);
    _ebookResizeHandler = null;
  }
  if (_ebookDocClickHandler) {
    document.removeEventListener('mousedown', _ebookDocClickHandler);
    _ebookDocClickHandler = null;
  }
  document.getElementById('eb-selection-popover')?.remove();

  const root = dom.myEbookView;
  root.innerHTML = '';
  const eb = detail.ebook;
  if (!eb) return;

  const chapters = eb.chapters || [];
  const FONT_PX_MAP = { sm: 15, md: 17, lg: 19.5 };

  // Restore saved reading state, bookmark & reading notes per book
  const storeKey = `ff_ebook_state_${eb.id}`;
  const bmKey = `ff_ebook_bm_${eb.id}`;
  const notesKey = `ff_ebook_notes_${eb.id}`;
  let saved = {};
  let localBm = null;
  let localNotes = [];
  try {
    saved = JSON.parse(localStorage.getItem(storeKey) || '{}');
    localBm = JSON.parse(localStorage.getItem(bmKey) || 'null');
    localNotes = JSON.parse(localStorage.getItem(notesKey) || '[]');
  } catch {
    saved = {};
    localBm = null;
    localNotes = [];
  }

  const serverNotes = Array.isArray(detail.notes) ? detail.notes : [];
  const initialNotes = serverNotes.length ? serverNotes : (Array.isArray(localNotes) ? localNotes : []);
  // Server bookmark is authoritative: default is null (no bookmark) unless user explicitly clicked to save one.
  const hasServerBmField = Object.prototype.hasOwnProperty.call(detail, 'bookmark');
  const initialBookmark = hasServerBmField ? (detail.bookmark || null) : (localBm || null);
  if (hasServerBmField) {
    try {
      if (initialBookmark) localStorage.setItem(bmKey, JSON.stringify(initialBookmark));
      else localStorage.removeItem(bmKey);
    } catch {
      // ignore storage errors
    }
  }

  const rState = {
    mode: saved.mode === 'scroll' ? 'scroll' : 'page', // 'page' | 'scroll'
    theme: ['paper', 'sepia', 'dark'].includes(saved.theme) ? saved.theme : 'sepia',
    fontSize: ['sm', 'md', 'lg'].includes(saved.fontSize) ? saved.fontSize : 'md',
    pageIdx: 0,
    chapterIdx: 1,
    bookmark: initialBookmark,
    notes: initialNotes,
    expandedNoteChapters: new Set(initialNotes.map((n) => Number(n.chapterIdx))),
    showAllNoteChapters: false,
    asideTab: 'toc', // 'toc' | 'intro' | 'mindmap'
    mmDepth: 2,
    mmExpanded: false,
  };

  let pages = [];
  let chapterFirstPage = new Map();
  let totalPages = 1;
  // Offsets count UTF-16 units in reading order, independent of how paragraphs wrap or split.
  const chapterSources = new Map();
  let bookLength = 0;
  for (const ch of chapters) {
    const text = ch.title + (ch.blocks || []).map((b) => b.text || '').join('');
    chapterSources.set(ch.index, { start: bookLength, text });
    bookLength += text.length;
  }
  let activeAnchor = null;

  function renderPassage(tag, cls, text, start) {
    let html = escapeHtml(text);
    if (activeAnchor && activeAnchor.start < start + text.length && activeAnchor.end > start) {
      const a = Math.max(0, activeAnchor.start - start);
      const b = Math.min(text.length, activeAnchor.end - start);
      html = escapeHtml(text.slice(0, a)) + `<mark class="ebook-note-highlight">${escapeHtml(text.slice(a, b))}</mark>` + escapeHtml(text.slice(b));
    }
    return `<${tag} class="${cls}" data-eb-start="${start}">${html}</${tag}>`;
  }

  function renderBlocksHtml(blocks, offset) {
    return (blocks || []).map((block) => {
      const text = block.text || '';
      const start = offset;
      offset += text.length;
      if (block.type === 'h2') return renderPassage('h3', 'ebook-sub-h2', text, start);
      if (block.type === 'h3') return renderPassage('h4', 'ebook-sub-h3', text, start);
      if (block.type === 'quote') return renderPassage('blockquote', 'ebook-quote', text, start);
      return renderPassage('p', 'ebook-para', text, start);
    }).join('');
  }

  function pageAt(offset) {
    return pages.findIndex((p) => p.start <= offset && offset < p.end);
  }

  function noteAnchor(note) {
    const source = chapterSources.get(Number(note.chapterIdx));
    if (!source) return null;
    if (Number.isInteger(note.start) && Number.isInteger(note.end) &&
        note.start >= source.start && note.start < source.start + source.text.length &&
        note.start < note.end && note.end <= bookLength) return note;

    // Older notes only stored a whitespace-normalized quote and the page at creation.
    const quote = (note.text || '').trim();
    if (!quote) return null;
    const pattern = quote.split(/\s+/).map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('\\s*');
    const matches = [];
    for (const match of source.text.matchAll(new RegExp(pattern, 'g'))) {
      const start = source.start + match.index;
      matches.push({ start, end: start + match[0].length });
    }
    if (matches.length === 1) return matches[0];
    const onPage = matches.filter((m) => pageAt(m.start) + 1 === Number(note.pageNo));
    return onPage.length === 1 ? onPage[0] : null;
  }

  // Persist only display preferences; browsing/skipping pages never alters the user's explicit bookmark.
  const persist = () => {
    try {
      localStorage.setItem(
        storeKey,
        JSON.stringify({
          mode: rState.mode,
          theme: rState.theme,
          fontSize: rState.fontSize,
        }),
      );
    } catch {
      // ignore storage errors
    }
  };

  const layout = document.createElement('div');
  layout.className = 'ebook-layout';
  layout.innerHTML = `
    <section class="ebook-reader-pane theme-${rState.theme} font-${rState.fontSize}" aria-label="电子书正文阅读区">
      <div class="ebook-toolbar">
        <div class="ebook-tool-group">
          <div class="ebook-seg" data-eb-mode-group>
            <button type="button" class="ebook-seg-btn${rState.mode === 'page' ? ' active' : ''}" data-eb-mode="page">翻页阅读</button>
            <button type="button" class="ebook-seg-btn${rState.mode === 'scroll' ? ' active' : ''}" data-eb-mode="scroll">滚动阅读</button>
          </div>
          <div class="ebook-seg" data-eb-font-group title="字号大小">
            <button type="button" class="ebook-seg-btn${rState.fontSize === 'sm' ? ' active' : ''}" data-eb-font="sm">A-</button>
            <button type="button" class="ebook-seg-btn${rState.fontSize === 'md' ? ' active' : ''}" data-eb-font="md">A</button>
            <button type="button" class="ebook-seg-btn${rState.fontSize === 'lg' ? ' active' : ''}" data-eb-font="lg">A+</button>
          </div>
          <div class="ebook-seg" data-eb-theme-group title="阅读背景">
            <button type="button" class="ebook-seg-btn${rState.theme === 'paper' ? ' active' : ''}" data-eb-theme="paper">纸白</button>
            <button type="button" class="ebook-seg-btn${rState.theme === 'sepia' ? ' active' : ''}" data-eb-theme="sepia">护眼</button>
            <button type="button" class="ebook-seg-btn${rState.theme === 'dark' ? ' active' : ''}" data-eb-theme="dark">夜间</button>
          </div>
        </div>
        <div class="ebook-tool-right">
          <div class="ebook-progress-label" id="eb-progress-label">--</div>
          <button type="button" class="ebook-bookmark-btn" id="eb-bookmark-btn" aria-pressed="false" title="将当前页设为阅读书签">
            <svg class="ebook-bm-icon" viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
              <path d="M3.5 2A1.5 1.5 0 0 1 5 0.5h6A1.5 1.5 0 0 1 12.5 2v13.1a.4.4 0 0 1-.64.32L8 12.6l-3.86 2.82a.4.4 0 0 1-.64-.32V2z" stroke="currentColor" stroke-width="1.35" fill="none"/>
            </svg>
            <span class="ebook-bm-text">书签</span>
          </button>
        </div>
      </div>

      <div class="ebook-progress-track"><div class="ebook-progress-fill" id="eb-progress-fill"></div></div>

      <div class="ebook-paper-body" id="eb-paper-body" tabindex="0"></div>

      <div class="ebook-footer-nav" id="eb-footer-nav">
        <button type="button" class="ebook-nav-btn" id="eb-prev-btn">← 上一页</button>
        <div class="ebook-page-jump" id="eb-page-jump-wrap">
          <span>第</span>
          <input type="number" id="eb-page-input" min="1" max="1" value="1" />
          <span id="eb-page-total">/ 1 页</span>
          <span class="ebook-key-hint">（支持键盘 ← / → 翻页）</span>
        </div>
        <button type="button" class="ebook-nav-btn" id="eb-next-btn">下一页 →</button>
      </div>
    </section>

    <aside class="ebook-aside-pane" aria-label="目录、简介与核心要点脑图">
      <div class="ebook-aside-tabs">
        <button type="button" class="ebook-aside-tab active" data-eb-aside="toc">目录 (${chapters.length})</button>
        <button type="button" class="ebook-aside-tab" data-eb-aside="intro" id="eb-aside-intro-tab">内容简介</button>
        <button type="button" class="ebook-aside-tab" data-eb-aside="mindmap">核心脑图</button>
      </div>

      <div class="ebook-aside-panel" data-eb-panel="toc">
        <div class="ebook-toc-search-wrap">
          <input type="search" id="eb-toc-search" class="ebook-toc-search" placeholder="筛选章节目录…" />
        </div>
        <div class="ebook-toc-list" id="eb-toc-list"></div>
      </div>

      <div class="ebook-aside-panel" data-eb-panel="intro" hidden>
        <div class="ebook-intro-card">
          <h3 class="ebook-intro-title">${escapeHtml(eb.title)}</h3>
          <div class="ebook-intro-meta">
            <span><strong>作者：</strong>${escapeHtml(eb.author || '--')}</span>
            <span><strong>格式：</strong>${escapeHtml(eb.format || 'EPUB')} (${Number(eb.fileSizeMb || 0).toFixed(2)} MB)</span>
            <span><strong>篇幅：</strong>${eb.chapterCount || 0} 章 · 约 ${((eb.wordCount || 0) / 10000).toFixed(1)} 万字</span>
            <span><strong>缓存：</strong>data/cache/my_ebooks/${escapeHtml(eb.id)}.json</span>
          </div>
          <div class="ebook-intro-section-title">内容简介</div>
          <p class="ebook-intro-text">${escapeHtml(eb.intro || '暂无内容简介。')}</p>

          <div class="ebook-notes-block" id="eb-notes-block">
            <div class="ebook-notes-head">
              <div class="ebook-notes-title-wrap">
                <span class="ebook-intro-section-title" style="margin:0">读书笔记</span>
                <span class="ebook-notes-count" id="eb-notes-count">0</span>
              </div>
              <div class="ebook-notes-actions">
                <button type="button" class="ebook-notes-mini-btn" id="eb-notes-toggle-scope" title="切换仅显示有笔记章节或全部目录">全部章节</button>
                <button type="button" class="ebook-notes-mini-btn" id="eb-notes-expand-all">展开</button>
                <button type="button" class="ebook-notes-mini-btn" id="eb-notes-collapse-all">收起</button>
              </div>
            </div>
            <div class="ebook-notes-tree" id="eb-notes-tree"></div>
          </div>
        </div>
      </div>

      <div class="ebook-aside-panel" data-eb-panel="mindmap" hidden>
        <div class="ebook-mm-toolbar">
          <button type="button" class="ebook-mm-btn active" data-eb-mm-depth="3">全展开</button>
          <button type="button" class="ebook-mm-btn" data-eb-mm-depth="1">一级</button>
          <button type="button" class="ebook-mm-btn" data-eb-mm-reset="1">重置</button>
          <button type="button" class="ebook-mm-btn is-accent" id="eb-mm-fullscreen">放大查看 ⤢</button>
        </div>
        <div id="eb-mindmap-chart" class="ebook-mindmap-chart" role="img" aria-label="${escapeHtml(eb.title)} 核心要点脑图"></div>
        <p class="ebook-mm-hint">提示：支持滚轮缩放、拖拽平移、点击节点折叠/展开，或点击「放大查看」全屏浏览。</p>
      </div>
    </aside>
  `;
  root.appendChild(layout);

  const readerPane = layout.querySelector('.ebook-reader-pane');
  const paperBody = layout.querySelector('#eb-paper-body');
  const progressLabel = layout.querySelector('#eb-progress-label');
  const bookmarkBtn = layout.querySelector('#eb-bookmark-btn');
  const bookmarkTextEl = bookmarkBtn.querySelector('.ebook-bm-text');
  const progressFill = layout.querySelector('#eb-progress-fill');
  const prevBtn = layout.querySelector('#eb-prev-btn');
  const nextBtn = layout.querySelector('#eb-next-btn');
  const pageJumpWrap = layout.querySelector('#eb-page-jump-wrap');
  const pageInput = layout.querySelector('#eb-page-input');
  const pageTotalEl = layout.querySelector('#eb-page-total');
  const tocListEl = layout.querySelector('#eb-toc-list');
  const tocSearchEl = layout.querySelector('#eb-toc-search');
  const mmChartEl = layout.querySelector('#eb-mindmap-chart');
  const introTabBtn = layout.querySelector('#eb-aside-intro-tab');
  const notesCountEl = layout.querySelector('#eb-notes-count');
  const notesTreeEl = layout.querySelector('#eb-notes-tree');
  const notesScopeBtn = layout.querySelector('#eb-notes-toggle-scope');
  const notesExpandAllBtn = layout.querySelector('#eb-notes-expand-all');
  const notesCollapseAllBtn = layout.querySelector('#eb-notes-collapse-all');

  function persistLocalNotes() {
    try {
      localStorage.setItem(notesKey, JSON.stringify(rState.notes));
    } catch {
      // ignore storage errors
    }
  }

  function showEbookToast(msg) {
    let toast = document.getElementById('eb-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'eb-toast';
      toast.className = 'ebook-toast';
      document.body.appendChild(toast);
    }
    toast.textContent = msg;
    toast.classList.add('is-show');
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => toast.classList.remove('is-show'), 2200);
  }

  function renderNotesTree() {
    const notes = rState.notes || [];
    notesCountEl.textContent = String(notes.length);
    introTabBtn.textContent = notes.length ? `简介·笔记(${notes.length})` : '内容简介';
    notesScopeBtn.textContent = rState.showAllNoteChapters ? '仅看有笔记' : '全部章节';

    const grouped = new Map();
    for (const n of notes) {
      const cIdx = Number(n.chapterIdx) || 1;
      if (!grouped.has(cIdx)) grouped.set(cIdx, []);
      const anchor = noteAnchor(n);
      const pageNo = anchor ? pageAt(anchor.start) + 1 : Number(n.pageNo) || 1;
      grouped.get(cIdx).push({ note: n, anchor, pageNo });
    }
    for (const arr of grouped.values()) {
      arr.sort((a, b) => a.pageNo - b.pageNo || (a.anchor?.start ?? Infinity) - (b.anchor?.start ?? Infinity));
    }

    const visibleChapters = rState.showAllNoteChapters
      ? chapters
      : chapters.filter((ch) => grouped.has(ch.index));

    notesTreeEl.innerHTML = '';
    if (!visibleChapters.length) {
      notesTreeEl.innerHTML =
        '<p class="ebook-notes-empty">暂无读书笔记。在左侧正文中划选任意文字，点击弹出框第一项「加入笔记」，即可按章节与页码自动归档到这里。</p>';
      return;
    }

    for (const ch of visibleChapters) {
      const chNotes = grouped.get(ch.index) || [];
      const isOpen = rState.expandedNoteChapters.has(ch.index);
      const node = document.createElement('div');
      node.className = `ebook-note-branch${isOpen ? ' is-open' : ''}${chNotes.length ? ' has-notes' : ''}`;

      const headerBtn = document.createElement('button');
      headerBtn.type = 'button';
      headerBtn.className = 'ebook-note-branch-head';
      headerBtn.setAttribute('aria-expanded', String(isOpen));
      headerBtn.innerHTML = `
        <span class="ebook-note-chevron">${isOpen ? '▾' : '▸'}</span>
        <span class="ebook-note-ch-num">${String(ch.index).padStart(2, '0')}</span>
        <span class="ebook-note-ch-title">${escapeHtml(ch.title)}</span>
        <span class="ebook-note-ch-cnt">${chNotes.length}</span>
      `;
      headerBtn.addEventListener('click', () => {
        if (rState.expandedNoteChapters.has(ch.index)) {
          rState.expandedNoteChapters.delete(ch.index);
        } else {
          rState.expandedNoteChapters.add(ch.index);
        }
        renderNotesTree();
      });
      node.appendChild(headerBtn);

      if (isOpen) {
        const list = document.createElement('ul');
        list.className = 'ebook-notes-list';
        if (!chNotes.length) {
          list.innerHTML = '<li class="ebook-note-empty-ch">该章节暂无笔记</li>';
        } else {
          for (const { note, anchor, pageNo: pNo } of chNotes) {
            const li = document.createElement('li');
            li.className = 'ebook-note-item';
            li.innerHTML = `
              <div class="ebook-note-item-top">
                <button type="button" class="ebook-note-page-btn" title="跳回第 ${pNo} 页原文">P.${pNo}</button>
                <span class="ebook-note-time">${escapeHtml(note.createdAt || '')}</span>
                <button type="button" class="ebook-note-del-btn" title="删除此条笔记" aria-label="删除笔记">✕</button>
              </div>
              <div class="ebook-note-quote">${escapeHtml(note.text || '')}</div>
            `;
            li.addEventListener('click', (event) => {
              if (event.target.closest('.ebook-note-del-btn')) return;
              activeAnchor = anchor && { ...anchor, noteId: note.id };
              rState.chapterIdx = ch.index;
              const targetPage = Math.min(totalPages - 1, Math.max(0, pNo - 1));
              rState.pageIdx = targetPage;
              persist();
              renderReaderBody();
              const mark = paperBody.querySelector('.ebook-note-highlight');
              if (mark) mark.scrollIntoView({ block: 'center' });
              else showEbookToast('未找到这条笔记对应的原文');
            });
            li.querySelector('.ebook-note-del-btn').addEventListener('click', async () => {
              if (activeAnchor?.noteId === note.id) {
                activeAnchor = null;
                renderReaderBody();
              }
              rState.notes = rState.notes.filter((x) => x.id !== note.id);
              persistLocalNotes();
              renderNotesTree();
              try {
                await fetch(
                  `/api/ebooks/notes?bookId=${encodeURIComponent(eb.id)}&noteId=${encodeURIComponent(note.id)}`,
                  { method: 'DELETE' },
                );
              } catch {
                // ignore offline delete error
              }
            });
            list.appendChild(li);
          }
        }
        node.appendChild(list);
      }
      notesTreeEl.appendChild(node);
    }
  }

  notesScopeBtn.addEventListener('click', () => {
    rState.showAllNoteChapters = !rState.showAllNoteChapters;
    renderNotesTree();
  });
  notesExpandAllBtn.addEventListener('click', () => {
    const targetChs = rState.showAllNoteChapters
      ? chapters.map((c) => c.index)
      : [...new Set((rState.notes || []).map((n) => Number(n.chapterIdx)))];
    rState.expandedNoteChapters = new Set(targetChs);
    renderNotesTree();
  });
  notesCollapseAllBtn.addEventListener('click', () => {
    rState.expandedNoteChapters.clear();
    renderNotesTree();
  });

  // Floating text-selection popover inside the reading area ("加入笔记" as the 1st option)
  const popover = document.createElement('div');
  popover.id = 'eb-selection-popover';
  popover.className = 'ebook-sel-popover';
  popover.hidden = true;
  popover.innerHTML = `
    <button type="button" class="ebook-sel-btn is-primary" data-sel-act="add-note">📝 加入笔记</button>
    <span class="ebook-sel-sep"></span>
    <button type="button" class="ebook-sel-btn" data-sel-act="copy">复制</button>
    <button type="button" class="ebook-sel-btn" data-sel-act="ask-ai">问 AI</button>
  `;
  document.body.appendChild(popover);

  let pendingSelection = null;

  function hideSelectionPopover() {
    popover.hidden = true;
    pendingSelection = null;
  }

  function switchAsideTab(tab) {
    rState.asideTab = tab;
    layout.querySelectorAll('[data-eb-aside]').forEach((b) => b.classList.toggle('active', b.dataset.ebAside === tab));
    layout.querySelectorAll('[data-eb-panel]').forEach((p) => {
      p.hidden = p.dataset.ebPanel !== tab;
    });
    if (tab === 'mindmap') {
      setTimeout(() => renderMindmap(mmChartEl), 40);
    }
  }

  paperBody.addEventListener('mouseup', () => {
    setTimeout(() => {
      const sel = window.getSelection();
      if (!sel || sel.isCollapsed) {
        hideSelectionPopover();
        return;
      }
      const selectedText = sel.toString().replace(/\s+/g, ' ').trim();
      if (!selectedText || selectedText.length < 2) {
        hideSelectionPopover();
        return;
      }
      const anchorNode = sel.anchorNode;
      if (!anchorNode || !paperBody.contains(anchorNode)) {
        hideSelectionPopover();
        return;
      }
      const range = sel.getRangeAt(0);
      const rect = range.getBoundingClientRect();
      if (!rect || (rect.width === 0 && rect.height === 0)) {
        hideSelectionPopover();
        return;
      }

      const passages = [...paperBody.querySelectorAll('[data-eb-start]')].filter((el) => range.intersectsNode(el));
      function boundary(el, node, offset, fallback) {
        if (!el.contains(node)) return Number(el.dataset.ebStart) + fallback;
        const prefix = document.createRange();
        prefix.selectNodeContents(el);
        prefix.setEnd(node, offset);
        return Number(el.dataset.ebStart) + prefix.toString().length;
      }
      const first = passages[0];
      const last = passages.at(-1);
      const start = first && boundary(first, range.startContainer, range.startOffset, 0);
      const end = last && boundary(last, range.endContainer, range.endOffset, last.textContent.length);
      const selectedPage = first && start < end ? pages[pageAt(start)] : null;
      let chIdx = rState.chapterIdx;
      let pageNo = rState.pageIdx + 1;
      if (selectedPage) {
        chIdx = selectedPage.chapterIndex;
        pageNo = pageAt(start) + 1;
      } else if (rState.mode === 'scroll') {
        const el = anchorNode.nodeType === 1 ? anchorNode : anchorNode.parentElement;
        const sec = el?.closest?.('[data-scroll-ch]');
        if (sec) {
          chIdx = Number(sec.dataset.scrollCh) || rState.chapterIdx;
          pageNo = (chapterFirstPage.get(chIdx) ?? rState.pageIdx) + 1;
        }
      }
      const chObj = chapters.find((c) => c.index === chIdx);
      pendingSelection = {
        start, end,
        text: selectedText,
        chapterIdx: chIdx,
        chapterTitle: chObj?.title || pages[rState.pageIdx]?.chapterTitle || `第 ${chIdx} 章`,
        pageNo,
      };

      popover.hidden = false;
      const popW = popover.offsetWidth || 220;
      const popH = popover.offsetHeight || 36;
      const left = Math.min(window.innerWidth - popW - 12, Math.max(12, rect.left + rect.width / 2 - popW / 2));
      const top = Math.max(12, rect.top - popH - 10);
      popover.style.left = `${left}px`;
      popover.style.top = `${top}px`;
    }, 10);
  });

  popover.addEventListener('mousedown', (e) => {
    e.preventDefault(); // Keep selection visually intact while clicking toolbar buttons
  });

  popover.addEventListener('click', async (e) => {
    const btn = e.target.closest('[data-sel-act]');
    if (!btn || !pendingSelection) return;
    const act = btn.dataset.selAct;
    const snap = { ...pendingSelection };
    hideSelectionPopover();
    window.getSelection()?.removeAllRanges();

    if (act === 'copy') {
      try {
        await navigator.clipboard.writeText(snap.text);
        showEbookToast('已复制选中文字');
      } catch {
        showEbookToast('复制失败，请使用 Ctrl+C');
      }
      return;
    }

    if (act === 'ask-ai') {
      const chatInput = document.getElementById('ai-chat-input');
      if (chatInput) {
        chatInput.value = `请帮我深入解读《${eb.title}》中这段话：\n「${snap.text}」`;
        chatInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
        chatInput.focus();
      }
      return;
    }

    if (act === 'add-note') {
      if (!(snap.start < snap.end)) {
        showEbookToast('请在章节标题或正文中选择笔记原文');
        return;
      }
      const tempId = `note-local-${Date.now()}`;
      const localRec = {
        id: tempId,
        ...snap,
        createdAt: new Date().toLocaleString('zh-CN', { hour12: false }).slice(0, 16),
      };
      rState.notes = [...rState.notes, localRec].sort(
        (a, b) => (Number(a.chapterIdx) || 1) - (Number(b.chapterIdx) || 1) || (Number(a.pageNo) || 1) - (Number(b.pageNo) || 1),
      );
      rState.expandedNoteChapters.add(snap.chapterIdx);
      persistLocalNotes();
      switchAsideTab('intro');
      renderNotesTree();
      layout.querySelector('#eb-notes-block')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      showEbookToast(`已加入「${snap.chapterTitle}」读书笔记 (P.${snap.pageNo})`);

      try {
        const resp = await fetch('/api/ebooks/notes', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ bookId: eb.id, note: snap }),
        });
        if (resp.ok) {
          const res = await resp.json();
          if (Array.isArray(res.notes)) {
            rState.notes = res.notes;
            persistLocalNotes();
            renderNotesTree();
          }
        }
      } catch {
        // Keep local note if offline
      }
    }
  });

  _ebookDocClickHandler = (e) => {
    if (!popover.hidden && !popover.contains(e.target) && !paperBody.contains(e.target)) {
      hideSelectionPopover();
    }
  };
  document.addEventListener('mousedown', _ebookDocClickHandler);

  function isCurrentPageBookmarked() {
    const bm = rState.bookmark;
    if (!bm) return false;
    if (rState.mode === 'page') {
      return Number(bm.pageIdx) === rState.pageIdx;
    }
    return Number(bm.chapterIdx) === rState.chapterIdx;
  }

  function syncBookmarkUI() {
    const bm = rState.bookmark;
    const activeHere = isCurrentPageBookmarked();
    bookmarkBtn.classList.toggle('is-bookmarked', activeHere);
    bookmarkBtn.setAttribute('aria-pressed', String(activeHere));
    bookmarkTextEl.textContent = activeHere ? '已设书签' : '书签';
    bookmarkBtn.title = activeHere
      ? '当前页已设为书签（再次点击可取消）'
      : '点击将当前页设为阅读书签';

    if (dom.ebookJumpBookmarkBtn) {
      dom.ebookJumpBookmarkBtn.hidden = false;
      if (bm) {
        const targetPage = Math.min(totalPages, Math.max(1, Number(bm.pageIdx || 0) + 1));
        dom.ebookJumpBookmarkBtn.disabled = false;
        dom.ebookJumpBookmarkBtn.classList.add('has-bookmark');
        dom.ebookJumpBookmarkBtn.textContent = `跳到书签页 · P.${targetPage}`;
        dom.ebookJumpBookmarkBtn.title = `跳回上次书签：${bm.chapterTitle || ''}（第 ${targetPage} 页${bm.savedAt ? ' · ' + bm.savedAt : ''}）`;
      } else {
        dom.ebookJumpBookmarkBtn.disabled = true;
        dom.ebookJumpBookmarkBtn.classList.remove('has-bookmark');
        dom.ebookJumpBookmarkBtn.textContent = '跳到书签页（未设置）';
        dom.ebookJumpBookmarkBtn.title = '请先在阅读页右上角点击「书签」记录当前阅读位置';
      }
    }

    // Highlight bookmarked chapter badge in right TOC
    tocListEl.querySelectorAll('.ebook-toc-item').forEach((btn) => {
      const idx = Number(btn.dataset.chIndex);
      btn.classList.toggle('has-bm', Boolean(bm && Number(bm.chapterIdx) === idx));
    });
  }

  async function saveBookmarkState(nextBm) {
    rState.bookmark = nextBm;
    try {
      if (nextBm) localStorage.setItem(bmKey, JSON.stringify(nextBm));
      else localStorage.removeItem(bmKey);
    } catch {
      // ignore localStorage errors
    }
    syncBookmarkUI();
    try {
      await fetch('/api/ebooks/bookmark', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bookId: eb.id, bookmark: nextBm }),
      });
    } catch {
      // keep local bookmark even if offline
    }
  }

  bookmarkBtn.addEventListener('click', () => {
    if (isCurrentPageBookmarked()) {
      saveBookmarkState(null);
      return;
    }
    const curCh = chapters.find((c) => c.index === rState.chapterIdx);
    const curPageObj = pages[rState.pageIdx];
    const nextBm = {
      pageIdx: rState.mode === 'page' ? rState.pageIdx : (chapterFirstPage.get(rState.chapterIdx) ?? 0),
      chapterIdx: rState.chapterIdx,
      chapterTitle: (curPageObj?.chapterTitle || curCh?.title || '').slice(0, 60),
      mode: rState.mode,
      totalPages,
      savedAt: new Date().toLocaleString('zh-CN', { hour12: false }),
    };
    saveBookmarkState(nextBm);
  });

  if (dom.ebookJumpBookmarkBtn) {
    dom.ebookJumpBookmarkBtn.onclick = () => {
      const bm = rState.bookmark;
      if (!bm) return;
      const targetCh = Math.min(chapters.length, Math.max(1, Number(bm.chapterIdx) || 1));
      let targetPage = Number(bm.pageIdx);
      if (!Number.isFinite(targetPage) || targetPage < 0 || targetPage >= totalPages) {
        targetPage = chapterFirstPage.get(targetCh) ?? 0;
      }
      rState.chapterIdx = targetCh;
      rState.pageIdx = targetPage;
      persist();
      renderReaderBody();
      if (rState.mode === 'scroll') {
        const targetSec = paperBody.querySelector(`[data-scroll-ch="${targetCh}"]`);
        if (targetSec) targetSec.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    };
  }

  function recomputePagination(keepChapter = false) {
    const prevChapter = rState.chapterIdx;
    const rect = paperBody.getBoundingClientRect();
    const res = paginateEbookChapters(chapters, {
      fontPx: FONT_PX_MAP[rState.fontSize] || 17,
      width: rect.width || 780,
      height: rect.height || 640,
    });
    pages = res.pages;
    let end = 0;
    for (const page of pages) {
      page.start = page.isChapterStart ? chapterSources.get(page.chapterIndex).start : end;
      page.bodyStart = page.start + (page.isChapterStart ? page.chapterTitle.length : 0);
      end = page.bodyStart + page.blocks.reduce((n, b) => n + (b.text || '').length, 0);
      page.end = end;
    }
    chapterFirstPage = res.chapterFirstPage;
    totalPages = Math.max(1, pages.length);
    pageInput.max = String(totalPages);
    pageTotalEl.textContent = `/ ${totalPages} 页`;
    if (keepChapter && chapterFirstPage.has(prevChapter)) {
      rState.pageIdx = chapterFirstPage.get(prevChapter);
    } else {
      rState.pageIdx = Math.min(totalPages - 1, Math.max(0, rState.pageIdx));
    }
    renderNotesTree();
  }

  function syncTocHighlight() {
    tocListEl.querySelectorAll('.ebook-toc-item').forEach((btn) => {
      const idx = Number(btn.dataset.chIndex);
      const isActive = idx === rState.chapterIdx;
      btn.classList.toggle('active', isActive);
    });
  }

  function renderToc(filterText = '') {
    const q = filterText.trim().toLowerCase();
    tocListEl.innerHTML = '';
    for (const ch of chapters) {
      if (q && !ch.title.toLowerCase().includes(q)) continue;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `ebook-toc-item${ch.index === rState.chapterIdx ? ' active' : ''}`;
      btn.dataset.chIndex = String(ch.index);
      const pNo = (chapterFirstPage.get(ch.index) ?? 0) + 1;
      btn.innerHTML = `
        <span class="ebook-toc-num">${String(ch.index).padStart(2, '0')}</span>
        <span class="ebook-toc-title">${escapeHtml(ch.title)}</span>
        <span class="ebook-toc-meta">P.${pNo}</span>
      `;
      btn.addEventListener('click', () => {
        rState.chapterIdx = ch.index;
        rState.pageIdx = chapterFirstPage.get(ch.index) ?? 0;
        persist();
        renderReaderBody();
        if (rState.mode === 'scroll') {
          const targetSec = paperBody.querySelector(`[data-scroll-ch="${ch.index}"]`);
          if (targetSec) targetSec.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
      tocListEl.appendChild(btn);
    }
  }

  function renderReaderBody() {
    if (rState.mode === 'page') {
      const p = pages[rState.pageIdx] || pages[0];
      if (!p) return;
      rState.chapterIdx = p.chapterIndex;
      const pct = (((rState.pageIdx + 1) / totalPages) * 100).toFixed(1);
      progressLabel.textContent = `${p.chapterTitle} · 第 ${rState.pageIdx + 1} / ${totalPages} 页 (${pct}%)`;
      progressFill.style.width = `${pct}%`;

      paperBody.className = 'ebook-paper-body mode-page';
      paperBody.innerHTML = `
        <article class="ebook-page-sheet">
          <div class="ebook-page-running-head">
            <span>${escapeHtml(eb.title)}</span>
            <span>${escapeHtml(p.chapterTitle)}</span>
          </div>
          ${p.isChapterStart ? renderPassage('h2', 'ebook-chapter-heading', p.chapterTitle, p.start) : ''}
          <div class="ebook-content-flow">${renderBlocksHtml(p.blocks, p.bodyStart)}</div>
          <div class="ebook-page-folio">— ${rState.pageIdx + 1} / ${totalPages} —</div>
        </article>
      `;
      paperBody.scrollTop = 0;

      prevBtn.textContent = '← 上一页';
      nextBtn.textContent = '下一页 →';
      prevBtn.disabled = rState.pageIdx <= 0;
      nextBtn.disabled = rState.pageIdx >= totalPages - 1;
      pageJumpWrap.hidden = false;
      pageInput.value = String(rState.pageIdx + 1);
    } else {
      // Scroll mode: render current chapter + smooth vertical wheel scrolling with chapter navigation
      const ch = chapters.find((c) => c.index === rState.chapterIdx) || chapters[0];
      if (!ch) return;
      const pct = ((ch.index / Math.max(1, chapters.length)) * 100).toFixed(1);
      progressLabel.textContent = `滚动阅读 · 第 ${ch.index} / ${chapters.length} 章 · ${ch.title} (${pct}%)`;
      progressFill.style.width = `${pct}%`;

      paperBody.className = 'ebook-paper-body mode-scroll';
      // Render a window of up to 5 chapters around current chapter for smooth continuous wheel scrolling without DOM bloat
      const startI = Math.max(0, ch.index - 1);
      const endI = Math.min(chapters.length, startI + 5);
      const slice = chapters.slice(startI, endI);
      paperBody.innerHTML = slice
        .map(
          (c) => `
          <article class="ebook-scroll-chapter" data-scroll-ch="${c.index}">
            <div class="ebook-scroll-ch-tag">第 ${c.index} / ${chapters.length} 章 · 约 ${c.wordCount} 字</div>
            ${renderPassage('h2', 'ebook-chapter-heading', c.title, chapterSources.get(c.index).start)}
            <div class="ebook-content-flow">${renderBlocksHtml(c.blocks, chapterSources.get(c.index).start + c.title.length)}</div>
          </article>
        `,
        )
        .join('');
      paperBody.scrollTop = 0;

      prevBtn.textContent = '← 上一章';
      nextBtn.textContent = '下一章 →';
      prevBtn.disabled = ch.index <= 1;
      nextBtn.disabled = ch.index >= chapters.length;
      pageJumpWrap.hidden = true;
    }
    syncTocHighlight();
    syncBookmarkUI();
  }

  function renderMindmap(targetEl = mmChartEl) {
    if (!eb.mindmap || !targetEl) return;
    renderBookMindmapChart(targetEl, eb.mindmap, { initialDepth: rState.mmDepth });
  }

  // Toolbar bindings
  layout.querySelectorAll('[data-eb-mode]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const m = btn.dataset.ebMode;
      if (m === rState.mode) return;
      rState.mode = m;
      layout.querySelectorAll('[data-eb-mode]').forEach((b) => b.classList.toggle('active', b.dataset.ebMode === m));
      persist();
      renderReaderBody();
    });
  });

  layout.querySelectorAll('[data-eb-font]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const f = btn.dataset.ebFont;
      rState.fontSize = f;
      readerPane.classList.remove('font-sm', 'font-md', 'font-lg');
      readerPane.classList.add(`font-${f}`);
      layout.querySelectorAll('[data-eb-font]').forEach((b) => b.classList.toggle('active', b.dataset.ebFont === f));
      recomputePagination(true);
      persist();
      renderToc(tocSearchEl.value);
      renderReaderBody();
    });
  });

  layout.querySelectorAll('[data-eb-theme]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const th = btn.dataset.ebTheme;
      rState.theme = th;
      readerPane.classList.remove('theme-paper', 'theme-sepia', 'theme-dark');
      readerPane.classList.add(`theme-${th}`);
      layout.querySelectorAll('[data-eb-theme]').forEach((b) => b.classList.toggle('active', b.dataset.ebTheme === th));
      persist();
    });
  });

  prevBtn.addEventListener('click', () => {
    if (rState.mode === 'page') {
      if (rState.pageIdx > 0) {
        rState.pageIdx -= 1;
        persist();
        renderReaderBody();
      }
    } else if (rState.chapterIdx > 1) {
      rState.chapterIdx -= 1;
      rState.pageIdx = chapterFirstPage.get(rState.chapterIdx) ?? 0;
      persist();
      renderReaderBody();
    }
  });

  nextBtn.addEventListener('click', () => {
    if (rState.mode === 'page') {
      if (rState.pageIdx < totalPages - 1) {
        rState.pageIdx += 1;
        persist();
        renderReaderBody();
      }
    } else if (rState.chapterIdx < chapters.length) {
      rState.chapterIdx += 1;
      rState.pageIdx = chapterFirstPage.get(rState.chapterIdx) ?? 0;
      persist();
      renderReaderBody();
    }
  });

  pageInput.addEventListener('change', () => {
    const target = Math.min(totalPages, Math.max(1, Number(pageInput.value) || 1));
    rState.pageIdx = target - 1;
    persist();
    renderReaderBody();
  });

  // Keyboard arrow navigation in page mode
  _ebookKeyHandler = (e) => {
    if (dom.myEbookView.hidden || rState.mode !== 'page') return;
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) return;
    if (e.key === 'ArrowRight') {
      nextBtn.click();
    } else if (e.key === 'ArrowLeft') {
      prevBtn.click();
    }
  };
  window.addEventListener('keydown', _ebookKeyHandler);

  // Right aside tab switching
  layout.querySelectorAll('[data-eb-aside]').forEach((btn) => {
    btn.addEventListener('click', () => {
      switchAsideTab(btn.dataset.ebAside);
    });
  });

  tocSearchEl.addEventListener('input', () => renderToc(tocSearchEl.value));

  layout.querySelectorAll('[data-eb-mm-depth]').forEach((btn) => {
    btn.addEventListener('click', () => {
      rState.mmDepth = Number(btn.dataset.ebMmDepth) || 2;
      layout.querySelectorAll('[data-eb-mm-depth]').forEach((b) => b.classList.toggle('active', b === btn));
      renderMindmap(mmChartEl);
    });
  });
  layout.querySelector('[data-eb-mm-reset]')?.addEventListener('click', () => renderMindmap(mmChartEl));

  // Fullscreen mindmap modal
  layout.querySelector('#eb-mm-fullscreen')?.addEventListener('click', () => {
    const modal = document.createElement('div');
    modal.className = 'ebook-mm-modal';
    modal.innerHTML = `
      <div class="ebook-mm-modal-card">
        <div class="ebook-mm-modal-head">
          <h3>${escapeHtml(eb.title)} · 核心要点脑图</h3>
          <button type="button" class="ebook-mm-close">关闭 ✕</button>
        </div>
        <div class="ebook-mm-modal-chart"></div>
      </div>
    `;
    document.body.appendChild(modal);
    const chartBox = modal.querySelector('.ebook-mm-modal-chart');
    setTimeout(() => renderBookMindmapChart(chartBox, eb.mindmap, { initialDepth: 3 }), 30);
    const closeModal = () => {
      disposeBookMindmap();
      modal.remove();
      if (rState.asideTab === 'mindmap') setTimeout(() => renderMindmap(mmChartEl), 30);
    };
    modal.querySelector('.ebook-mm-close').addEventListener('click', closeModal);
    modal.addEventListener('click', (ev) => {
      if (ev.target === modal) closeModal();
    });
  });

  let resizeTimer = null;
  _ebookResizeHandler = () => {
    if (dom.myEbookView.hidden) return;
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      recomputePagination(true);
      renderToc(tocSearchEl.value);
      renderReaderBody();
    }, 150);
  };
  window.addEventListener('resize', _ebookResizeHandler);

  recomputePagination(false);
  renderToc('');
  renderReaderBody();
}

function renderDailyTerminal(daily) {
  const terminal = document.getElementById('wind-daily-terminal');
  const dailyChart = document.getElementById('daily-monitor-chart');
  if (!terminal || !dailyChart) return;
  const hasBars = Boolean(daily?.bars?.length);
  terminal.hidden = !hasBars;
  if (!hasBars) {
    renderDailyMarketChart(dailyChart, null);
    return;
  }

  const bars = daily.bars;
  const expma = daily.expma || {};
  const expmaOrder = daily.expmaOrder || [10, 20, 30, 60, 250, 800, 200, 450];
  const expmaColors = daily.expmaColors || {};
  const amoMa5 = daily.amoMa5 || [];
  const amoMa10 = daily.amoMa10 || [];
  const amoMa20 = daily.amoMa20 || [];

  const ohlcEl = document.getElementById('daily-term-ohlc');
  const expmaEl = document.getElementById('daily-term-expma');
  const rangeEl = document.getElementById('daily-term-range');
  const amoEl = document.getElementById('daily-term-amo');
  const quoteEl = document.getElementById('daily-term-quote');

  const fmtPct = (v) => (v == null ? '--' : `${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}%`);
  const fmtSigned = (v) => (v == null ? '--' : `${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}`);
  const fmtTrillion = (v) => (v == null ? '--' : `${(Number(v) / 10000).toFixed(2)}万亿`);

  const updateStrips = (idx) => {
    const i = Math.max(0, Math.min(bars.length - 1, idx));
    const b = bars[i];
    const [o, c, l, h] = b.ohlc;
    const chg = b.change ?? 0;
    const chgPct = b.changePct ?? 0;
    const prevC = b.prevClose || o;
    const amp = prevC ? ((h - l) / prevC) * 100 : 0;
    const toneClass = chg >= 0 ? 'up' : 'down';

    ohlcEl.innerHTML = '';
    const items = [
      ['sym', '000985.CSI[中证全指]'],
      ['dt', b.date.replace(/-/g, '/')],
      [`kv ${toneClass}`, `收${c.toFixed(2)}`],
      [`kv ${toneClass}`, `幅${fmtPct(chgPct)}(${fmtSigned(chg)})`],
      ['kv', `开${o.toFixed(2)}`],
      ['kv', `高${h.toFixed(2)}`],
      ['kv', `低${l.toFixed(2)}`],
      ['kv', `振${amp.toFixed(2)}%`],
      ['kv', `额${fmtTrillion(b.val)}`],
    ];
    for (const [cls, text] of items) {
      const span = document.createElement('span');
      span.className = cls;
      span.textContent = text;
      ohlcEl.appendChild(span);
    }

    expmaEl.innerHTML = '';
    const pHead = document.createElement('span');
    pHead.className = 'periods';
    pHead.textContent = `(${expmaOrder.join(',')})`;
    expmaEl.appendChild(pHead);
    for (const p of expmaOrder) {
      const val = expma[String(p)]?.[i];
      const chip = document.createElement('span');
      chip.className = 'chip';
      chip.style.color = expmaColors[String(p)] || '#94a3b8';
      chip.textContent = `EXPMA${p}: ${val != null ? Number(val).toFixed(2) : '--'}`;
      expmaEl.appendChild(chip);
    }

    amoEl.innerHTML = '';
    const amoItems = [
      ['amo-v', `AMO: ${fmtTrillion(b.val)}`],
      ['ma5-v', `MA(5): ${fmtTrillion(amoMa5[i])}`],
      ['ma10-v', `MA(10): ${fmtTrillion(amoMa10[i])}`],
      ['ma20-v', `MA(20): ${fmtTrillion(amoMa20[i])}`],
    ];
    for (const [cls, text] of amoItems) {
      const span = document.createElement('span');
      span.className = cls;
      span.textContent = text;
      amoEl.appendChild(span);
    }
  };

  // Render right-hand official quote panel
  const q = daily.quote || {};
  const qTone = (q.change ?? 0) >= 0 ? 'up' : 'down';
  quoteEl.innerHTML = '';

  const headDiv = document.createElement('div');
  headDiv.className = 'wind-tq-head';
  const nameSpan = document.createElement('span');
  nameSpan.className = 'wind-tq-name';
  nameSpan.textContent = q.name || '中证全指';
  const codeSpan = document.createElement('span');
  codeSpan.className = 'wind-tq-code';
  codeSpan.textContent = q.shortCode || '000985';
  headDiv.append(nameSpan, codeSpan);
  quoteEl.appendChild(headDiv);

  const priceRow = document.createElement('div');
  priceRow.className = 'wind-tq-price-row';
  const priceSpan = document.createElement('span');
  priceSpan.className = `wind-tq-price ${qTone}`;
  priceSpan.textContent = q.close != null ? Number(q.close).toFixed(2) : '--';
  const chgDiv = document.createElement('div');
  chgDiv.className = `wind-tq-chg ${qTone}`;
  const chgLine1 = document.createElement('span');
  chgLine1.textContent = fmtSigned(q.change);
  const chgLine2 = document.createElement('span');
  chgLine2.textContent = fmtPct(q.changePct);
  chgDiv.append(chgLine1, chgLine2);
  priceRow.append(priceSpan, chgDiv);
  quoteEl.appendChild(priceRow);

  const subDiv = document.createElement('div');
  subDiv.className = 'wind-tq-sub';
  subDiv.textContent = `CSI 收盘 · ${q.date || '--'}`;
  quoteEl.appendChild(subDiv);

  const listDiv = document.createElement('div');
  listDiv.className = 'wind-tq-list';
  const listRows = [
    ['金额', q.amountTrillion != null ? `${q.amountTrillion.toFixed(2)}万亿` : '--', ''],
    ['成交量', q.volumeBillion != null ? `${q.volumeBillion.toFixed(2)}亿股` : '--', ''],
    ['开盘', `${q.open?.toFixed(2) ?? '--'} (${fmtPct(q.openPct)})`, q.openPct >= 0 ? 'up' : 'down'],
    ['最高', `${q.high?.toFixed(2) ?? '--'} (${fmtPct(q.highPct)})`, q.highPct >= 0 ? 'up' : 'down'],
    ['最低', `${q.low?.toFixed(2) ?? '--'} (${fmtPct(q.lowPct)})`, q.lowPct >= 0 ? 'up' : 'down'],
    ['振幅', q.amplitude != null ? `${q.amplitude.toFixed(2)}%` : '--', ''],
    ['市盈率(官方)', q.pe != null ? q.pe.toFixed(2) : '--', ''],
  ];
  for (const [k, v, tone] of listRows) {
    const r = document.createElement('div');
    r.className = 'wind-tq-row';
    const kEl = document.createElement('span');
    kEl.className = 'k';
    kEl.textContent = k;
    const vEl = document.createElement('span');
    vEl.className = tone ? `v ${tone}` : 'v';
    vEl.textContent = v;
    r.append(kEl, vEl);
    listDiv.appendChild(r);
  }
  quoteEl.appendChild(listDiv);

  const grid2 = document.createElement('div');
  grid2.className = 'wind-tq-grid2';
  const cells = [
    ['5日', fmtPct(q.ret5d), q.ret5d >= 0 ? 'up' : 'down'],
    ['20日', fmtPct(q.ret20d), q.ret20d >= 0 ? 'up' : 'down'],
    ['60日', fmtPct(q.ret60d), q.ret60d >= 0 ? 'up' : 'down'],
    ['今年', fmtPct(q.retYtd), q.retYtd >= 0 ? 'up' : 'down'],
    ['52周高', q.high52w != null ? q.high52w.toFixed(2) : '--', ''],
    ['52周低', q.low52w != null ? q.low52w.toFixed(2) : '--', ''],
  ];
  for (const [k, v, tone] of cells) {
    const cell = document.createElement('div');
    cell.className = 'wind-tq-cell';
    const kEl = document.createElement('span');
    kEl.className = 'k';
    kEl.textContent = k;
    const vEl = document.createElement('span');
    vEl.className = tone ? `v ${tone}` : 'v';
    vEl.textContent = v;
    cell.append(kEl, vEl);
    grid2.appendChild(cell);
  }
  quoteEl.appendChild(grid2);

  const srcDiv = document.createElement('div');
  srcDiv.className = 'wind-tq-source';
  srcDiv.textContent = '数据来源：中证指数有限公司官网 (csindex.com.cn · 000985)';
  quoteEl.appendChild(srcDiv);

  // Wire zoom preset buttons
  const zoomBtns = terminal.querySelectorAll('.wind-zoom-btn');
  for (const btn of zoomBtns) {
    btn.classList.toggle('active', Number(btn.dataset.dailyDays) === 157);
    btn.onclick = () => {
      const days = Number(btn.dataset.dailyDays) || 157;
      for (const b of zoomBtns) b.classList.toggle('active', b === btn);
      setDailyMarketZoomDays(days);
    };
  }

  renderDailyMarketChart(dailyChart, daily, {
    defaultDays: 157,
    onHoverBar: (idx) => updateStrips(idx),
    onLeaveChart: () => updateStrips(bars.length - 1),
    onRangeChange: (sIdx, eIdx) => {
      const d1 = bars[sIdx]?.date?.replace(/-/g, '/') || '--';
      const d2 = bars[eIdx]?.date?.replace(/-/g, '/') || '--';
      const cnt = Math.max(0, eIdx - sIdx + 1);
      rangeEl.textContent = `${d1}-${d2}(${cnt}日)`;
    },
  });
}

function renderMarketBottomView(detail) {
  const host = dom.marketBottomView;
  const bd = detail?.bottomData;
  if (!host || !bd) return;

  const m = bd.metrics || {};
  const toneCls = bd.verdictTone === 'up' ? 'is-up' : (bd.verdictTone === 'down' ? 'is-down' : 'is-neutral');

  host.innerHTML = `
    <section class="card-block mb-verdict-card ${toneCls}">
      <div class="mb-verdict-head">
        <div>
          <span class="mb-score-pill ${toneCls}">${escapeHtml(bd.verdictBadge || '')}</span>
          <h2 class="mb-verdict-title">${escapeHtml(bd.verdict || '')}</h2>
        </div>
        <span class="card-meta">数据截至 ${escapeHtml(bd.latestDate || '--')} · 刷新于 ${escapeHtml(bd.updatedAtStr || '--')}</span>
      </div>
      <div class="mb-advice-banner">
        <strong>${escapeHtml(bd.adviceAction || '')}</strong>
      </div>
      <div class="mb-advice-list">
        ${(bd.adviceDetail || []).map((line) => `<p>${escapeHtml(line)}</p>`).join('')}
      </div>
    </section>

    <section class="card-block">
      <div class="card-header">
        <div>
          <h2>资金跟踪：中证全指、股票型ETF累计净流入与融资余额走势</h2>
          <span class="card-meta">权威数据源：中证指数官网(000985) · 沪深北交易所两融(RPTA_RZRQ_LSHJ) · 10只核心宽基ETF净流入</span>
        </div>
        <div class="range-group" role="group" aria-label="资金跟踪区间">
          <button type="button" class="mb-range-btn active" data-mb-range="ALL">2024至今</button>
          <button type="button" class="mb-range-btn" data-mb-range="120D">近120日(含ETF净流)</button>
        </div>
      </div>
      <div id="mb-capital-chart" class="mb-chart-box" role="img" aria-label="中证全指、股票型ETF累计净流入与融资余额走势图"></div>
      <p class="stats-caption-line">
        最新状态（${escapeHtml(bd.latestDate || '--')}）：中证全指 <b>${m.csiClose?.toLocaleString() ?? '--'}</b> 点（${m.csiChgPct >= 0 ? '+' : ''}${m.csiChgPct?.toFixed(2) ?? '--'}%），
        融资余额 <b>${m.latestMargin?.toLocaleString() ?? '--'} 亿元</b>（近20日 ${m.margin20dChg >= 0 ? '+' : ''}${m.margin20dChg?.toFixed(2) ?? '--'} 亿 / 近5日 ${m.margin5dChg >= 0 ? '+' : ''}${m.margin5dChg?.toFixed(2) ?? '--'} 亿），
        核心宽基ETF近20日净流 <b>${m.etf20dSum >= 0 ? '+' : ''}${m.etf20dSum?.toFixed(2) ?? '--'} 亿元</b>（近60日 ${m.etf60dSum >= 0 ? '+' : ''}${m.etf60dSum?.toFixed(2) ?? '--'} 亿元）。
      </p>
    </section>

    <div class="mb-grid-2">
      <section class="card-block">
        <div class="card-header">
          <h2>五维底部研判评分卡</h2>
          <span class="card-meta">总分 ${bd.totalScore ?? '--'} / 100</span>
        </div>
        <div class="mb-factor-list">
          ${(bd.factors || []).map((f) => {
            const pct = f.max ? Math.round((f.score / f.max) * 100) : 0;
            return `
              <div class="mb-factor-item">
                <div class="mb-factor-top">
                  <span class="mb-factor-name">${escapeHtml(f.name)}</span>
                  <span class="mb-factor-score">${f.score} / ${f.max}</span>
                </div>
                <div class="mb-factor-bar"><div class="mb-factor-fill" style="width:${pct}%"></div></div>
                <div class="mb-factor-detail">${escapeHtml(f.detail)}</div>
              </div>
            `;
          }).join('')}
        </div>
      </section>

      <section class="card-block">
        <div class="card-header">
          <h2>宽基与风格强弱对比（5日 vs 20日）</h2>
          <span class="card-meta">全市场成交额 ${m.amoTrillion?.toFixed(2) ?? '--'} 万亿（20日均量 ${m.amoRatio20d?.toFixed(2) ?? '--'}x）</span>
        </div>
        <div id="mb-style-chart" class="mb-style-chart" role="img" aria-label="宽基与风格强弱对比柱状图"></div>
        <p class="stats-caption-line">
          估值安全边际：中证全指官方 PE <b>${m.pe?.toFixed(2) ?? '--'} 倍</b>（近10年 <b>${m.pePercentile10y?.toFixed(1) ?? '--'}%</b> 分位），
          10年期国债收益率 <b>${m.bond10y?.toFixed(2) ?? '--'}%</b>，股债收益差 ERP <b>${m.erp?.toFixed(2) ?? '--'}%</b>。
        </p>
      </section>
    </div>
  `;

  const capEl = host.querySelector('#mb-capital-chart');
  const styleEl = host.querySelector('#mb-style-chart');
  renderMarketBottomCharts(capEl, styleEl, bd, 'ALL');

  for (const btn of host.querySelectorAll('.mb-range-btn')) {
    btn.addEventListener('click', () => {
      for (const b of host.querySelectorAll('.mb-range-btn')) b.classList.toggle('active', b === btn);
      renderMarketBottomCharts(capEl, styleEl, bd, btn.dataset.mbRange || 'ALL');
    });
  }
}

function renderStage(detail) {
  if (dom.marketBottomView) {
    dom.marketBottomView.hidden = !detail.isMarketBottom;
  }
  const monitor = document.getElementById('daily-monitor');
  monitor.hidden = detail.id !== 'csi-all-share';
  const daily = !monitor.hidden && detail.dailyMonitor;
  document.getElementById('daily-monitor-reading').textContent = daily?.reading || daily?.error || '暂无官方日行情。';
  document.getElementById('daily-monitor-context').textContent = daily?.context || '';
  document.getElementById('daily-monitor-advice').textContent = daily?.advice ? `观察建议（非预测）：${daily.advice}` : '';
  renderDailyTerminal(daily || null);
  dom.stageBreadcrumb.textContent = `${detail.domainLabel} / ${detail.categoryLabel}`;
  dom.stageCode.textContent = detail.code || '--';
  dom.stageSourceNote.textContent = detail.dataSourceNote || '';
  dom.stageTitle.textContent = detail.title;
  dom.stageSubtitle.textContent = detail.subtitle || '';

  dom.rangeGroup.hidden = !detail.supportsRange;
  for (const btn of dom.rangeGroup.querySelectorAll('.range-btn')) {
    btn.classList.toggle('active', btn.dataset.range === state.range);
  }

  const canEditHolding = detail.domain === 'mine' && Boolean(detail.holding);
  dom.holdingActions.hidden = !canEditHolding;

  dom.kpiGrid.innerHTML = '';
  dom.kpiGrid.hidden = false;
  if (dom.ebookJumpBookmarkBtn) {
    dom.ebookJumpBookmarkBtn.hidden = true;
    dom.ebookJumpBookmarkBtn.onclick = null;
  }
  for (const kpi of detail.kpis || []) {
    const card = document.createElement('div');
    card.className = 'kpi-card';
    card.innerHTML = '<span class="kpi-label"></span><span class="kpi-value"></span>';
    card.querySelector('.kpi-label').textContent = kpi.label;
    const valEl = card.querySelector('.kpi-value');
    valEl.textContent = kpi.value;
    if (kpi.tone && kpi.tone !== 'neutral') valEl.classList.add(kpi.tone);
    dom.kpiGrid.appendChild(card);
  }

  if (detail.isMarketBottom) {
    dom.sixDimensionsView.hidden = true;
    dom.bookDetailView.hidden = true;
    dom.paperDetailView.hidden = true;
    dom.macroStrategyView.hidden = true;
    dom.indexValuationView.hidden = true;
    dom.marketBottomView.hidden = false;
    dom.myEbookView.hidden = true;
    dom.chartSection.hidden = true;
    dom.summarySection.hidden = true;
    dom.returnCompCard.hidden = true;
    dom.compoundGrowthCard.hidden = true;
    dom.csi300CompoundCard.hidden = true;
    dom.divLowVolCompoundCard.hidden = true;
    csiStatsEls.card.hidden = true;
    dlvStatsEls.card.hidden = true;
    dom.freqGroup.hidden = true;
    dom.logScaleBtn.hidden = true;
    renderMarketBottomView(detail);
    resizeChart();
    aiPanel.setTarget({
      domain: detail.domain,
      category: detail.category,
      id: detail.id,
      range: state.range,
    });
    return;
  }

  if (detail.isSixDimensions) {
    dom.sixDimensionsView.hidden = false;
    dom.bookDetailView.hidden = true;
    dom.paperDetailView.hidden = true;
    dom.macroStrategyView.hidden = true;
    dom.indexValuationView.hidden = true;
    dom.myEbookView.hidden = true;
    dom.chartSection.hidden = true;
    dom.summarySection.hidden = true;
    dom.returnCompCard.hidden = true;
    dom.compoundGrowthCard.hidden = true;
    dom.csi300CompoundCard.hidden = true;
    dom.divLowVolCompoundCard.hidden = true;
    csiStatsEls.card.hidden = true;
    dlvStatsEls.card.hidden = true;
    dom.freqGroup.hidden = true;
    dom.logScaleBtn.hidden = true;
    renderSixDimensions(detail);
    resizeChart();
    aiPanel.setTarget({
      domain: detail.domain,
      category: detail.category,
      id: detail.id,
      range: state.range,
    });
    return;
  }

  if (detail.isMacroStrategy) {
    dom.sixDimensionsView.hidden = true;
    dom.bookDetailView.hidden = true;
    dom.paperDetailView.hidden = true;
    dom.macroStrategyView.hidden = false;
    dom.indexValuationView.hidden = true;
    dom.myEbookView.hidden = true;
    dom.chartSection.hidden = true;
    dom.summarySection.hidden = true;
    dom.returnCompCard.hidden = true;
    dom.compoundGrowthCard.hidden = true;
    dom.csi300CompoundCard.hidden = true;
    dom.divLowVolCompoundCard.hidden = true;
    csiStatsEls.card.hidden = true;
    dlvStatsEls.card.hidden = true;
    dom.freqGroup.hidden = true;
    dom.logScaleBtn.hidden = true;
    renderMacroStrategy(detail);
    resizeChart();
    aiPanel.setTarget({
      domain: detail.domain,
      category: detail.category,
      id: detail.id,
      range: state.range,
    });
    return;
  }

  if (detail.viewType === 'index-valuation') {
    dom.sixDimensionsView.hidden = true;
    dom.bookDetailView.hidden = true;
    dom.paperDetailView.hidden = true;
    dom.macroStrategyView.hidden = true;
    dom.indexValuationView.hidden = false;
    dom.myEbookView.hidden = true;
    dom.chartSection.hidden = true;
    dom.summarySection.hidden = true;
    dom.returnCompCard.hidden = true;
    dom.compoundGrowthCard.hidden = true;
    dom.csi300CompoundCard.hidden = true;
    dom.divLowVolCompoundCard.hidden = true;
    csiStatsEls.card.hidden = true;
    dlvStatsEls.card.hidden = true;
    dom.freqGroup.hidden = true;
    dom.logScaleBtn.hidden = true;
    renderIndexValuation(detail);
    resizeChart();
    aiPanel.setTarget({
      domain: detail.domain,
      category: detail.category,
      id: detail.id,
      range: state.range,
    });
    return;
  }

  if (detail.isMyEbook) {
    dom.kpiGrid.hidden = true;
    dom.sixDimensionsView.hidden = true;
    dom.bookDetailView.hidden = true;
    dom.paperDetailView.hidden = true;
    dom.macroStrategyView.hidden = true;
    dom.indexValuationView.hidden = true;
    dom.myEbookView.hidden = false;
    dom.chartSection.hidden = true;
    dom.summarySection.hidden = true;
    dom.returnCompCard.hidden = true;
    dom.compoundGrowthCard.hidden = true;
    dom.csi300CompoundCard.hidden = true;
    dom.divLowVolCompoundCard.hidden = true;
    csiStatsEls.card.hidden = true;
    dlvStatsEls.card.hidden = true;
    dom.freqGroup.hidden = true;
    dom.logScaleBtn.hidden = true;
    renderMyEbookView(detail);
    aiPanel.setTarget({
      domain: detail.domain,
      category: detail.category,
      id: detail.id,
      range: state.range,
    });
    return;
  }

  if (detail.isBookDetail) {
    dom.sixDimensionsView.hidden = true;
    dom.bookDetailView.hidden = false;
    dom.paperDetailView.hidden = true;
    dom.macroStrategyView.hidden = true;
    dom.indexValuationView.hidden = true;
    dom.myEbookView.hidden = true;
    dom.chartSection.hidden = true;
    dom.summarySection.hidden = true;
    dom.returnCompCard.hidden = true;
    dom.compoundGrowthCard.hidden = true;
    dom.csi300CompoundCard.hidden = true;
    dom.divLowVolCompoundCard.hidden = true;
    csiStatsEls.card.hidden = true;
    dlvStatsEls.card.hidden = true;
    dom.freqGroup.hidden = true;
    dom.logScaleBtn.hidden = true;
    renderBookDetail(detail);
    resizeChart();
    aiPanel.setTarget({
      domain: detail.domain,
      category: detail.category,
      id: detail.id,
      range: state.range,
    });
    return;
  }

  if (detail.isPaperDetail) {
    dom.sixDimensionsView.hidden = true;
    dom.bookDetailView.hidden = true;
    dom.paperDetailView.hidden = false;
    dom.macroStrategyView.hidden = true;
    dom.indexValuationView.hidden = true;
    dom.myEbookView.hidden = true;
    dom.chartSection.hidden = true;
    dom.summarySection.hidden = true;
    dom.returnCompCard.hidden = true;
    dom.compoundGrowthCard.hidden = true;
    dom.csi300CompoundCard.hidden = true;
    dom.divLowVolCompoundCard.hidden = true;
    csiStatsEls.card.hidden = true;
    dlvStatsEls.card.hidden = true;
    dom.freqGroup.hidden = true;
    dom.logScaleBtn.hidden = true;
    renderPaperDetail(detail);
    aiPanel.setTarget({
      domain: detail.domain,
      category: detail.category,
      id: detail.id,
      range: state.range,
    });
    return;
  }

  dom.sixDimensionsView.hidden = true;
  dom.bookDetailView.hidden = true;
  dom.paperDetailView.hidden = true;
  dom.macroStrategyView.hidden = true;
  dom.indexValuationView.hidden = true;
  dom.myEbookView.hidden = true;
  dom.chartSection.hidden = false;
  dom.summarySection.hidden = false;

  dom.chartTitle.textContent = `${detail.title} · 走势与结构`;
  renderWindBoard(detail);
  renderReturnComparison(detail);
  renderChart(dom.mainChart, detail.chart, { useLogScale: state.useLogScale });
  renderCompoundGrowth(detail);
  renderStatsAnalysis(detail);
  resizeChart();

  dom.stageSummary.textContent = detail.summary || '';
  if (Array.isArray(detail.highlights) && detail.highlights.length) {
    dom.stageHighlights.hidden = false;
    dom.stageHighlights.innerHTML = '';
    for (const h of detail.highlights) {
      const li = document.createElement('li');
      li.textContent = h;
      dom.stageHighlights.appendChild(li);
    }
  } else {
    dom.stageHighlights.hidden = true;
  }

  dom.detailThead.innerHTML = '';
  dom.detailTbody.innerHTML = '';
  if (detail.table?.columns?.length) {
    const tr = document.createElement('tr');
    for (const col of detail.table.columns) {
      const th = document.createElement('th');
      th.textContent = col;
      tr.appendChild(th);
    }
    dom.detailThead.appendChild(tr);

    for (const row of detail.table.rows || []) {
      const r = document.createElement('tr');
      row.forEach((cell, colIdx) => {
        const td = document.createElement('td');
        td.textContent = cell;
        const colName = String(detail.table.columns[colIdx] || '');
        if (colName.includes('涨跌') && typeof cell === 'string') {
          if (cell.startsWith('+')) td.classList.add('cell-up');
          else if (cell.startsWith('-')) td.classList.add('cell-down');
        }
        r.appendChild(td);
      });
      dom.detailTbody.appendChild(r);
    }
  }

  aiPanel.setTarget({
    domain: detail.domain,
    category: detail.category,
    id: detail.id,
    range: state.range,
  });
}

function openHoldingModal(kind, existing = null) {
  const isStock = kind === 'stocks';
  dom.modalError.hidden = true;
  dom.modalTitle.textContent = existing ? `编辑${isStock ? '股票' : '基金'}持仓` : `添加${isStock ? '股票' : '基金'}持仓`;
  dom.holdingId.value = existing?.id || '';
  dom.holdingKind.value = kind;
  dom.holdingCode.value = existing?.code || '';
  dom.holdingName.value = existing?.name || '';
  dom.holdingGroupLabel.textContent = isStock ? '所属行业' : '基金类别';
  dom.holdingGroup.value = isStock ? existing?.sector || '' : existing?.category || '';
  dom.holdingSharesLabel.textContent = isStock ? '持股数 (股)' : '持有份额 (份)';
  dom.holdingShares.value = existing?.shares ?? '';
  dom.holdingCostLabel.textContent = isStock ? '持仓成本价 (¥)' : '持仓成本净值';
  dom.holdingCost.value = isStock ? existing?.costPrice ?? '' : existing?.costNav ?? '';
  dom.holdingCurrentLabel.textContent = isStock ? '最新现价 (¥)' : '最新单位净值';
  dom.holdingCurrent.value = isStock ? existing?.currentPrice ?? '' : existing?.currentNav ?? '';
  dom.holdingDailyPct.value = existing?.dailyChangePct ?? 0;
  dom.holdingNotes.value = existing?.notes || '';
  dom.modal.showModal();
}

function initDivider() {
  const minW = 240;
  const maxW = 560;
  let dragging = false;

  function applyWidth(px) {
    const clamped = Math.max(minW, Math.min(maxW, Math.round(px)));
    document.documentElement.style.setProperty('--sidebar-width', `${clamped}px`);
    dom.divider.setAttribute('aria-valuenow', String(clamped));
    resizeChart();
  }

  dom.divider.addEventListener('pointerdown', (e) => {
    dragging = true;
    document.body.classList.add('resizing-panels');
    dom.divider.setPointerCapture(e.pointerId);
  });

  dom.divider.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const shellRect = document.querySelector('.workspace').getBoundingClientRect();
    applyWidth(e.clientX - shellRect.left);
  });

  const endDrag = () => {
    if (!dragging) return;
    dragging = false;
    document.body.classList.remove('resizing-panels');
  };
  dom.divider.addEventListener('pointerup', endDrag);
  dom.divider.addEventListener('pointercancel', endDrag);

  dom.divider.addEventListener('keydown', (e) => {
    const current = Number(dom.divider.getAttribute('aria-valuenow') || 370);
    if (e.key === 'ArrowLeft') {
      e.preventDefault();
      applyWidth(current - 20);
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      applyWidth(current + 20);
    }
  });
}

async function refreshCatalog(keepSelection = false) {
  const resp = await fetch('/api/catalog', { cache: 'no-store' });
  state.catalog = await resp.json();
  renderNavigation(!keepSelection);
  if (keepSelection && state.itemId) {
    await loadDetail();
  }
}

async function refreshHealth() {
  try {
    const healthResp = await fetch('/api/health', { cache: 'no-store' });
    const health = await healthResp.json();
    if (health.configured) {
      dom.llmPulse.classList.remove('warn');
      dom.llmStatusText.textContent = `LLM 就绪 · ${health.model}`;
    } else {
      dom.llmPulse.classList.add('warn');
      dom.llmStatusText.textContent = 'LLM 未配置';
    }
    aiPanel.setModelInfo(health);
  } catch {
    dom.llmPulse.classList.add('warn');
    dom.llmStatusText.textContent = '无法连接服务';
  }
}

async function handleRefreshAll() {
  if (!dom.refreshAllBtn || dom.refreshAllBtn.disabled) return;
  const labelEl = dom.refreshAllBtn.querySelector('.refresh-label');
  dom.refreshAllBtn.disabled = true;
  dom.refreshAllBtn.classList.add('is-loading');
  if (labelEl) labelEl.textContent = '刷新中…';
  try {
    const resp = await fetch('/api/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    });
    const info = await resp.json();
    if (!resp.ok) throw new Error(info.error || '刷新失败');
    await Promise.all([refreshHealth(), refreshCatalog(true)]);
    triggerFuncMedBackgroundTranslation(true);
    if (dom.dataModePill && info.asOfDate) {
      dom.dataModePill.textContent = `已更新至 ${info.asOfDate}（行情 ${info.latestTradingDate}）`;
    }
  } catch (err) {
    if (dom.dataModePill) {
      dom.dataModePill.textContent = `刷新失败：${err.message}`;
    }
  } finally {
    dom.refreshAllBtn.disabled = false;
    dom.refreshAllBtn.classList.remove('is-loading');
    if (labelEl) labelEl.textContent = '刷新';
  }
}

async function init() {
  initDivider();
  window.addEventListener('resize', resizeChart);

  dom.navSearch.addEventListener('input', () => {
    state.filterText = dom.navSearch.value;
    renderNavList(false);
  });

  for (const btn of dom.rangeGroup.querySelectorAll('.range-btn')) {
    btn.addEventListener('click', () => {
      state.range = btn.dataset.range;
      loadDetail();
    });
  }

  for (const btn of dom.freqGroup.querySelectorAll('.freq-btn')) {
    btn.addEventListener('click', () => {
      state.freq = btn.dataset.freq;
      if (state.currentDetail?.supportsFreq && !state.currentDetail?.isWindBoard) {
        if (state.freq === 'month' && ['1M', '3M', '6M'].includes(state.range)) {
          state.range = 'ALL';
        } else if (state.freq === 'week' && ['1M', '3M'].includes(state.range)) {
          state.range = '3Y';
        }
      }
      loadDetail();
    });
  }

  for (const btn of dom.returnModeGroup.querySelectorAll('.return-mode-btn')) {
    btn.addEventListener('click', () => {
      state.returnMode = btn.dataset.returnMode;
      if (state.currentDetail) {
        renderReturnComparison(state.currentDetail);
      }
    });
  }

  // Stats Analysis toolbar controls for both 000985.CSI and H30269.CSI
  bindStatsControls(csiStatsEls, state.csiStats, () => state.currentDetail?.statsAnalysis, renderCsiStatsCaption);
  bindStatsControls(dlvStatsEls, state.dlvStats, () => state.currentDetail?.divLowVolStatsAnalysis, renderDlvStatsCaption);

  dom.logScaleBtn.addEventListener('click', () => {
    state.useLogScale = !state.useLogScale;
    if (state.currentDetail) {
      renderWindBoard(state.currentDetail);
      renderChart(dom.mainChart, state.currentDetail.chart, { useLogScale: state.useLogScale });
    }
  });

  dom.addHoldingBtn.addEventListener('click', () => {
    openHoldingModal(state.categoryId, null);
  });

  dom.editHoldingBtn.addEventListener('click', () => {
    if (state.currentDetail?.holding) {
      openHoldingModal(state.categoryId, state.currentDetail.holding);
    }
  });

  dom.deleteHoldingBtn.addEventListener('click', async () => {
    const holding = state.currentDetail?.holding;
    if (!holding) return;
    const resp = await fetch(
      `/api/portfolio?kind=${encodeURIComponent(state.categoryId)}&id=${encodeURIComponent(holding.id)}`,
      { method: 'DELETE' },
    );
    if (resp.ok) {
      await refreshCatalog(false);
    }
  });

  dom.modalCloseBtn.addEventListener('click', () => dom.modal.close());
  dom.modalCancelBtn.addEventListener('click', () => dom.modal.close());

  dom.holdingForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const kind = dom.holdingKind.value;
    const payload = {
      id: dom.holdingId.value || undefined,
      kind,
      code: dom.holdingCode.value.trim(),
      name: dom.holdingName.value.trim(),
      shares: Number(dom.holdingShares.value),
      cost: Number(dom.holdingCost.value),
      current: Number(dom.holdingCurrent.value),
      dailyChangePct: Number(dom.holdingDailyPct.value || 0),
      notes: dom.holdingNotes.value.trim(),
    };
    if (kind === 'stocks') payload.sector = dom.holdingGroup.value.trim() || '自选行业';
    else payload.category = dom.holdingGroup.value.trim() || '混合型';

    const resp = await fetch('/api/portfolio', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const result = await resp.json();
    if (!resp.ok) {
      dom.modalError.textContent = result.error || '保存失败';
      dom.modalError.hidden = false;
      return;
    }
    dom.modal.close();
    state.itemId = result.saved.id;
    await refreshCatalog(true);
  });

  if (dom.refreshAllBtn) {
    dom.refreshAllBtn.addEventListener('click', handleRefreshAll);
  }

  await refreshHealth();
  await refreshCatalog(false);
  triggerFuncMedBackgroundTranslation(true);
}

init();
