// TreasuryFlow — dashboard charts

const TF_COLORS = {
  accent: "#2dd4bf",
  accentDim: "rgba(45, 212, 191, 0.15)",
  gold: "#e8b464",
  goldDim: "rgba(232, 180, 100, 0.15)",
  danger: "#f0616b",
  dangerDim: "rgba(240, 97, 107, 0.15)",
  positive: "#4ade80",
  text1: "#b7c2da",
  text2: "#7e8bab",
  grid: "#1e2a44",
};

Chart.defaults.color = TF_COLORS.text2;
Chart.defaults.font.family = "Inter, 'Segoe UI', sans-serif";
Chart.defaults.font.size = 11;
Chart.defaults.borderColor = TF_COLORS.grid;

function tfReadJSON(id) {
  const el = document.getElementById(id);
  if (!el) return null;
  return JSON.parse(el.textContent);
}

function tfBaseGridOptions() {
  return {
    x: { grid: { color: TF_COLORS.grid }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 10 } },
    y: { grid: { color: TF_COLORS.grid } },
  };
}

(function initDashboard() {
  const history = tfReadJSON("history-data");
  const forecast = tfReadJSON("forecast-data");
  const breakdown = tfReadJSON("breakdown-data");
  const waterfall = tfReadJSON("waterfall-data");

  if (!history) return;

  const histDates = history.map(r => r.date);
  const histClosing = history.map(r => r.closing_cash);
  const histBuffer = history.map(r => r.minimum_liquidity_buffer);

  const fcDates = forecast.map(r => r.date);
  const fcClosing = forecast.map(r => r.projected_closing_cash);
  const fcBuffer = forecast.map(r => r.projected_buffer);

  // ---- Historical & projected cash balance ----
  const cashCtx = document.getElementById("chart-cash-balance");
  if (cashCtx) {
    new Chart(cashCtx, {
      type: "line",
      data: {
        labels: [...histDates, ...fcDates],
        datasets: [
          {
            label: "Closing Cash (Historical)",
            data: [...histClosing, ...Array(fcDates.length).fill(null)],
            borderColor: TF_COLORS.accent,
            backgroundColor: TF_COLORS.accentDim,
            pointRadius: 0,
            borderWidth: 2,
            fill: true,
            tension: 0.15,
          },
          {
            label: "Closing Cash (Projected)",
            data: [...Array(histDates.length - 1).fill(null), histClosing[histClosing.length - 1], ...fcClosing],
            borderColor: TF_COLORS.gold,
            backgroundColor: "transparent",
            borderDash: [5, 4],
            pointRadius: 0,
            borderWidth: 2,
            tension: 0.15,
          },
          {
            label: "Minimum Liquidity Buffer",
            data: [...histBuffer, ...fcBuffer],
            borderColor: TF_COLORS.danger,
            backgroundColor: "transparent",
            borderWidth: 1.5,
            pointRadius: 0,
            borderDash: [2, 3],
          },
        ],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true } } },
        scales: tfBaseGridOptions(),
      },
    });
  }

  // ---- Daily inflows vs outflows ----
  const inOutCtx = document.getElementById("chart-in-out");
  if (inOutCtx) {
    const tail = history.slice(-60);
    new Chart(inOutCtx, {
      type: "bar",
      data: {
        labels: tail.map(r => r.date),
        datasets: [
          { label: "Total Inflows", data: tail.map(r => r.total_inflows), backgroundColor: TF_COLORS.accent },
          { label: "Total Outflows", data: tail.map(r => -r.total_outflows), backgroundColor: TF_COLORS.danger },
        ],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true } } },
        scales: { ...tfBaseGridOptions(), x: { ...tfBaseGridOptions().x, stacked: true }, y: { ...tfBaseGridOptions().y, stacked: true } },
      },
    });
  }

  // ---- Cumulative net cash flow ----
  const cumCtx = document.getElementById("chart-cumulative");
  if (cumCtx) {
    new Chart(cumCtx, {
      type: "line",
      data: {
        labels: histDates,
        datasets: [{
          label: "Cumulative Net Cash Flow",
          data: history.map(r => r.cumulative_cash_flow),
          borderColor: TF_COLORS.gold,
          backgroundColor: TF_COLORS.goldDim,
          fill: true,
          pointRadius: 0,
          borderWidth: 2,
          tension: 0.1,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: tfBaseGridOptions(),
      },
    });
  }

  // ---- Funding gap timeline ----
  const gapCtx = document.getElementById("chart-funding-gap");
  if (gapCtx) {
    const gaps = forecast.map(r => Math.max(0, r.projected_buffer - r.projected_closing_cash));
    new Chart(gapCtx, {
      type: "bar",
      data: {
        labels: fcDates,
        datasets: [{
          label: "Funding Gap",
          data: gaps,
          backgroundColor: gaps.map(g => g > 0 ? TF_COLORS.danger : TF_COLORS.grid),
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: tfBaseGridOptions(),
      },
    });
  }

  // ---- Category breakdown ----
  const breakdownCtx = document.getElementById("chart-breakdown");
  if (breakdownCtx && breakdown) {
    const inflowEntries = Object.entries(breakdown.inflows);
    const outflowEntries = Object.entries(breakdown.outflows);
    const labels = [...inflowEntries.map(e => e[0]), ...outflowEntries.map(e => e[0])]
      .map(l => l.replace(/_/g, " "));
    const values = [...inflowEntries.map(e => e[1]), ...outflowEntries.map(e => -e[1])];
    const colors = [...inflowEntries.map(() => TF_COLORS.accent), ...outflowEntries.map(() => TF_COLORS.danger)];

    new Chart(breakdownCtx, {
      type: "bar",
      data: { labels, datasets: [{ label: "Avg Daily Amount", data: values, backgroundColor: colors }] },
      options: {
        indexAxis: "y",
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: tfBaseGridOptions(),
      },
    });
  }

  // ---- Waterfall (Plotly) ----
  const waterfallDiv = document.getElementById("chart-waterfall");
  if (waterfallDiv && waterfall) {
    Plotly.newPlot(waterfallDiv, [{
      type: "waterfall",
      orientation: "v",
      measure: waterfall.measures,
      x: waterfall.labels,
      y: waterfall.values,
      connector: { line: { color: TF_COLORS.grid } },
      increasing: { marker: { color: TF_COLORS.accent } },
      decreasing: { marker: { color: TF_COLORS.danger } },
      totals: { marker: { color: TF_COLORS.gold } },
    }], {
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: { color: TF_COLORS.text1, size: 11 },
      margin: { t: 10, l: 50, r: 20, b: 90 },
      xaxis: { tickangle: -35, gridcolor: TF_COLORS.grid },
      yaxis: { gridcolor: TF_COLORS.grid },
      showlegend: false,
    }, { displayModeBar: false, responsive: true });
  }
})();
