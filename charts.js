/**
 * ECharts visualization renderer for Finance Fabric.
 * Matches Knowledge Fabric's moss/paper palette with A-share up/down conventions.
 */

const COLORS = {
  ink: '#172321',
  muted: '#65726d',
  line: '#dbe1d8',
  moss: '#176b55',
  mossDark: '#104536',
  up: '#c3463d',
  down: '#176b55',
  sun: '#d99a1e',
  palette: ['#176b55', '#d99a1e', '#c3463d', '#4f8699', '#8a7ab5', '#4c9e82', '#d97c6b', '#5d7b6f'],
};

let chartInstance = null;
let dailyChart = null;
let forecastChartInstance = null;
let mbCapChart = null;
let mbStyleChart = null;
const compoundChartInstances = new Map();
const statsAnalysisChartInstances = new Map();
const sixDimChartInstances = new Map();
const macroStrategyChartInstances = new Map();
let bookMindmapInstance = null;

export function disposeBookMindmap() {
  if (bookMindmapInstance) {
    bookMindmapInstance.dispose();
    bookMindmapInstance = null;
  }
}

function ensureSixDimInstance(container) {
  if (!window.echarts || !container) return null;
  const key = container.id || container;
  let inst = sixDimChartInstances.get(key);
  if (!inst || inst.getDom() !== container) {
    if (inst) inst.dispose();
    inst = window.echarts.init(container);
    sixDimChartInstances.set(key, inst);
  }
  return inst;
}

export function disposeSixDimCharts() {
  for (const inst of sixDimChartInstances.values()) {
    inst.dispose();
  }
  sixDimChartInstances.clear();
}

function ensureInstance(container) {
  if (!window.echarts) {
    throw new Error('ECharts 未能加载，请检查本地 vendor/echarts.min.js。');
  }
  if (!chartInstance || chartInstance.getDom() !== container) {
    if (chartInstance) chartInstance.dispose();
    chartInstance = window.echarts.init(container);
  }
  return chartInstance;
}

export function resizeChart() {
  dailyChart?.resize();
  mbCapChart?.resize();
  mbStyleChart?.resize();
  if (chartInstance) {
    chartInstance.resize();
  }
  if (forecastChartInstance) {
    forecastChartInstance.resize();
  }
  for (const inst of compoundChartInstances.values()) {
    inst.resize();
  }
  for (const inst of statsAnalysisChartInstances.values()) {
    inst.resize();
  }
  for (const inst of sixDimChartInstances.values()) {
    inst.resize();
  }
  for (const inst of macroStrategyChartInstances.values()) {
    inst.resize();
  }
  if (bookMindmapInstance) {
    bookMindmapInstance.resize();
  }
}

let _dailyChartMeta = null;

function _computeVisibleMetrics(bars, expma, startIdx, endIdx) {
  const s = Math.max(0, startIdx);
  const e = Math.min(bars.length - 1, endIdx);
  let minVal = Infinity;
  let maxVal = -Infinity;
  let minIdx = s;
  let maxIdx = s;
  for (let i = s; i <= e; i++) {
    const [, , low, high] = bars[i].ohlc;
    if (low < minVal) {
      minVal = low;
      minIdx = i;
    }
    if (high > maxVal) {
      maxVal = high;
      maxIdx = i;
    }
  }
  if (expma) {
    for (const arr of Object.values(expma)) {
      for (let i = s; i <= e; i++) {
        const v = arr?.[i];
        if (typeof v === 'number' && Number.isFinite(v)) {
          if (v < minVal) minVal = v;
          if (v > maxVal) maxVal = v;
        }
      }
    }
  }
  if (!Number.isFinite(minVal) || !Number.isFinite(maxVal)) {
    minVal = 0;
    maxVal = 100;
  }
  const pad = (maxVal - minVal) * 0.08 || 10;
  const yMin = Math.floor((minVal - pad) * 10) / 10;
  const yMax = Math.ceil((maxVal + pad) * 10) / 10;
  const baseClose = bars[s]?.ohlc?.[1] || 1;
  const pctMin = ((yMin / baseClose) - 1) * 100;
  const pctMax = ((yMax / baseClose) - 1) * 100;

  return {
    startIdx: s,
    endIdx: e,
    yMin,
    yMax,
    pctMin,
    pctMax,
    highMark: { date: bars[maxIdx].date, value: bars[maxIdx].ohlc[3] },
    lowMark: { date: bars[minIdx].date, value: bars[minIdx].ohlc[2] },
  };
}

export function setDailyMarketZoomDays(days) {
  if (!dailyChart || !_dailyChartMeta?.dates?.length) return;
  const { dates } = _dailyChartMeta;
  const count = Math.min(dates.length, Math.max(10, Number(days) || 157));
  const startIdx = Math.max(0, dates.length - count);
  const endIdx = dates.length - 1;
  dailyChart.dispatchAction({
    type: 'dataZoom',
    startValue: dates[startIdx],
    endValue: dates[endIdx],
  });
}

export function renderDailyMarketChart(container, dailyOrBars, callbacks = {}) {
  const isObj = dailyOrBars && !Array.isArray(dailyOrBars);
  const bars = isObj ? dailyOrBars.bars : dailyOrBars;
  if (!bars?.length) {
    dailyChart?.dispose();
    dailyChart = null;
    _dailyChartMeta = null;
    return;
  }
  if (!dailyChart) dailyChart = window.echarts.init(container);

  const dates = bars.map((b) => b.date);
  const expma = isObj ? (dailyOrBars.expma || {}) : {};
  const expmaOrder = isObj && dailyOrBars.expmaOrder?.length ? dailyOrBars.expmaOrder : [10, 20, 30, 60, 250, 800, 200, 450];
  const expmaColors = isObj ? (dailyOrBars.expmaColors || {}) : {};
  const amoMa5 = isObj ? (dailyOrBars.amoMa5 || []) : [];
  const amoMa10 = isObj ? (dailyOrBars.amoMa10 || []) : [];
  const amoMa20 = isObj ? (dailyOrBars.amoMa20 || []) : [];

  const defaultDays = Math.min(dates.length, callbacks.defaultDays || 157);
  const initStart = Math.max(0, dates.length - defaultDays);
  const initEnd = dates.length - 1;
  _dailyChartMeta = { dates, bars, expma, callbacks };

  const vis = _computeVisibleMetrics(bars, expma, initStart, initEnd);
  const UP_COLOR = '#f85149';
  const DOWN_COLOR = '#22d3ee';

  const expmaSeries = expmaOrder
    .filter((p) => Array.isArray(expma[String(p)]))
    .map((p) => {
      const key = String(p);
      const color = expmaColors[key] || '#94a3b8';
      const isDashed = p === 200 || p === 450;
      return {
        name: `EXPMA${p}`,
        type: 'line',
        data: expma[key],
        xAxisIndex: 0,
        yAxisIndex: 0,
        showSymbol: false,
        smooth: false,
        lineStyle: { color, width: 1.15, opacity: 0.9, type: isDashed ? 'dashed' : 'solid' },
        itemStyle: { color },
        z: 4,
      };
    });

  const amoTrillion = bars.map((b) => ({
    value: b.val != null ? Number((b.val / 10000).toFixed(4)) : (b.volume != null ? Number(b.volume.toFixed(2)) : null),
    itemStyle: { color: b.ohlc[1] >= b.ohlc[0] ? UP_COLOR : DOWN_COLOR },
  }));
  const hasVal = bars.some((b) => b.val != null);
  const amoUnit = hasVal ? '万亿' : '亿股';
  const toTrillion = (arr) => arr.map((v) => (v == null ? null : Number((v / 10000).toFixed(4))));

  const option = {
    backgroundColor: '#0d1117',
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        lineStyle: { color: '#4b5563', width: 1, type: 'dashed' },
        crossStyle: { color: '#4b5563', width: 1, type: 'dashed' },
        label: { backgroundColor: '#1f2937', color: '#e5e7eb', fontSize: 10 },
      },
      backgroundColor: 'rgba(13, 17, 23, 0.94)',
      borderColor: '#30363d',
      textStyle: { color: '#e6edf3', fontSize: 11, fontFamily: '"DM Mono", monospace' },
      confine: true,
      formatter(params) {
        if (!Array.isArray(params) || !params.length) return '';
        const idx = params[0].dataIndex;
        const bar = bars[idx];
        if (!bar) return '';
        const [o, c, l, h] = bar.ohlc;
        const up = c >= o;
        const chgColor = (bar.change ?? (c - o)) >= 0 ? UP_COLOR : DOWN_COLOR;
        const lines = [
          `<div style="font-weight:700;margin-bottom:3px;color:#f8fafc">${bar.date}</div>`,
          `开盘: <b>${o.toFixed(2)}</b> &nbsp; 最高: <b style="color:${UP_COLOR}">${h.toFixed(2)}</b>`,
          `最低: <b style="color:${DOWN_COLOR}">${l.toFixed(2)}</b> &nbsp; 收盘: <b style="color:${up ? UP_COLOR : DOWN_COLOR}">${c.toFixed(2)}</b>`,
        ];
        if (bar.changePct != null) {
          const sign = bar.change >= 0 ? '+' : '';
          lines.push(`涨跌: <b style="color:${chgColor}">${sign}${Number(bar.change).toFixed(2)} (${sign}${Number(bar.changePct).toFixed(2)}%)</b>`);
        }
        if (bar.val != null) {
          lines.push(`成交额: <b>${(bar.val / 10000).toFixed(2)}万亿</b>`);
        }
        if (bar.volume != null) {
          lines.push(`成交量: <b>${bar.volume.toFixed(2)}亿股</b>`);
        }
        return lines.join('<br/>');
      },
    },
    axisPointer: { link: [{ xAxisIndex: [0, 1] }] },
    grid: [
      { left: 54, right: 54, top: 20, height: '60%' },
      { left: 54, right: 54, top: '69%', bottom: 44 },
    ],
    xAxis: [
      {
        type: 'category',
        data: dates,
        boundaryGap: true,
        axisLine: { lineStyle: { color: '#222936' } },
        axisTick: { show: false },
        axisLabel: { show: false },
        splitLine: { show: true, lineStyle: { color: '#161b22', type: 'dashed' } },
      },
      {
        type: 'category',
        gridIndex: 1,
        data: dates,
        boundaryGap: true,
        axisLine: { lineStyle: { color: '#222936' } },
        axisTick: { show: false },
        axisLabel: {
          color: '#7d8590',
          fontSize: 10,
          formatter: (v) => (v && v.length >= 10 ? v.slice(2).replace(/-/g, '/') : v),
        },
        splitLine: { show: false },
      },
    ],
    yAxis: [
      {
        type: 'value',
        position: 'left',
        min: vis.yMin,
        max: vis.yMax,
        splitNumber: 5,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: '#7d8590', fontSize: 10, formatter: (v) => Math.round(v) },
        splitLine: { lineStyle: { color: '#1b2230', type: 'dashed' } },
      },
      {
        type: 'value',
        gridIndex: 1,
        position: 'left',
        splitNumber: 2,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: '#7d8590', fontSize: 10, formatter: (v) => `${v}${amoUnit === '万亿' ? '' : ''}` },
        splitLine: { lineStyle: { color: '#1b2230', type: 'dashed' } },
      },
      {
        type: 'value',
        gridIndex: 0,
        position: 'right',
        min: vis.pctMin,
        max: vis.pctMax,
        splitNumber: 5,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: '#8b949e',
          fontSize: 10,
          formatter: (v) => `${v >= 0 ? '' : ''}${Math.round(v)}%`,
        },
        splitLine: { show: false },
      },
    ],
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: [0, 1],
        startValue: dates[initStart],
        endValue: dates[initEnd],
      },
      {
        type: 'slider',
        xAxisIndex: [0, 1],
        bottom: 6,
        height: 18,
        backgroundColor: '#131822',
        borderColor: '#222936',
        fillerColor: 'rgba(56, 139, 253, 0.22)',
        handleStyle: { color: '#388bfd', borderColor: '#388bfd' },
        textStyle: { color: '#8b949e', fontSize: 10 },
        dataBackground: {
          lineStyle: { color: '#30363d' },
          areaStyle: { color: '#1c2331' },
        },
      },
    ],
    series: [
      {
        name: '日K',
        type: 'candlestick',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: bars.map((b) => b.ohlc),
        itemStyle: {
          color: UP_COLOR,
          color0: DOWN_COLOR,
          borderColor: UP_COLOR,
          borderColor0: DOWN_COLOR,
        },
        markPoint: {
          symbol: 'circle',
          symbolSize: 5,
          data: [
            {
              name: '区间高点',
              coord: [vis.highMark.date, vis.highMark.value],
              value: vis.highMark.value.toFixed(2),
              itemStyle: { color: UP_COLOR },
              label: {
                show: true,
                position: 'top',
                distance: 3,
                color: UP_COLOR,
                fontSize: 10,
                fontWeight: 700,
                formatter: '{c}',
              },
            },
            {
              name: '区间低点',
              coord: [vis.lowMark.date, vis.lowMark.value],
              value: vis.lowMark.value.toFixed(2),
              itemStyle: { color: '#22c55e' },
              label: {
                show: true,
                position: 'bottom',
                distance: 3,
                color: '#22c55e',
                fontSize: 10,
                fontWeight: 700,
                formatter: '{c}',
              },
            },
          ],
        },
        z: 3,
      },
      ...expmaSeries,
      {
        name: `成交额(${amoUnit})`,
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 1,
        barMaxWidth: 7,
        data: amoTrillion,
        z: 2,
      },
      ...(hasVal
        ? [
            {
              name: 'MA(5)',
              type: 'line',
              xAxisIndex: 1,
              yAxisIndex: 1,
              showSymbol: false,
              data: toTrillion(amoMa5),
              lineStyle: { color: '#f8fafc', width: 1 },
              z: 4,
            },
            {
              name: 'MA(10)',
              type: 'line',
              xAxisIndex: 1,
              yAxisIndex: 1,
              showSymbol: false,
              data: toTrillion(amoMa10),
              lineStyle: { color: '#eab308', width: 1 },
              z: 4,
            },
            {
              name: 'MA(20)',
              type: 'line',
              xAxisIndex: 1,
              yAxisIndex: 1,
              showSymbol: false,
              data: toTrillion(amoMa20),
              lineStyle: { color: '#d946ef', width: 1 },
              z: 4,
            },
          ]
        : []),
    ],
  };

  dailyChart.setOption(option, true);

  // Wire hover & dataZoom listeners once
  dailyChart.off('updateAxisPointer');
  dailyChart.on('updateAxisPointer', (ev) => {
    const idx = ev?.axesInfo?.[0]?.value;
    if (typeof idx === 'number' && idx >= 0 && idx < bars.length) {
      callbacks.onHoverBar?.(idx);
    }
  });

  dailyChart.off('globalout');
  dailyChart.on('globalout', () => {
    callbacks.onLeaveChart?.();
  });

  dailyChart.off('dataZoom');
  dailyChart.on('dataZoom', () => {
    const opt = dailyChart.getOption();
    const dz = opt?.dataZoom?.[0];
    if (!dz) return;
    let sIdx = typeof dz.startValue === 'number' ? dz.startValue : dates.indexOf(dz.startValue);
    let eIdx = typeof dz.endValue === 'number' ? dz.endValue : dates.indexOf(dz.endValue);
    if (sIdx < 0 && typeof dz.start === 'number') sIdx = Math.round((dz.start / 100) * (dates.length - 1));
    if (eIdx < 0 && typeof dz.end === 'number') eIdx = Math.round((dz.end / 100) * (dates.length - 1));
    if (sIdx < 0) sIdx = 0;
    if (eIdx < 0 || eIdx >= dates.length) eIdx = dates.length - 1;
    const nextVis = _computeVisibleMetrics(bars, expma, sIdx, eIdx);
    dailyChart.setOption({
      yAxis: [
        { min: nextVis.yMin, max: nextVis.yMax },
        {},
        { min: nextVis.pctMin, max: nextVis.pctMax },
      ],
      series: [
        {
          name: '日K',
          markPoint: {
            data: [
              { name: '区间高点', coord: [nextVis.highMark.date, nextVis.highMark.value], value: nextVis.highMark.value.toFixed(2) },
              { name: '区间低点', coord: [nextVis.lowMark.date, nextVis.lowMark.value], value: nextVis.lowMark.value.toFixed(2) },
            ],
          },
        },
      ],
    });
    callbacks.onRangeChange?.(nextVis.startIdx, nextVis.endIdx);
  });

  callbacks.onRangeChange?.(initStart, initEnd);
  callbacks.onLeaveChart?.();
}

function buildLineVolumeOption(spec) {
  const series = (spec.series || []).map((s, idx) => {
    const item = {
      name: s.name,
      type: 'line',
      data: s.data,
      smooth: 0.15,
      showSymbol: false,
      lineStyle: {
        width: idx === 0 ? 2.2 : 1.5,
        type: s.dashed ? 'dashed' : 'solid',
        color: idx === 0 ? COLORS.moss : COLORS.sun,
      },
      itemStyle: { color: idx === 0 ? COLORS.moss : COLORS.sun },
      xAxisIndex: 0,
      yAxisIndex: 0,
    };
    if (idx === 0) {
      item.areaStyle = {
        color: new window.echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(23, 107, 85, 0.22)' },
          { offset: 1, color: 'rgba(23, 107, 85, 0.01)' },
        ]),
      };
      if (spec.markLineValue !== undefined && spec.markLineValue !== null) {
        item.markLine = {
          silent: true,
          symbol: 'none',
          lineStyle: { color: COLORS.up, type: 'dashed', width: 1.4 },
          label: { formatter: spec.markLineLabel || `${spec.markLineValue}`, color: COLORS.up, fontSize: 11, position: 'insideEndTop' },
          data: [{ yAxis: spec.markLineValue }],
        };
      }
    }
    return item;
  });

  const tradeMarkers = Array.isArray(spec.tradeMarkers) ? spec.tradeMarkers : [];
  if (tradeMarkers.length) {
    series.push({
      name: '建仓位置',
      type: 'scatter',
      xAxisIndex: 0,
      yAxisIndex: 0,
      z: 12,
      symbol: 'circle',
      symbolSize: 13,
      itemStyle: {
        color: '#dc2626',
        borderColor: '#ffffff',
        borderWidth: 2.5,
        shadowBlur: 10,
        shadowColor: 'rgba(220, 38, 38, 0.55)',
      },
      emphasis: {
        scale: 1.35,
      },
      label: {
        show: true,
        position: 'top',
        distance: 8,
        formatter: (params) => params.data?.trade?.shortLabel || '',
        color: '#991b1b',
        fontSize: 11,
        fontWeight: 600,
        backgroundColor: 'rgba(254, 242, 242, 0.94)',
        borderColor: 'rgba(220, 38, 38, 0.45)',
        borderWidth: 1,
        borderRadius: 4,
        padding: [2, 6],
      },
      data: tradeMarkers.map((m) => ({
        value: [m.xDate, m.price],
        trade: m,
      })),
    });
  }

  series.push({
    name: '成交活跃度',
    type: 'bar',
    data: spec.volumes || [],
    xAxisIndex: 1,
    yAxisIndex: 1,
    itemStyle: { color: 'rgba(23, 107, 85, 0.28)' },
    barMaxWidth: 10,
  });

  const tooltip = { trigger: 'axis', axisPointer: { type: 'cross' } };
  if (tradeMarkers.length) {
    tooltip.formatter = (params) => {
      if (!Array.isArray(params) || !params.length) return '';
      const axisDate = params[0].axisValueLabel || params[0].name || '';
      const lines = [`<div style="font-weight:600;margin-bottom:4px">${axisDate}</div>`];
      for (const p of params) {
        if (p.seriesName === '建仓位置' && p.data?.trade) {
          const t = p.data.trade;
          const sign = t.pnlPct >= 0 ? '+' : '';
          const pnlColor = t.pnlPct >= 0 ? '#dc2626' : '#059669';
          const brokerPart = t.broker ? ` · ${t.broker}` : '';
          lines.push(
            `<div style="margin-top:4px;padding:4px 6px;border-radius:4px;background:#fef2f2;border:1px solid #fecaca;color:#991b1b">` +
              `<b>● 建仓位置</b> (${t.tradeDate}${brokerPart})<br/>` +
              `买入价：<b>${t.ccySym}${Number(t.price).toFixed(2)}</b> × ${t.shares} 股<br/>` +
              `该笔浮盈亏：<b style="color:${pnlColor}">${sign}${Number(t.pnlPct).toFixed(2)}%</b>` +
            `</div>`,
          );
        } else if (p.value !== undefined && p.value !== null) {
          const val = Array.isArray(p.value) ? p.value[1] : p.value;
          lines.push(`${p.marker}${p.seriesName}: <b>${val}</b>`);
        }
      }
      return lines.join('<br/>');
    };
  }

  return {
    animationDuration: 300,
    tooltip,
    legend: { top: 0, left: 0, textStyle: { color: COLORS.muted, fontSize: 11 } },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 56, right: 32, top: 34, height: '54%' },
      { left: 56, right: 32, top: '72%', height: '14%' },
    ],
    xAxis: [
      { type: 'category', data: spec.dates, boundaryGap: false, axisLine: { lineStyle: { color: COLORS.line } }, axisLabel: { show: false } },
      { type: 'category', gridIndex: 1, data: spec.dates, boundaryGap: false, axisLine: { lineStyle: { color: COLORS.line } }, axisLabel: { color: COLORS.muted, fontSize: 10 } },
    ],
    yAxis: [
      { scale: true, splitLine: { lineStyle: { color: '#edf1eb' } }, axisLabel: { color: COLORS.muted, fontSize: 11 } },
      { gridIndex: 1, splitNumber: 2, splitLine: { show: false }, axisLabel: { show: false } },
    ],
    dataZoom: [
      { type: 'inside', xAxisIndex: [0, 1] },
      { type: 'slider', xAxisIndex: [0, 1], bottom: 2, height: 18, borderColor: COLORS.line, fillerColor: 'rgba(23,107,85,0.14)' },
    ],
    series,
  };
}

function buildDualAxisOption(spec) {
  return {
    animationDuration: 300,
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    legend: { top: 0, left: 0, textStyle: { color: COLORS.muted, fontSize: 11 } },
    grid: { left: 64, right: 56, top: 36, bottom: 48 },
    xAxis: {
      type: 'category',
      data: spec.dates,
      axisLine: { lineStyle: { color: COLORS.line } },
      axisLabel: { color: COLORS.muted, fontSize: 10 },
    },
    yAxis: [
      {
        type: 'value',
        scale: true,
        splitLine: { lineStyle: { color: '#edf1eb' } },
        axisLabel: { color: COLORS.muted, fontSize: 11 },
      },
      {
        type: 'value',
        splitLine: { show: false },
        axisLabel: { color: COLORS.muted, fontSize: 11 },
      },
    ],
    dataZoom: [
      { type: 'inside' },
      { type: 'slider', bottom: 4, height: 18, borderColor: COLORS.line, fillerColor: 'rgba(23,107,85,0.14)' },
    ],
    series: [
      {
        name: spec.barName,
        type: 'bar',
        yAxisIndex: 1,
        barMaxWidth: 10,
        data: (spec.barData || []).map((v) => ({
          value: v,
          itemStyle: { color: v >= 0 ? 'rgba(195, 70, 61, 0.55)' : 'rgba(23, 107, 85, 0.50)' },
        })),
      },
      {
        name: spec.lineName,
        type: 'line',
        yAxisIndex: 0,
        smooth: 0.15,
        showSymbol: false,
        lineStyle: { width: 2.3, color: COLORS.mossDark },
        itemStyle: { color: COLORS.mossDark },
        data: spec.lineData || [],
      },
    ],
  };
}

function buildMultiLineOption(spec) {
  const series = (spec.series || []).map((s, idx) => {
    const color = COLORS.palette[idx % COLORS.palette.length];
    const item = {
      name: s.name,
      type: 'line',
      data: s.data,
      smooth: 0.2,
      showSymbol: (spec.dates || []).length <= 24,
      symbolSize: 5,
      lineStyle: { width: 2.2, type: s.dashed ? 'dashed' : 'solid', color },
      itemStyle: { color },
    };
    if (idx === 0 && spec.markLineValue !== undefined && spec.markLineValue !== null) {
      item.markLine = {
        silent: true,
        symbol: 'none',
        lineStyle: { color: COLORS.up, type: 'dashed', width: 1.3 },
        label: { formatter: spec.markLineLabel || `${spec.markLineValue}`, color: COLORS.up, fontSize: 11, position: 'insideEndTop' },
        data: [{ yAxis: spec.markLineValue }],
      };
    }
    return item;
  });

  return {
    animationDuration: 300,
    tooltip: { trigger: 'axis' },
    legend: { top: 0, left: 0, textStyle: { color: COLORS.muted, fontSize: 11 } },
    grid: { left: 54, right: 24, top: 36, bottom: 44 },
    xAxis: {
      type: 'category',
      data: spec.dates,
      axisLine: { lineStyle: { color: COLORS.line } },
      axisLabel: { color: COLORS.muted, fontSize: 10 },
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: { lineStyle: { color: '#edf1eb' } },
      axisLabel: { color: COLORS.muted, fontSize: 11 },
    },
    dataZoom: [
      { type: 'inside' },
      { type: 'slider', bottom: 4, height: 18, borderColor: COLORS.line, fillerColor: 'rgba(23,107,85,0.14)' },
    ],
    series,
  };
}

function buildSectorBarOption(spec) {
  return {
    animationDuration: 300,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter(params) {
        const p = params[0];
        const idx = p.dataIndex;
        const flow = spec.flows?.[idx];
        const flowText = flow !== undefined ? `<br/>主力净流入：${flow >= 0 ? '+' : ''}${flow} 亿元` : '';
        return `${p.name}<br/>区间涨跌：${p.value >= 0 ? '+' : ''}${p.value}%${flowText}`;
      },
    },
    grid: { left: 50, right: 24, top: 24, bottom: 38 },
    xAxis: {
      type: 'category',
      data: spec.categories || [],
      axisLine: { lineStyle: { color: COLORS.line } },
      axisLabel: { color: COLORS.ink, fontSize: 11, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#edf1eb' } },
      axisLabel: { color: COLORS.muted, fontSize: 11, formatter: '{value}%' },
    },
    series: [
      {
        name: '区间涨跌幅',
        type: 'bar',
        barMaxWidth: 32,
        data: (spec.values || []).map((v) => ({
          value: v,
          itemStyle: {
            color: v >= 0 ? COLORS.up : COLORS.down,
            borderRadius: v >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3],
          },
        })),
        label: {
          show: true,
          position: 'top',
          fontSize: 10,
          color: COLORS.muted,
          formatter: ({ value }) => `${value >= 0 ? '+' : ''}${value}%`,
        },
      },
    ],
  };
}

function buildPieOption(spec) {
  return {
    animationDuration: 300,
    color: COLORS.palette,
    tooltip: {
      trigger: 'item',
      formatter: '{b}<br/>估值：¥{c} ({d}%)',
    },
    legend: {
      orient: 'vertical',
      right: 12,
      top: 'middle',
      textStyle: { color: COLORS.ink, fontSize: 12 },
    },
    series: [
      {
        name: spec.title || '分布',
        type: 'pie',
        radius: ['44%', '72%'],
        center: ['36%', '50%'],
        itemStyle: { borderColor: '#fffefa', borderWidth: 2 },
        label: { color: COLORS.ink, fontSize: 11, formatter: '{b}\n{d}%' },
        data: spec.slices || [],
      },
    ],
  };
}

function buildKlineExpmaChannelOption(spec, { useLogScale = true } = {}) {
  const markPoints = [];
  if (spec.maxPoint) {
    markPoints.push({
      name: '历史高点',
      coord: [spec.maxPoint.date, spec.maxPoint.value],
      value: `${spec.maxPoint.value.toFixed(2)}`,
      symbol: 'circle',
      symbolSize: 7,
      itemStyle: { color: COLORS.up },
      label: {
        show: true,
        position: 'top',
        distance: 4,
        backgroundColor: COLORS.up,
        color: '#fff',
        fontSize: 10,
        padding: [2, 5],
        borderRadius: 3,
        formatter: '{c}',
      },
    });
  }
  if (spec.minPoint) {
    markPoints.push({
      name: '历史低点',
      coord: [spec.minPoint.date, spec.minPoint.value],
      value: `${spec.minPoint.value.toFixed(2)}`,
      symbol: 'circle',
      symbolSize: 7,
      itemStyle: { color: COLORS.down },
      label: {
        show: true,
        position: 'bottom',
        distance: 4,
        backgroundColor: COLORS.down,
        color: '#fff',
        fontSize: 10,
        padding: [2, 5],
        borderRadius: 3,
        formatter: '{c}',
      },
    });
  }

  // Tightly fit Y-axis bounds so log-scale K-line & channel fill the full vertical height
  let yMin;
  let yMax;
  if (spec.ohlc?.length) {
    const lows = spec.ohlc.map((b) => b[2]).filter((v) => v > 0);
    const highs = spec.ohlc.map((b) => b[3]).filter((v) => v > 0);
    const chHighs = (spec.upperChannel || []).filter((v) => v > 0);
    const chLows = (spec.lowerChannel || []).filter((v) => v > 0);
    const minVal = Math.min(...lows, ...(chLows.length ? chLows : lows));
    const maxVal = Math.max(...highs, ...(chHighs.length ? chHighs : highs));
    yMin = Math.max(10, Math.floor((minVal * 0.86) / 50) * 50);
    yMax = Math.ceil((maxVal * 1.18) / 100) * 100;
  }

  const series = [
    {
      name: 'K线',
      type: 'candlestick',
      data: spec.ohlc || [],
      xAxisIndex: 0,
      yAxisIndex: 0,
      itemStyle: {
        color: COLORS.up,
        color0: COLORS.down,
        borderColor: COLORS.up,
        borderColor0: COLORS.down,
      },
      markPoint: { data: markPoints },
    },
    {
      name: '上升通道上轨',
      type: 'line',
      data: spec.upperChannel || [],
      xAxisIndex: 0,
      yAxisIndex: 0,
      showSymbol: false,
      lineStyle: { color: '#172321', width: 2, type: 'solid', opacity: 0.78 },
      itemStyle: { color: '#172321' },
      z: 6,
    },
    {
      name: '上升通道下轨',
      type: 'line',
      data: spec.lowerChannel || [],
      xAxisIndex: 0,
      yAxisIndex: 0,
      showSymbol: false,
      lineStyle: { color: '#172321', width: 2, type: 'solid', opacity: 0.78 },
      itemStyle: { color: '#172321' },
      z: 6,
    },
  ];

  for (const ema of spec.expma || []) {
    series.push({
      name: ema.name,
      type: 'line',
      data: ema.data,
      xAxisIndex: 0,
      yAxisIndex: 0,
      showSymbol: false,
      smooth: 0.1,
      lineStyle: { color: ema.color, width: 1.15, opacity: 0.88 },
      itemStyle: { color: ema.color },
    });
  }

  const showAmo = spec.showAmo !== false;

  if (showAmo) {
    const amoBars = (spec.amo || []).map((v, idx) => {
      const bar = spec.ohlc?.[idx];
      const isUp = bar ? bar[1] >= bar[0] : true;
      return {
        value: v,
        itemStyle: { color: isUp ? 'rgba(195, 70, 61, 0.58)' : 'rgba(23, 107, 85, 0.55)' },
      };
    });

    series.push(
      {
        name: 'AMO(亿元)',
        type: 'bar',
        data: amoBars,
        xAxisIndex: 1,
        yAxisIndex: 1,
        barMaxWidth: 6,
      },
      {
        name: 'AMO MA5',
        type: 'line',
        data: spec.amoMa5 || [],
        xAxisIndex: 1,
        yAxisIndex: 1,
        showSymbol: false,
        lineStyle: { color: '#d99a1e', width: 1 },
      },
      {
        name: 'AMO MA10',
        type: 'line',
        data: spec.amoMa10 || [],
        xAxisIndex: 1,
        yAxisIndex: 1,
        showSymbol: false,
        lineStyle: { color: '#35a7b8', width: 1 },
      },
      {
        name: 'AMO MA20',
        type: 'line',
        data: spec.amoMa20 || [],
        xAxisIndex: 1,
        yAxisIndex: 1,
        showSymbol: false,
        lineStyle: { color: '#a8559b', width: 1 },
      },
    );
  }

  const gridConfig = showAmo
    ? [
        { left: 56, right: 24, top: 18, height: '62%' },
        { left: 56, right: 24, top: '73%', height: '16%' },
      ]
    : [{ left: 56, right: 24, top: 18, bottom: 48 }];

  const xAxisConfig = showAmo
    ? [
        {
          type: 'category',
          data: spec.dates || [],
          boundaryGap: true,
          axisLine: { lineStyle: { color: COLORS.line } },
          axisLabel: { show: false },
        },
        {
          type: 'category',
          gridIndex: 1,
          data: spec.dates || [],
          boundaryGap: true,
          axisLine: { lineStyle: { color: COLORS.line } },
          axisLabel: { color: COLORS.muted, fontSize: 10 },
        },
      ]
    : [
        {
          type: 'category',
          data: spec.dates || [],
          boundaryGap: true,
          axisLine: { lineStyle: { color: COLORS.line } },
          axisLabel: { color: COLORS.muted, fontSize: 10 },
        },
      ];

  const yAxisConfig = showAmo
    ? [
        {
          type: useLogScale ? 'log' : 'value',
          scale: true,
          logBase: 10,
          min: yMin,
          max: yMax,
          splitLine: { lineStyle: { color: '#edf1eb' } },
          axisLabel: { color: COLORS.muted, fontSize: 10 },
        },
        {
          gridIndex: 1,
          splitNumber: 2,
          splitLine: { show: false },
          axisLabel: { show: false },
        },
      ]
    : [
        {
          type: useLogScale ? 'log' : 'value',
          scale: true,
          logBase: 10,
          min: yMin,
          max: yMax,
          splitLine: { lineStyle: { color: '#edf1eb' } },
          axisLabel: { color: COLORS.muted, fontSize: 10 },
        },
      ];

  const zoomIndexes = showAmo ? [0, 1] : [0];

  return {
    animationDuration: 280,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: 'rgba(255, 254, 250, 0.96)',
      borderColor: '#bcc9bd',
      textStyle: { color: COLORS.ink, fontSize: 11 },
      formatter(params) {
        if (!params || !params.length) return '';
        const dateLabel = params[0].axisValue;
        const lines = [`<strong>${dateLabel}</strong>`];
        for (const p of params) {
          if (p.seriesName === 'K线' && Array.isArray(p.value)) {
            const [, o, c, l, h] = p.value;
            lines.push(`开 ${o} · 高 ${h} · 低 ${l} · 收 <b>${c}</b>`);
          } else if (
            p.seriesName.startsWith('EXPMA') ||
            p.seriesName.startsWith('上升通道') ||
            p.seriesName === 'AMO(亿元)'
          ) {
            const val = typeof p.value === 'object' ? p.value?.value : p.value;
            if (val !== undefined && val !== null) {
              lines.push(`${p.marker}${p.seriesName}: ${Number(val).toLocaleString()}`);
            }
          }
        }
        return lines.join('<br/>');
      },
    },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: gridConfig,
    xAxis: xAxisConfig,
    yAxis: yAxisConfig,
    dataZoom: [
      { type: 'inside', xAxisIndex: zoomIndexes },
      {
        type: 'slider',
        xAxisIndex: zoomIndexes,
        bottom: 2,
        height: 18,
        borderColor: COLORS.line,
        fillerColor: 'rgba(23, 107, 85, 0.14)',
      },
    ],
    series,
  };
}

export function renderForecastChart(container, forecast) {
  if (!window.echarts || !container || !forecast) return;
  if (!forecastChartInstance || forecastChartInstance.getDom() !== container) {
    if (forecastChartInstance) forecastChartInstance.dispose();
    forecastChartInstance = window.echarts.init(container);
  }
  forecastChartInstance.setOption(
    {
      animationDuration: 260,
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: 8, right: 8, top: 24, bottom: 22, containLabel: false },
      xAxis: {
        type: 'category',
        data: forecast.years || [],
        axisLine: { lineStyle: { color: COLORS.line } },
        axisTick: { show: false },
        axisLabel: { color: COLORS.muted, fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        show: false,
      },
      series: [
        {
          name: forecast.metric || '归母净利润',
          type: 'bar',
          barMaxWidth: 24,
          data: (forecast.values || []).map((val, idx) => ({
            value: val,
            itemStyle: {
              color: forecast.isEstimate?.[idx] ? '#3aa59b' : '#2980b9',
              borderRadius: [3, 3, 0, 0],
            },
          })),
          label: {
            show: true,
            position: 'top',
            fontSize: 10,
            color: COLORS.ink,
          },
        },
      ],
    },
    true,
  );
}

export function renderCompoundGrowthChart(container, spec) {
  if (!window.echarts || !container || !spec || !spec.dates?.length) return;
  const key = container.id || container;
  let inst = compoundChartInstances.get(key);
  if (!inst || inst.getDom() !== container) {
    if (inst) inst.dispose();
    inst = window.echarts.init(container);
    compoundChartInstances.set(key, inst);
  }

  const dates = spec.dates;
  const total = dates.length;
  const baseMs = Date.parse(`${spec.baseDate}T00:00:00Z`);
  const baseVal = Number(spec.baseValue) || 1000;
  const yMin = spec.yMin ?? 0;
  const yMax = spec.yMax ?? 10000;
  const yInterval = spec.yInterval ?? 1000;
  // Show ~42 evenly spaced vertical date ticks like the reference chart
  const tickStep = Math.max(1, Math.floor(total / 42));

  const series = [
    {
      name: spec.indexName || '中证全指全收益',
      type: 'line',
      data: spec.indexData || [],
      showSymbol: false,
      smooth: false,
      clip: true,
      lineStyle: { color: '#b91c1c', width: 1.75 },
      itemStyle: { color: '#b91c1c' },
      z: 5,
    },
    ...(spec.curves || []).map((c) => ({
      name: c.name,
      type: 'line',
      data: c.data || [],
      showSymbol: false,
      smooth: false,
      clip: true,
      lineStyle: { color: c.color, width: 2.6 },
      itemStyle: { color: c.color },
      z: 4,
    })),
  ];

  inst.setOption(
    {
      animationDuration: 300,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', lineStyle: { color: '#94a3b8', width: 1 } },
        backgroundColor: 'rgba(255, 254, 250, 0.97)',
        borderColor: '#bcc9bd',
        textStyle: { color: COLORS.ink, fontSize: 12 },
        formatter(params) {
          if (!params || !params.length) return '';
          const dt = params[0].axisValue;
          const dtMs = Date.parse(`${dt}T00:00:00Z`);
          const years = Math.max(0, (dtMs - baseMs) / (86400000 * 365.25));
          const idxPoint = params.find((p) => p.seriesName === (spec.indexName || '中证全指全收益'));
          let cagrText = '';
          if (idxPoint && years >= 0.25 && Number(idxPoint.value) > 0) {
            const cagr = ((Number(idxPoint.value) / baseVal) ** (1 / years) - 1) * 100;
            cagrText = ` · 起点至今实际年化 <b>${cagr >= 0 ? '+' : ''}${cagr.toFixed(2)}%</b>`;
          }
          const lines = [`<strong>${dt}</strong>${cagrText}`];
          for (const p of params) {
            const val = Number(p.value);
            if (!Number.isNaN(val)) {
              lines.push(`${p.marker}${p.seriesName}: <b>${val.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b>`);
            }
          }
          return lines.join('<br/>');
        },
      },
      legend: {
        bottom: 6,
        left: 'center',
        icon: 'rect',
        itemWidth: 22,
        itemHeight: 3,
        itemGap: 20,
        textStyle: { color: COLORS.ink, fontSize: 12 },
      },
      grid: {
        left: yMax >= 10000 ? 60 : 56,
        right: 22,
        top: 18,
        bottom: 108,
      },
      xAxis: {
        type: 'category',
        data: dates,
        boundaryGap: false,
        axisLine: { lineStyle: { color: '#cbd5e1' } },
        axisTick: { show: false },
        axisLabel: {
          color: '#334155',
          fontSize: 10,
          rotate: 90,
          margin: 8,
          interval(index) {
            return index === 0 || index === total - 1 || index % tickStep === 0;
          },
        },
      },
      yAxis: {
        type: 'value',
        min: yMin,
        max: yMax,
        interval: yInterval,
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: '#e5e7eb' } },
        axisLabel: {
          color: '#334155',
          fontSize: 11,
          formatter: (v) => String(v),
        },
      },
      series,
    },
    true,
  );
}

export function renderStatsAnalysisChart(container, opts) {
  if (!window.echarts || !container || !opts || !opts.dates?.length) return;
  const key = container.id || container;
  let inst = statsAnalysisChartInstances.get(key);
  if (!inst || inst.getDom() !== container) {
    if (inst) inst.dispose();
    inst = window.echarts.init(container);
    statsAnalysisChartInstances.set(key, inst);
  }

  const { dates, values, closes, metricLabel, higherIsRisk = true, mode, stats, maValues, maPeriod } = opts;
  const isPctMode = mode === 'percentile';
  const isStdMode = mode === 'std';

  const leftValues = isPctMode ? opts.percentiles : values;
  const leftName = isPctMode ? `${metricLabel}分位点(%)` : metricLabel;

  const validLeft = leftValues.filter((v) => typeof v === 'number' && !Number.isNaN(v));
  const minL = Math.min(...validLeft);
  const maxL = Math.max(...validLeft);
  const padL = (maxL - minL) * 0.12 || 0.2;
  const yMinL = isPctMode ? 0 : Number((minL >= 0 ? Math.max(0, minL - padL) : minL - padL).toFixed(2));
  const yMaxL = isPctMode ? 100 : Number((maxL + padL).toFixed(2));

  const validC = closes.filter((v) => typeof v === 'number' && !Number.isNaN(v));
  const minC = Math.min(...validC);
  const maxC = Math.max(...validC);
  const padC = (maxC - minC) * 0.08 || 100;
  const yMinC = Math.floor((minC - padC) / 10) * 10;
  const yMaxC = Math.ceil((maxC + padC) / 10) * 10;

  const highColor = higherIsRisk ? '#dc2626' : '#16a34a';
  const lowColor = higherIsRisk ? '#16a34a' : '#dc2626';

  const markLines = [];
  if (isPctMode) {
    markLines.push(
      { yAxis: 80, name: '80%分位', lineStyle: { color: highColor, type: 'dashed', width: 1.4 } },
      { yAxis: 50, name: '中位数', lineStyle: { color: '#94a3b8', type: 'dashed', width: 1.4 } },
      { yAxis: 20, name: '20%分位', lineStyle: { color: lowColor, type: 'dashed', width: 1.4 } },
    );
  } else if (isStdMode) {
    markLines.push(
      { yAxis: stats.stdPlus, name: '标准差(+1)', lineStyle: { color: highColor, type: 'dashed', width: 1.5 } },
      { yAxis: stats.mean, name: '平均值', lineStyle: { color: '#94a3b8', type: 'dashed', width: 1.5 } },
      { yAxis: stats.stdMinus, name: '标准差(-1)', lineStyle: { color: lowColor, type: 'dashed', width: 1.5 } },
    );
  } else {
    markLines.push(
      { yAxis: stats.danger, name: '危险值', lineStyle: { color: '#dc2626', type: 'dashed', width: 1.5 } },
      { yAxis: stats.median, name: '中位数', lineStyle: { color: '#94a3b8', type: 'dashed', width: 1.5 } },
      { yAxis: stats.opportunity, name: '机会值', lineStyle: { color: '#16a34a', type: 'dashed', width: 1.5 } },
    );
  }

  const series = [
    {
      name: leftName,
      type: 'line',
      yAxisIndex: 0,
      data: leftValues,
      showSymbol: false,
      smooth: false,
      lineStyle: { color: '#58b9c6', width: 1.1 },
      itemStyle: { color: '#58b9c6' },
      areaStyle: {
        color: 'rgba(92, 198, 208, 0.56)',
        origin: 'start',
      },
      markLine: {
        silent: true,
        symbol: ['none', 'none'],
        label: { show: false },
        data: markLines,
      },
      z: 2,
    },
    {
      name: '指数点位',
      type: 'line',
      yAxisIndex: 1,
      data: closes,
      showSymbol: false,
      smooth: false,
      lineStyle: { color: '#2563a6', width: 1.35 },
      itemStyle: { color: '#2563a6' },
      z: 4,
    },
  ];

  // Add dummy legend items so red/gray/green dashed lines appear cleanly in legend like Wind
  if (isStdMode) {
    series.push(
      { name: '标准差(+1)', type: 'line', data: [], lineStyle: { color: highColor, type: 'dashed', width: 1.5 }, itemStyle: { color: highColor } },
      { name: '平均值', type: 'line', data: [], lineStyle: { color: '#94a3b8', type: 'dashed', width: 1.5 }, itemStyle: { color: '#94a3b8' } },
      { name: '标准差(-1)', type: 'line', data: [], lineStyle: { color: lowColor, type: 'dashed', width: 1.5 }, itemStyle: { color: lowColor } },
    );
  } else if (!isPctMode) {
    series.push(
      { name: '危险值', type: 'line', data: [], lineStyle: { color: '#dc2626', type: 'dashed', width: 1.5 }, itemStyle: { color: '#dc2626' } },
      { name: '中位数', type: 'line', data: [], lineStyle: { color: '#94a3b8', type: 'dashed', width: 1.5 }, itemStyle: { color: '#94a3b8' } },
      { name: '机会值', type: 'line', data: [], lineStyle: { color: '#16a34a', type: 'dashed', width: 1.5 }, itemStyle: { color: '#16a34a' } },
    );
  }

  if (maPeriod > 0 && maValues?.length && !isPctMode) {
    series.push({
      name: `MA${maPeriod}`,
      type: 'line',
      yAxisIndex: 0,
      data: maValues,
      showSymbol: false,
      lineStyle: { color: '#f59e0b', width: 1.5 },
      itemStyle: { color: '#f59e0b' },
      z: 5,
    });
  }

  inst.setOption(
    {
      animation: false,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', lineStyle: { color: '#94a3b8', width: 1 } },
        backgroundColor: 'rgba(255, 254, 250, 0.97)',
        borderColor: '#bcc9bd',
        textStyle: { color: COLORS.ink, fontSize: 12 },
        formatter(params) {
          if (!params || !params.length) return '';
          const dt = params[0].axisValue;
          const lines = [`<strong>${dt}</strong>`];
          for (const p of params) {
            if (p.value === undefined || p.value === null || p.value === '') continue;
            const num = Number(p.value);
            if (!Number.isNaN(num)) {
              const suffix = isPctMode && p.seriesName === leftName ? '%' : '';
              lines.push(`${p.marker}${p.seriesName}: <b>${num.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}${suffix}</b>`);
            }
          }
          return lines.join('<br/>');
        },
      },
      legend: {
        bottom: 4,
        left: 'center',
        itemGap: 16,
        textStyle: { color: '#475569', fontSize: 11 },
      },
      grid: {
        left: 44,
        right: 54,
        top: 14,
        bottom: 52,
      },
      xAxis: {
        type: 'category',
        data: dates,
        boundaryGap: false,
        axisLine: { lineStyle: { color: '#cbd5e1' } },
        axisTick: { show: false },
        axisLabel: {
          color: '#64748b',
          fontSize: 10,
          formatter: (v) => (v && v.length >= 10 ? v.slice(2) : v),
        },
      },
      yAxis: [
        {
          type: 'value',
          min: yMinL,
          max: yMaxL,
          splitNumber: 4,
          axisLine: { show: false },
          axisTick: { show: false },
          splitLine: { lineStyle: { color: '#edf2f7' } },
          axisLabel: {
            color: '#64748b',
            fontSize: 10,
            formatter: (v) => (isPctMode ? `${v}%` : Number(v).toFixed(2).replace(/\.00$/, '')),
          },
        },
        {
          type: 'value',
          position: 'right',
          min: yMinC,
          max: yMaxC,
          splitNumber: 4,
          axisLine: { show: false },
          axisTick: { show: false },
          splitLine: { show: false },
          axisLabel: {
            color: '#64748b',
            fontSize: 10,
            formatter: (v) => Math.round(v).toLocaleString(),
          },
        },
      ],
      series,
    },
    true,
  );
}

export function renderChart(container, chartSpec, options = {}) {
  const chart = ensureInstance(container);
  let option;
  switch (chartSpec?.type) {
    case 'kline-expma-channel':
      option = buildKlineExpmaChannelOption(chartSpec, options);
      break;
    case 'line-volume':
      option = buildLineVolumeOption(chartSpec);
      break;
    case 'dual-axis':
      option = buildDualAxisOption(chartSpec);
      break;
    case 'multi-line':
      option = buildMultiLineOption(chartSpec);
      break;
    case 'sector-bar':
      option = buildSectorBarOption(chartSpec);
      break;
    case 'pie':
      option = buildPieOption(chartSpec);
      break;
    default:
      option = { title: { text: '暂无可视化数据', left: 'center', top: 'center' } };
  }
  chart.setOption(option, true);
}

export function renderSixDimRadarChart(container, conclusion) {
  const inst = ensureSixDimInstance(container);
  if (!inst || !conclusion?.radarAxes?.length) return;

  const axes = conclusion.radarAxes;
  const values = axes.map((a) => Number(a.score));

  inst.setOption(
    {
      animation: false,
      tooltip: {
        trigger: 'item',
        backgroundColor: 'rgba(255,255,255,0.96)',
        borderColor: '#cbd5e1',
        textStyle: { color: '#1f2421', fontSize: 12 },
        formatter() {
          return axes
            .map(
              (a) =>
                `<b>${a.name}</b>：${a.status.replace(/\n/g, ' · ')} <span style="color:#64748b">(${a.score}/100)</span>`,
            )
            .join('<br/>');
        },
      },
      radar: {
        shape: 'polygon',
        startAngle: 120,
        radius: '62%',
        center: ['50%', '50%'],
        splitNumber: 4,
        axisNameGap: 14,
        indicator: axes.map((a) => ({
          name: `${a.name}|||${a.status}`,
          max: 100,
        })),
        axisName: {
          formatter(raw) {
            const [title, status] = String(raw || '').split('|||');
            return `{tag|${title}}\n{box|${status || ''}}`;
          },
          rich: {
            tag: {
              backgroundColor: '#e07228',
              color: '#ffffff',
              fontWeight: 700,
              fontSize: 12,
              padding: [3, 8],
              borderRadius: 3,
              align: 'center',
            },
            box: {
              backgroundColor: '#ffffff',
              color: '#1e293b',
              borderColor: '#5b84b1',
              borderWidth: 1,
              fontSize: 11,
              lineHeight: 15,
              padding: [4, 7],
              borderRadius: 3,
              align: 'center',
            },
          },
        },
        splitArea: {
          areaStyle: {
            color: ['#c8def2', '#bad5ee', '#accce9', '#9ec3e5'],
          },
        },
        splitLine: {
          lineStyle: { color: 'rgba(255,255,255,0.55)', width: 1 },
        },
        axisLine: {
          lineStyle: { color: '#d49464', width: 1.2 },
        },
      },
      series: [
        {
          type: 'radar',
          symbol: 'circle',
          symbolSize: 10,
          itemStyle: {
            color: '#3b6dc9',
            borderColor: '#1d428a',
            borderWidth: 1.5,
          },
          lineStyle: {
            color: '#2c5bb8',
            width: 2.2,
          },
          areaStyle: {
            color: 'rgba(44, 91, 184, 0.16)',
          },
          data: [{ value: values, name: '六维实时评估' }],
        },
      ],
    },
    true,
  );
}

export function renderSixDimBondChart(container, data, tenor = 'y10') {
  const inst = ensureSixDimInstance(container);
  if (!inst || !data?.dates?.length) return;

  const is10Y = tenor !== 'y2';
  const vals = is10Y ? data.y10 : data.y2;
  const label = is10Y ? '中国:国债收益率:10年 (%)' : '中国:国债收益率:2年 (%)';
  const valid = vals.filter((v) => typeof v === 'number' && !Number.isNaN(v));
  const minV = valid.length ? Math.min(...valid) : 1.0;
  const maxV = valid.length ? Math.max(...valid) : 2.5;
  const pad = Math.max(0.03, (maxV - minV) * 0.15);

  inst.setOption(
    {
      animation: false,
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(255,255,255,0.96)',
        borderColor: '#cbd5e1',
        textStyle: { color: '#1f2421', fontSize: 12 },
        valueFormatter: (v) => (v == null ? '--' : `${Number(v).toFixed(4)}%`),
      },
      grid: { left: 48, right: 20, top: 16, bottom: 32 },
      xAxis: {
        type: 'category',
        data: data.dates,
        boundaryGap: false,
        axisLine: { lineStyle: { color: '#cbd5e1' } },
        axisLabel: { color: '#64748b', fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        min: Number((minV - pad).toFixed(2)),
        max: Number((maxV + pad).toFixed(2)),
        splitNumber: 4,
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: '#edf2f7', type: 'dashed' } },
        axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${Number(v).toFixed(2)}%` },
      },
      series: [
        {
          name: label,
          type: 'line',
          data: vals,
          showSymbol: false,
          smooth: false,
          lineStyle: { color: '#1778a1', width: 1.9 },
          itemStyle: { color: '#1778a1' },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(23, 120, 161, 0.22)' },
                { offset: 1, color: 'rgba(23, 120, 161, 0.02)' },
              ],
            },
          },
        },
      ],
    },
    true,
  );
}

export function renderSixDimEconomyChart(container, data, mode = 'pmi') {
  const inst = ensureSixDimInstance(container);
  if (!inst || !data?.dates?.length) return;

  if (mode === 'price') {
    inst.setOption(
      {
        animation: false,
        tooltip: {
          trigger: 'axis',
          backgroundColor: 'rgba(255,255,255,0.96)',
          borderColor: '#cbd5e1',
          textStyle: { color: '#1f2421', fontSize: 12 },
        },
        legend: { bottom: 2, left: 'center', textStyle: { color: '#475569', fontSize: 11 } },
        grid: { left: 48, right: 48, top: 30, bottom: 44 },
        xAxis: {
          type: 'category',
          data: data.dates,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        yAxis: [
          {
            type: 'value',
            name: '同比 (%)',
            nameTextStyle: { color: '#64748b', fontSize: 10 },
            splitLine: { lineStyle: { color: '#edf2f7' } },
            axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${v}%` },
          },
          {
            type: 'value',
            name: '非制造业PMI',
            position: 'right',
            min: 44,
            max: 60,
            nameTextStyle: { color: '#64748b', fontSize: 10 },
            splitLine: { show: false },
            axisLabel: { color: '#64748b', fontSize: 10 },
          },
        ],
        series: [
          {
            name: 'PPI 同比 (%)',
            type: 'line',
            yAxisIndex: 0,
            data: data.ppi,
            symbol: 'circle',
            symbolSize: 4,
            lineStyle: { color: '#c3463d', width: 2 },
            itemStyle: { color: '#c3463d' },
            markLine: {
              silent: true,
              symbol: 'none',
              lineStyle: { color: '#94a3b8', type: 'dashed', width: 1 },
              data: [{ yAxis: 0 }],
            },
          },
          {
            name: 'CPI 同比 (%)',
            type: 'line',
            yAxisIndex: 0,
            data: data.cpi,
            symbol: 'none',
            lineStyle: { color: '#176b55', width: 1.8 },
            itemStyle: { color: '#176b55' },
          },
          {
            name: '非制造业 PMI (右轴)',
            type: 'line',
            yAxisIndex: 1,
            data: data.nonMfg,
            symbol: 'none',
            lineStyle: { color: '#c69a53', width: 1.8, type: 'dashed' },
            itemStyle: { color: '#c69a53' },
          },
        ],
      },
      true,
    );
    return;
  }

  // Default: Dual-axis CSIndex 000985 (left) + NBS Manufacturing PMI (right)
  const validIdx = (data.indexClose || []).filter((v) => typeof v === 'number');
  const minIdx = validIdx.length ? Math.floor((Math.min(...validIdx) * 0.92) / 100) * 100 : 3000;
  const maxIdx = validIdx.length ? Math.ceil((Math.max(...validIdx) * 1.05) / 100) * 100 : 7000;

  inst.setOption(
    {
      animation: false,
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(255,255,255,0.96)',
        borderColor: '#cbd5e1',
        textStyle: { color: '#1f2421', fontSize: 12 },
      },
      legend: { bottom: 2, left: 'center', textStyle: { color: '#475569', fontSize: 11 } },
      grid: { left: 52, right: 48, top: 30, bottom: 44 },
      xAxis: {
        type: 'category',
        data: data.dates,
        axisLine: { lineStyle: { color: '#cbd5e1' } },
        axisLabel: { color: '#64748b', fontSize: 10 },
      },
      yAxis: [
        {
          type: 'value',
          name: '中证全指',
          min: minIdx,
          max: maxIdx,
          nameTextStyle: { color: '#2b3362', fontSize: 10 },
          splitLine: { lineStyle: { color: '#edf2f7' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        {
          type: 'value',
          name: '制造业PMI',
          position: 'right',
          min: 46,
          max: 54,
          nameTextStyle: { color: '#b5893e', fontSize: 10 },
          splitLine: { show: false },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
      ],
      series: [
        {
          name: '收盘价：中证全指 (000985)',
          type: 'line',
          yAxisIndex: 0,
          data: data.indexClose,
          showSymbol: false,
          lineStyle: { color: '#2b3362', width: 2.1 },
          itemStyle: { color: '#2b3362' },
        },
        {
          name: '制造业 PMI（右轴）',
          type: 'line',
          yAxisIndex: 1,
          data: data.pmi,
          symbol: 'circle',
          symbolSize: 5,
          lineStyle: { color: '#c49a5c', width: 2 },
          itemStyle: { color: '#c49a5c' },
          markLine: {
            silent: true,
            symbol: 'none',
            label: { formatter: '荣枯线 50', position: 'insideEndTop', color: '#94a3b8', fontSize: 10 },
            lineStyle: { color: '#94a3b8', type: 'dashed', width: 1.2 },
            data: [{ yAxis: 50 }],
          },
        },
      ],
    },
    true,
  );
}

export function renderSixDimMarginBalChart(container, data) {
  const inst = ensureSixDimInstance(container);
  if (!inst || !data?.dates?.length) return;

  const valid = data.rzye.filter((v) => typeof v === 'number');
  const minV = valid.length ? Math.min(...valid) : 1.5;
  const maxV = valid.length ? Math.max(...valid) : 3.0;
  const pad = Math.max(0.05, (maxV - minV) * 0.12);

  inst.setOption(
    {
      animation: false,
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(255,255,255,0.96)',
        borderColor: '#cbd5e1',
        textStyle: { color: '#1f2421', fontSize: 12 },
        valueFormatter: (v) => (v == null ? '--' : `${Number(v).toFixed(2)} 万亿元`),
      },
      grid: { left: 52, right: 20, top: 14, bottom: 28 },
      xAxis: {
        type: 'category',
        data: data.dates,
        boundaryGap: false,
        axisLine: { lineStyle: { color: '#cbd5e1' } },
        axisLabel: { color: '#64748b', fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        min: Number((minV - pad).toFixed(2)),
        max: Number((maxV + pad).toFixed(2)),
        splitNumber: 4,
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: '#edf2f7', type: 'dashed' } },
        axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${Number(v).toFixed(2)}万` },
      },
      series: [
        {
          name: '中国：融资余额（万亿元）',
          type: 'line',
          data: data.rzye,
          showSymbol: false,
          lineStyle: { color: '#1778a1', width: 1.9 },
          itemStyle: { color: '#1778a1' },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(23, 120, 161, 0.22)' },
                { offset: 1, color: 'rgba(23, 120, 161, 0.02)' },
              ],
            },
          },
        },
      ],
    },
    true,
  );
}

export function renderSixDimMarginNetChart(container, data) {
  const inst = ensureSixDimInstance(container);
  if (!inst || !data?.dates?.length) return;

  inst.setOption(
    {
      animation: false,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: 'rgba(255,255,255,0.96)',
        borderColor: '#cbd5e1',
        textStyle: { color: '#1f2421', fontSize: 12 },
        valueFormatter: (v) => (v == null ? '--' : `${Number(v) >= 0 ? '+' : ''}${Number(v).toFixed(2)} 亿元`),
      },
      grid: { left: 52, right: 20, top: 14, bottom: 32 },
      xAxis: {
        type: 'category',
        data: data.dates,
        axisLine: { lineStyle: { color: '#cbd5e1' } },
        axisLabel: { color: '#64748b', fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        splitNumber: 4,
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: '#edf2f7' } },
        axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${v}亿` },
      },
      series: [
        {
          name: '日度融资净买入额（亿元）',
          type: 'bar',
          data: data.rzjme.map((v) => ({
            value: v,
            itemStyle: { color: v >= 0 ? '#1d7aa5' : '#176b55' },
          })),
          barMaxWidth: 6,
        },
      ],
    },
    true,
  );
}

export function renderSixDimTechnicalChart(container, data) {
  const inst = ensureSixDimInstance(container);
  if (!inst || !data?.dates?.length) return;

  inst.setOption(
    {
      animation: false,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        backgroundColor: 'rgba(255,255,255,0.96)',
        borderColor: '#cbd5e1',
        textStyle: { color: '#1f2421', fontSize: 12 },
      },
      legend: {
        top: 2,
        left: 'center',
        itemGap: 14,
        textStyle: { color: '#475569', fontSize: 11 },
      },
      grid: [
        { left: 54, right: 20, top: 34, height: '62%' },
        { left: 54, right: 20, top: '76%', height: '16%' },
      ],
      xAxis: [
        {
          type: 'category',
          data: data.dates,
          gridIndex: 0,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { show: false },
        },
        {
          type: 'category',
          data: data.dates,
          gridIndex: 1,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
      ],
      yAxis: [
        {
          type: 'value',
          scale: true,
          gridIndex: 0,
          splitLine: { lineStyle: { color: '#edf2f7' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        {
          type: 'value',
          scale: true,
          gridIndex: 1,
          splitNumber: 2,
          splitLine: { show: false },
          axisLabel: { color: '#64748b', fontSize: 9, formatter: (v) => `${Math.round(v)}亿` },
        },
      ],
      series: [
        {
          name: '中证全指日K',
          type: 'candlestick',
          xAxisIndex: 0,
          yAxisIndex: 0,
          data: data.ohlc,
          itemStyle: {
            color: '#c3463d',
            color0: '#176b55',
            borderColor: '#c3463d',
            borderColor0: '#176b55',
          },
        },
        {
          name: 'MA5',
          type: 'line',
          xAxisIndex: 0,
          yAxisIndex: 0,
          data: data.ma5,
          showSymbol: false,
          lineStyle: { color: '#64748b', width: 1.2 },
        },
        {
          name: 'MA10',
          type: 'line',
          xAxisIndex: 0,
          yAxisIndex: 0,
          data: data.ma10,
          showSymbol: false,
          lineStyle: { color: '#d97706', width: 2.1 },
        },
        {
          name: 'MA20',
          type: 'line',
          xAxisIndex: 0,
          yAxisIndex: 0,
          data: data.ma20,
          showSymbol: false,
          lineStyle: { color: '#2563eb', width: 1.5 },
        },
        {
          name: 'MA60',
          type: 'line',
          xAxisIndex: 0,
          yAxisIndex: 0,
          data: data.ma60,
          showSymbol: false,
          lineStyle: { color: '#7c3aed', width: 1.5 },
        },
        {
          name: '成交额(亿)',
          type: 'bar',
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: data.values.map((v, i) => ({
            value: v,
            itemStyle: {
              color: data.ohlc[i][1] >= data.ohlc[i][0] ? 'rgba(195,70,61,0.55)' : 'rgba(23,107,85,0.55)',
            },
          })),
        },
      ],
    },
    true,
  );
}

export function renderBookMindmapChart(container, mindmapTree, options = {}) {
  if (!window.echarts || !container || !mindmapTree) return;
  if (!bookMindmapInstance || bookMindmapInstance.getDom() !== container) {
    if (bookMindmapInstance) bookMindmapInstance.dispose();
    bookMindmapInstance = window.echarts.init(container);
  }

  const branchPalette = ['#176b55', '#2b6cb0', '#b7791f', '#9b2c2c', '#6b46c1', '#0f766e', '#c05621'];

  function styleNode(node, depth = 0, branchIdx = 0) {
    const out = { name: node.name };
    const color = branchPalette[branchIdx % branchPalette.length];
    if (depth === 0) {
      out.itemStyle = { color: '#176b55', borderColor: '#104536', borderWidth: 2 };
      out.label = {
        backgroundColor: '#176b55',
        color: '#ffffff',
        fontWeight: 700,
        fontSize: 13,
        padding: [6, 12],
        borderRadius: 6,
        position: 'left',
        align: 'right',
        distance: 10,
      };
    } else if (depth === 1) {
      out.itemStyle = { color, borderColor: color, borderWidth: 1.5 };
      out.lineStyle = { color, width: 1.8, curveness: 0.48 };
      out.label = {
        backgroundColor: '#f4f8f5',
        borderColor: color,
        borderWidth: 1,
        color: '#172321',
        fontWeight: 700,
        fontSize: 12,
        padding: [4, 9],
        borderRadius: 5,
        position: node.children?.length ? 'left' : 'right',
        align: node.children?.length ? 'right' : 'left',
        distance: 8,
      };
    } else {
      out.itemStyle = { color: '#ffffff', borderColor: color, borderWidth: 1.4 };
      out.lineStyle = { color, width: 1.2, curveness: 0.5, opacity: 0.72 };
      out.label = {
        color: '#2c3834',
        fontSize: 12,
        lineHeight: 16,
        position: 'right',
        align: 'left',
        distance: 8,
      };
    }
    if (Array.isArray(node.children) && node.children.length) {
      out.children = node.children.map((ch, idx) => styleNode(ch, depth + 1, depth === 0 ? idx : branchIdx));
    }
    return out;
  }

  const styledRoot = styleNode(mindmapTree, 0, 0);
  const initialTreeDepth = options.initialTreeDepth ?? 3;

  bookMindmapInstance.setOption(
    {
      animationDuration: 260,
      animationDurationUpdate: 320,
      tooltip: {
        trigger: 'item',
        triggerOn: 'mousemove',
        backgroundColor: 'rgba(255,255,255,0.96)',
        borderColor: '#cbd5e1',
        textStyle: { color: '#172321', fontSize: 12 },
        formatter: (p) => `<b>${p.name}</b>`,
      },
      series: [
        {
          type: 'tree',
          data: [styledRoot],
          layout: 'orthogonal',
          orient: 'LR',
          roam: true,
          top: '6%',
          left: '16%',
          bottom: '6%',
          right: '26%',
          symbol: 'circle',
          symbolSize: 8,
          edgeShape: 'curve',
          expandAndCollapse: true,
          initialTreeDepth,
          leaves: {
            label: {
              position: 'right',
              verticalAlign: 'middle',
              align: 'left',
            },
          },
          emphasis: {
            focus: 'descendant',
          },
        },
      ],
    },
    true,
  );
}

function ensureMacroStrategyInstance(container) {
  if (!window.echarts || !container) return null;
  const key = container.id || container.dataset.chartKey || String(Math.random());
  let inst = macroStrategyChartInstances.get(key);
  if (!inst || inst.getDom() !== container) {
    if (inst) inst.dispose();
    inst = window.echarts.init(container);
    macroStrategyChartInstances.set(key, inst);
  }
  return inst;
}

export function renderMacroStrategyCharts(rootEl, detail) {
  if (!window.echarts || !rootEl || !detail) return;

  // 1. Four NBS Macro line charts
  for (const chartSpec of detail.macro?.charts || []) {
    const el = rootEl.querySelector(`#${chartSpec.id}`);
    const inst = ensureMacroStrategyInstance(el);
    if (!inst) continue;
    const unit = chartSpec.unit || '%';
    const series = (chartSpec.series || []).map((s) => ({
      name: s.name,
      type: 'line',
      data: s.data,
      connectNulls: true,
      showSymbol: true,
      symbolSize: 5,
      smooth: 0.15,
      lineStyle: {
        color: s.color,
        width: s.width || 2,
        type: s.dashed ? 'dashed' : 'solid',
      },
      itemStyle: { color: s.color },
      markLine: chartSpec.zeroLine
        ? {
            silent: true,
            symbol: 'none',
            lineStyle: { color: '#94a3b8', type: 'dashed', width: 1 },
            label: { show: false },
            data: [{ yAxis: 0 }],
          }
        : undefined,
    }));
    inst.setOption(
      {
        animationDuration: 260,
        tooltip: {
          trigger: 'axis',
          backgroundColor: 'rgba(255,255,255,0.97)',
          borderColor: '#cbd5e1',
          textStyle: { color: '#172321', fontSize: 12 },
          valueFormatter: (v) => (v == null ? '--' : `${Number(v).toFixed(1)}${unit}`),
        },
        legend: {
          top: 2,
          left: 'center',
          itemGap: 14,
          textStyle: { color: '#475569', fontSize: 11 },
        },
        grid: { left: 48, right: 20, top: 36, bottom: 28 },
        xAxis: {
          type: 'category',
          data: chartSpec.dates || [],
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        yAxis: {
          type: 'value',
          scale: true,
          splitLine: { lineStyle: { color: '#edf2f7' } },
          axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${v}${unit}` },
        },
        series,
      },
      true,
    );
  }

  const st = detail.strategy || {};

  // 2. Sector activity: 电子 vs 通信设备成交占比
  const sa = st.sector_activity || {};
  const saEl = rootEl.querySelector('#ms-sector-activity');
  if (saEl && sa.dates?.length) {
    const inst = ensureMacroStrategyInstance(saEl);
    inst?.setOption(
      {
        animationDuration: 260,
        tooltip: {
          trigger: 'axis',
          backgroundColor: 'rgba(255,255,255,0.97)',
          borderColor: '#cbd5e1',
          textStyle: { color: '#172321', fontSize: 12 },
          valueFormatter: (v) => (v == null ? '--' : `${Number(v).toFixed(2)}%`),
        },
        legend: { top: 2, left: 'center', textStyle: { color: '#475569', fontSize: 11 } },
        grid: { left: 48, right: 18, top: 34, bottom: 28 },
        xAxis: {
          type: 'category',
          data: sa.dates,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        yAxis: {
          type: 'value',
          scale: true,
          splitLine: { lineStyle: { color: '#edf2f7' } },
          axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${v}%` },
        },
        series: [
          {
            name: '中证电子(930652) 成交占比',
            type: 'line',
            data: sa.elec_share,
            showSymbol: true,
            symbolSize: 4,
            lineStyle: { color: '#2563eb', width: 2 },
            itemStyle: { color: '#2563eb' },
          },
          {
            name: '中证通信设备(931160) 成交占比',
            type: 'line',
            data: sa.comm_share,
            showSymbol: true,
            symbolSize: 4,
            lineStyle: { color: '#16a34a', width: 2 },
            itemStyle: { color: '#16a34a' },
          },
        ],
      },
      true,
    );
  }

  // 3. Sector weekly change bars (电子成交占比周度增减百分点)
  const scEl = rootEl.querySelector('#ms-sector-chg');
  if (scEl && sa.dates?.length) {
    const inst = ensureMacroStrategyInstance(scEl);
    inst?.setOption(
      {
        animationDuration: 260,
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'shadow' },
          backgroundColor: 'rgba(255,255,255,0.97)',
          borderColor: '#cbd5e1',
          textStyle: { color: '#172321', fontSize: 12 },
          valueFormatter: (v) => `${Number(v) >= 0 ? '+' : ''}${Number(v).toFixed(2)} pct`,
        },
        grid: { left: 46, right: 18, top: 24, bottom: 28 },
        xAxis: {
          type: 'category',
          data: sa.dates,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        yAxis: {
          type: 'value',
          splitLine: { lineStyle: { color: '#edf2f7' } },
          axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${v}pct` },
        },
        series: [
          {
            name: '电子成交占比周变动',
            type: 'bar',
            barMaxWidth: 10,
            data: (sa.elec_chg || []).map((v) => ({
              value: v,
              itemStyle: { color: v >= 0 ? '#c3463d' : '#176b55', borderRadius: v >= 0 ? [2, 2, 0, 0] : [0, 0, 2, 2] },
            })),
          },
        ],
      },
      true,
    );
  }

  // 4. Weekly RZRQ net inflow bar chart
  const rz = st.rzrq_flow || {};
  const rzEl = rootEl.querySelector('#ms-rzrq-flow');
  if (rzEl && rz.dates?.length) {
    const inst = ensureMacroStrategyInstance(rzEl);
    inst?.setOption(
      {
        animationDuration: 260,
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'shadow' },
          backgroundColor: 'rgba(255,255,255,0.97)',
          borderColor: '#cbd5e1',
          textStyle: { color: '#172321', fontSize: 12 },
          valueFormatter: (v) => `${Number(v) >= 0 ? '+' : ''}${Number(v).toFixed(1)} 亿元`,
        },
        grid: { left: 54, right: 18, top: 24, bottom: 32 },
        xAxis: {
          type: 'category',
          data: rz.dates,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        yAxis: {
          type: 'value',
          splitLine: { lineStyle: { color: '#edf2f7' } },
          axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${v}亿` },
        },
        series: [
          {
            name: 'A股两融周度净流入(亿元)',
            type: 'bar',
            barMaxWidth: 12,
            data: (rz.values || []).map((v) => ({
              value: v,
              itemStyle: { color: v >= 0 ? '#c3463d' : '#176b55', borderRadius: v >= 0 ? [2, 2, 0, 0] : [0, 0, 2, 2] },
            })),
          },
        ],
      },
      true,
    );
  }

  // 5. Communication PE historical chart (left: PE area + mean + ±1std, right: index close)
  const cp = st.comm_pe || {};
  const cpEl = rootEl.querySelector('#ms-comm-pe');
  if (cpEl && cp.dates?.length) {
    const inst = ensureMacroStrategyInstance(cpEl);
    const stats = cp.stats || {};
    const markData = [];
    if (stats.std_plus1 != null) {
      markData.push({
        yAxis: stats.std_plus1,
        name: '+1标准差',
        lineStyle: { color: '#0d9488', type: 'dashed', width: 1.3 },
        label: { formatter: `+1σ (${stats.std_plus1})`, position: 'insideEndTop', color: '#0d9488', fontSize: 10 },
      });
    }
    if (stats.mean != null) {
      markData.push({
        yAxis: stats.mean,
        name: '平均值',
        lineStyle: { color: '#dc2626', type: 'dashed', width: 1.3 },
        label: { formatter: `均值 (${stats.mean})`, position: 'insideEndTop', color: '#dc2626', fontSize: 10 },
      });
    }
    if (stats.std_minus1 != null) {
      markData.push({
        yAxis: stats.std_minus1,
        name: '-1标准差',
        lineStyle: { color: '#1d4ed8', type: 'dashed', width: 1.3 },
        label: { formatter: `-1σ (${stats.std_minus1})`, position: 'insideEndBottom', color: '#1d4ed8', fontSize: 10 },
      });
    }
    inst?.setOption(
      {
        animationDuration: 260,
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' },
          backgroundColor: 'rgba(255,255,255,0.97)',
          borderColor: '#cbd5e1',
          textStyle: { color: '#172321', fontSize: 12 },
        },
        legend: { top: 2, left: 'center', textStyle: { color: '#475569', fontSize: 11 } },
        grid: { left: 46, right: 56, top: 34, bottom: 28 },
        xAxis: {
          type: 'category',
          data: cp.dates,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        yAxis: [
          {
            type: 'value',
            name: 'PE',
            scale: true,
            splitLine: { lineStyle: { color: '#edf2f7' } },
            axisLabel: { color: '#64748b', fontSize: 10 },
          },
          {
            type: 'value',
            name: '指数点位',
            scale: true,
            splitLine: { show: false },
            axisLabel: { color: '#64748b', fontSize: 10 },
          },
        ],
        series: [
          {
            name: '市盈率 PE',
            type: 'line',
            yAxisIndex: 0,
            data: cp.pe,
            showSymbol: false,
            lineStyle: { color: '#45b7c2', width: 1.4 },
            areaStyle: { color: 'rgba(69, 183, 194, 0.32)' },
            markLine: { silent: true, symbol: 'none', data: markData },
          },
          {
            name: '指数点位',
            type: 'line',
            yAxisIndex: 1,
            data: cp.close,
            showSymbol: false,
            lineStyle: { color: '#1e3a8a', width: 1.5 },
          },
        ],
      },
      true,
    );
  }

  // 6. Style Divergence charts (成长/价值 & 大小盘)
  const renderStyleDiv = (selectorId, seriesObj, titleName) => {
    const el = rootEl.querySelector(`#${selectorId}`);
    if (!el || !seriesObj?.dates?.length) return;
    const inst = ensureMacroStrategyInstance(el);
    const lastIdx = seriesObj.dates.length - 1;
    const lastVal = seriesObj.values[lastIdx];
    inst?.setOption(
      {
        animationDuration: 260,
        tooltip: {
          trigger: 'axis',
          backgroundColor: 'rgba(255,255,255,0.97)',
          borderColor: '#cbd5e1',
          textStyle: { color: '#172321', fontSize: 12 },
          valueFormatter: (v) => (v == null ? '--' : `${Number(v).toFixed(2)} (${(Number(v) * 100).toFixed(0)}%分位)`),
        },
        grid: { left: 42, right: 44, top: 24, bottom: 28 },
        xAxis: {
          type: 'category',
          data: seriesObj.dates,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: {
            color: '#64748b',
            fontSize: 10,
            formatter: (v) => v.slice(0, 7),
          },
        },
        yAxis: {
          type: 'value',
          min: 0,
          max: 1,
          interval: 0.2,
          splitLine: { lineStyle: { color: '#edf2f7' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        series: [
          {
            name: titleName,
            type: 'line',
            data: seriesObj.values,
            showSymbol: false,
            lineStyle: { color: '#0c4a8c', width: 1.8 },
            markLine: {
              silent: true,
              symbol: 'none',
              data: [
                { yAxis: 0.8, lineStyle: { color: '#2563eb', type: 'dotted', width: 1.2 }, label: { show: false } },
                { yAxis: 0.5, lineStyle: { color: '#94a3b8', type: 'dashed', width: 1.1 }, label: { show: false } },
                { yAxis: 0.2, lineStyle: { color: '#2563eb', type: 'dotted', width: 1.2 }, label: { show: false } },
              ],
            },
            markPoint: {
              symbol: 'circle',
              symbolSize: 8,
              itemStyle: { color: '#0c4a8c', borderColor: '#fff', borderWidth: 1.5 },
              label: {
                show: true,
                position: 'right',
                formatter: lastVal != null ? Number(lastVal).toFixed(2) : '',
                color: '#0c4a8c',
                fontWeight: 700,
                fontSize: 11,
              },
              data: [{ coord: [lastIdx, lastVal] }],
            },
          },
        ],
      },
      true,
    );
  };

  renderStyleDiv('ms-grow-val', st.grow_val, '成长价值分化分位数(MA5)');
  renderStyleDiv('ms-size-div', st.size_div, '大小盘分化分位数(MA5)');
}

export function disposeMarketBottomCharts() {
  if (mbCapChart) {
    mbCapChart.dispose();
    mbCapChart = null;
  }
  if (mbStyleChart) {
    mbStyleChart.dispose();
    mbStyleChart = null;
  }
}

export function renderMarketBottomCharts(capContainer, styleContainer, bottomData, rangeMode = 'ALL') {
  if (!window.echarts || !bottomData) return;

  const cap = bottomData.capitalChart || {};
  const allDates = cap.dates || [];
  if (capContainer && allDates.length) {
    if (!mbCapChart || mbCapChart.getDom() !== capContainer) {
      mbCapChart?.dispose();
      mbCapChart = window.echarts.init(capContainer);
    }

    let startIdx = 0;
    if (rangeMode === '120D') {
      const firstEtfIdx = (cap.etfCum || []).findIndex((v) => v != null);
      startIdx = firstEtfIdx >= 0 ? firstEtfIdx : Math.max(0, allDates.length - 120);
    }

    const dates = allDates.slice(startIdx);
    const csi = (cap.csi || []).slice(startIdx);
    const margin = (cap.margin || []).slice(startIdx);
    const etfCum = (cap.etfCum || []).slice(startIdx);

    mbCapChart.setOption(
      {
        animation: false,
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' },
          backgroundColor: 'rgba(255,255,255,0.97)',
          borderColor: '#cbd5e1',
          textStyle: { color: '#172321', fontSize: 12 },
          formatter(params) {
            if (!Array.isArray(params) || !params.length) return '';
            const dt = params[0].axisValue;
            const lines = [`<strong>${dt}</strong>`];
            for (const p of params) {
              if (p.value == null) continue;
              const unit = p.seriesName.includes('全指') ? ' 点' : ' 亿元';
              lines.push(`${p.marker}${p.seriesName}: <b>${Number(p.value).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}${unit}</b>`);
            }
            return lines.join('<br/>');
          },
        },
        legend: {
          top: 4,
          left: 'center',
          itemGap: 18,
          textStyle: { color: '#334155', fontSize: 12 },
        },
        grid: { left: 66, right: 68, top: 42, bottom: 54 },
        xAxis: {
          type: 'category',
          data: dates,
          boundaryGap: false,
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#64748b', fontSize: 10 },
        },
        yAxis: [
          {
            type: 'value',
            name: '资金(亿元)',
            scale: true,
            splitLine: { lineStyle: { color: '#edf2f7', type: 'dashed' } },
            axisLabel: {
              color: '#64748b',
              fontSize: 10,
              formatter: (v) => Number(v).toLocaleString('zh-CN'),
            },
          },
          {
            type: 'value',
            name: '中证全指',
            position: 'right',
            scale: true,
            splitLine: { show: false },
            axisLabel: {
              color: '#dc2626',
              fontSize: 10,
              formatter: (v) => Number(v).toLocaleString('zh-CN'),
            },
          },
        ],
        dataZoom: [
          { type: 'inside', xAxisIndex: 0 },
          { type: 'slider', xAxisIndex: 0, bottom: 6, height: 18 },
        ],
        series: [
          {
            name: '宽基股票型ETF累计净流入',
            type: 'line',
            yAxisIndex: 0,
            data: etfCum,
            connectNulls: false,
            showSymbol: false,
            lineStyle: { color: '#2563eb', width: 2.2 },
            itemStyle: { color: '#2563eb' },
            endLabel: {
              show: true,
              color: '#2563eb',
              fontWeight: 700,
              fontSize: 11,
              formatter: (p) => (p.value == null ? '' : Number(p.value).toLocaleString('zh-CN', { maximumFractionDigits: 2 })),
            },
          },
          {
            name: '融资余额(沪深北)',
            type: 'line',
            yAxisIndex: 0,
            data: margin,
            connectNulls: true,
            showSymbol: false,
            lineStyle: { color: '#64748b', width: 2 },
            itemStyle: { color: '#64748b' },
            endLabel: {
              show: true,
              color: '#475569',
              fontWeight: 700,
              fontSize: 11,
              formatter: (p) => (p.value == null ? '' : Number(p.value).toLocaleString('zh-CN', { maximumFractionDigits: 2 })),
            },
          },
          {
            name: '中证全指(右轴)',
            type: 'line',
            yAxisIndex: 1,
            data: csi,
            showSymbol: false,
            lineStyle: { color: '#dc2626', width: 1.9 },
            itemStyle: { color: '#dc2626' },
            endLabel: {
              show: true,
              color: '#dc2626',
              fontWeight: 700,
              fontSize: 11,
              formatter: (p) => (p.value == null ? '' : Number(p.value).toLocaleString('zh-CN', { maximumFractionDigits: 2 })),
            },
          },
        ],
      },
      true,
    );
  }

  const styleItems = bottomData.styleChart || [];
  if (styleContainer && styleItems.length) {
    if (!mbStyleChart || mbStyleChart.getDom() !== styleContainer) {
      mbStyleChart?.dispose();
      mbStyleChart = window.echarts.init(styleContainer);
    }
    mbStyleChart.setOption(
      {
        animation: false,
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'shadow' },
          valueFormatter: (v) => (v == null ? '--' : `${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}%`),
        },
        legend: { top: 2, left: 'center', textStyle: { color: '#475569', fontSize: 11 } },
        grid: { left: 48, right: 16, top: 34, bottom: 28 },
        xAxis: {
          type: 'category',
          data: styleItems.map((x) => x.name),
          axisLine: { lineStyle: { color: '#cbd5e1' } },
          axisLabel: { color: '#334155', fontSize: 11 },
        },
        yAxis: {
          type: 'value',
          splitLine: { lineStyle: { color: '#edf2f7', type: 'dashed' } },
          axisLabel: { color: '#64748b', fontSize: 10, formatter: (v) => `${v}%` },
        },
        series: [
          {
            name: '近5日(或当日)%',
            type: 'bar',
            barMaxWidth: 24,
            data: styleItems.map((x) => ({
              value: x.ret5d,
              itemStyle: { color: (x.ret5d ?? 0) >= 0 ? '#c3463d' : '#176b55' },
            })),
          },
          {
            name: '近20日%',
            type: 'bar',
            barMaxWidth: 24,
            data: styleItems.map((x) => ({
              value: x.ret20d,
              itemStyle: { color: (x.ret20d ?? 0) >= 0 ? 'rgba(195,70,61,0.45)' : 'rgba(23,107,85,0.45)' },
            })),
          },
        ],
      },
      true,
    );
  }
}
