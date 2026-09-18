// TreasuryFlow — stress test page

(function () {
  let comparison = JSON.parse(document.getElementById("stress-comparison").textContent);
  let selectedKey = window.TF_STRESS_KEY || "COMBINED_STRESS";

  const C = { accent: "#2dd4bf", gold: "#e8b464", danger: "#f0616b", grid: "#1e2a44", text2: "#7e8bab" };
  Chart.defaults.color = C.text2;
  Chart.defaults.borderColor = C.grid;
  const gridOpts = { x: { grid: { color: C.grid }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 10 } }, y: { grid: { color: C.grid } } };

  let chart = null;
  function renderChart() {
    const ctx = document.getElementById("st-chart-compare");
    const cfg = {
      type: "line",
      data: {
        labels: comparison.dates,
        datasets: [
          { label: "Baseline Closing Cash", data: comparison.baseline_closing_cash, borderColor: C.accent, backgroundColor: "transparent", pointRadius: 0, borderWidth: 2, tension: 0.15 },
          { label: "Stressed Closing Cash", data: comparison.scenario_closing_cash, borderColor: C.danger, backgroundColor: "rgba(240,97,107,0.12)", fill: true, pointRadius: 0, borderWidth: 2, tension: 0.15 },
          { label: "Minimum Liquidity Buffer", data: comparison.buffer, borderColor: C.gold, borderDash: [2, 3], pointRadius: 0, borderWidth: 1.5 },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true } } }, scales: gridOpts },
    };
    if (chart) { chart.data = cfg.data; chart.update(); } else { chart = new Chart(ctx, cfg); }
  }
  renderChart();

  async function runStressTest() {
    const horizon = parseInt(document.getElementById("horizon-select").value, 10);
    const cards = document.querySelectorAll(".scenario-card");
    cards.forEach(c => c.style.opacity = "0.6");

    try {
      const res = await fetch("/api/stress-test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stress_key: selectedKey, horizon }),
      });
      const data = await res.json();
      comparison = data.comparison;
      renderChart();

      document.getElementById("st-result-title").textContent = data.label + " — Results";
      document.getElementById("st-lowest").textContent = data.lowest_cash_balance.toFixed(1) + window.TF_CURRENCY_UNIT;
      document.getElementById("st-days-below").textContent = data.days_below_buffer;
      document.getElementById("st-max-gap").textContent = data.max_funding_gap.toFixed(1) + window.TF_CURRENCY_UNIT;
      document.getElementById("st-breach-date").textContent = data.first_breach_date || "No breach";
      document.getElementById("st-emergency").textContent = data.required_emergency_funding.toFixed(1) + window.TF_CURRENCY_UNIT;
    } catch (err) {
      console.error("Stress test run failed", err);
    } finally {
      cards.forEach(c => c.style.opacity = "1");
    }
  }

  document.querySelectorAll(".scenario-card").forEach(card => {
    card.addEventListener("click", () => {
      document.querySelectorAll(".scenario-card").forEach(c => c.classList.remove("selected"));
      card.classList.add("selected");
      selectedKey = card.dataset.key;
      runStressTest();
    });
  });

  document.getElementById("horizon-select").addEventListener("change", runStressTest);
})();
