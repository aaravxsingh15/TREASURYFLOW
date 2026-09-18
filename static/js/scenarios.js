// TreasuryFlow — scenario analysis page

(function () {
  const presets = JSON.parse(document.getElementById("scenario-presets").textContent);
  const defaults = JSON.parse(document.getElementById("scenario-defaults").textContent);
  let comparison = JSON.parse(document.getElementById("scenario-comparison").textContent);

  const C = { accent: "#2dd4bf", gold: "#e8b464", danger: "#f0616b", grid: "#1e2a44", text2: "#7e8bab" };
  Chart.defaults.color = C.text2;
  Chart.defaults.borderColor = C.grid;
  const gridOpts = { x: { grid: { color: C.grid }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 10 } }, y: { grid: { color: C.grid } } };

  const els = {
    initialCash: document.getElementById("ctrl-initial-cash"),
    buffer: document.getElementById("ctrl-buffer"),
    withdrawals: document.getElementById("ctrl-withdrawals"),
    deposits: document.getElementById("ctrl-deposits"),
    repayments: document.getElementById("ctrl-repayments"),
    disbursements: document.getElementById("ctrl-disbursements"),
    debt: document.getElementById("ctrl-debt"),
    market: document.getElementById("ctrl-market"),
  };

  const sliderVals = {
    withdrawals: "val-withdrawals", deposits: "val-deposits", repayments: "val-repayments",
    disbursements: "val-disbursements", debt: "val-debt", market: "val-market",
  };

  els.initialCash.value = Math.round(window.TF_CURRENT_CASH);
  els.buffer.value = Math.round(window.TF_CURRENT_BUFFER);
  document.getElementById("val-initial-cash").textContent = window.TF_CURRENCY_UNIT + Math.round(window.TF_CURRENT_CASH);
  document.getElementById("val-buffer").textContent = window.TF_CURRENCY_UNIT + Math.round(window.TF_CURRENT_BUFFER);

  function applyPresetToSliders(key) {
    const p = presets[key] || presets["BASE_CASE"];
    els.withdrawals.value = p.customer_withdrawals_pct;
    els.deposits.value = p.customer_deposits_pct;
    els.repayments.value = p.loan_repayments_pct;
    els.disbursements.value = p.loan_disbursements_pct;
    els.debt.value = p.debt_maturities_pct;
    els.market.value = p.market_outflows_pct;
    refreshSliderLabels();
  }

  function refreshSliderLabels() {
    for (const [key, labelId] of Object.entries(sliderVals)) {
      document.getElementById(labelId).textContent = els[key].value + "%";
    }
  }

  Object.keys(els).forEach(k => {
    if (els[k].type === "range") {
      els[k].addEventListener("input", refreshSliderLabels);
    }
  });

  let selectedKey = window.TF_SCENARIO_KEY || "BASE_CASE";
  applyPresetToSliders(selectedKey in presets ? selectedKey : "BASE_CASE");

  document.querySelectorAll(".scenario-card").forEach(card => {
    card.addEventListener("click", () => {
      document.querySelectorAll(".scenario-card").forEach(c => c.classList.remove("selected"));
      card.classList.add("selected");
      selectedKey = card.dataset.key;
      if (selectedKey !== "CUSTOM") applyPresetToSliders(selectedKey);
      runScenario();
    });
  });

  document.getElementById("horizon-select").addEventListener("change", runScenario);
  document.getElementById("run-scenario-btn").addEventListener("click", runScenario);

  let chart = null;
  function renderChart() {
    const ctx = document.getElementById("sc-chart-compare");
    const cfg = {
      type: "line",
      data: {
        labels: comparison.dates,
        datasets: [
          { label: "Baseline Closing Cash", data: comparison.baseline_closing_cash, borderColor: C.accent, backgroundColor: "transparent", pointRadius: 0, borderWidth: 2, tension: 0.15 },
          { label: "Scenario Closing Cash", data: comparison.scenario_closing_cash, borderColor: C.gold, backgroundColor: "rgba(232,180,100,0.12)", fill: true, pointRadius: 0, borderWidth: 2, tension: 0.15 },
          { label: "Minimum Liquidity Buffer", data: comparison.buffer, borderColor: C.danger, borderDash: [2, 3], pointRadius: 0, borderWidth: 1.5 },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true } } }, scales: gridOpts },
    };
    if (chart) { chart.data = cfg.data; chart.update(); } else { chart = new Chart(ctx, cfg); }
  }
  renderChart();

  async function runScenario() {
    const horizon = parseInt(document.getElementById("horizon-select").value, 10);
    const overrides = {
      customer_withdrawals_pct: parseFloat(els.withdrawals.value),
      customer_deposits_pct: parseFloat(els.deposits.value),
      loan_repayments_pct: parseFloat(els.repayments.value),
      loan_disbursements_pct: parseFloat(els.disbursements.value),
      debt_maturities_pct: parseFloat(els.debt.value),
      market_outflows_pct: parseFloat(els.market.value),
    };

    const btn = document.getElementById("run-scenario-btn");
    btn.textContent = "Running…";
    btn.disabled = true;

    try {
      const res = await fetch("/api/scenario", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scenario_key: "CUSTOM",
          horizon,
          overrides,
          initial_cash: parseFloat(els.initialCash.value),
          buffer: parseFloat(els.buffer.value),
        }),
      });
      const data = await res.json();
      comparison = data.comparison;
      renderChart();

      document.getElementById("sc-has-shortfall").textContent = data.funding_gap.has_shortfall ? "Yes" : "No";
      document.getElementById("sc-shortfall-start").textContent = data.funding_gap.shortfall_start_date || "—";
      document.getElementById("sc-peak-funding").textContent = data.funding_gap.peak_funding_requirement.toFixed(1) + window.TF_CURRENCY_UNIT;
      document.getElementById("sc-duration").textContent = data.funding_gap.duration_below_buffer_days + " days";
    } catch (err) {
      console.error("Scenario run failed", err);
    } finally {
      btn.textContent = "Run Scenario";
      btn.disabled = false;
    }
  }
})();
