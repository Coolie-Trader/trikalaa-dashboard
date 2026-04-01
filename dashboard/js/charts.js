/**
 * charts.js – Volume bar chart with LTP line overlay using Chart.js 4.
 */

let _chart = null;
let _currentSymbol = null;
let _currentInterval = "5m";

function _fmt(n) {
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(2) + "M";
  if (n >= 1_000)     return (n / 1_000).toFixed(1) + "K";
  return String(n);
}

function Charts_init() {
  // Nothing needed; chart is created on first load
}

async function Charts_load(symbol, interval, spikeInfo) {
  _currentSymbol   = symbol;
  _currentInterval = interval;

  // Show/hide placeholder
  const placeholder = document.getElementById("chart-placeholder");
  if (placeholder) placeholder.classList.add("hidden");

  // Update header
  document.getElementById("chart-symbol-name").textContent = symbol;
  document.getElementById("chart-interval-label").textContent = interval;

  const ltpEl    = document.getElementById("chart-ltp");
  const changeEl = document.getElementById("chart-change");

  if (spikeInfo) {
    ltpEl.textContent = "₹" + spikeInfo.ltp.toFixed(2);
    const sign = spikeInfo.change_pct >= 0 ? "+" : "";
    changeEl.textContent = `${sign}${spikeInfo.change_pct.toFixed(2)}%`;
    changeEl.className   = "chart-change " + (spikeInfo.change_pct >= 0 ? "pos" : "neg");

    // Info row
    document.getElementById("info-volume").textContent    = _fmt(spikeInfo.volume);
    document.getElementById("info-avg-vol").textContent   = _fmt(spikeInfo.avg_volume);
    document.getElementById("info-spike-ratio").textContent = spikeInfo.spike_ratio.toFixed(2) + "×";
  }

  let candles = [];
  try {
    const resp = await API.history(symbol, interval, 1);
    candles = resp.candles || [];
  } catch (e) {
    console.warn("Chart history error:", e);
    return;
  }

  if (!candles.length) return;

  const labels  = candles.map(c => c.timestamp ? c.timestamp.slice(11, 16) : "");
  const volumes = candles.map(c => c.volume);
  const closes  = candles.map(c => c.close);
  const avgVol  = volumes.reduce((a, b) => a + b, 0) / volumes.length;

  // Colour bars: red if spike, otherwise primary
  const barColors = volumes.map(v =>
    v >= avgVol * 3 ? "hsl(4,82%,55%)"   :
    v >= avgVol * 2 ? "hsl(38,95%,55%)"  :
                      "hsl(252,86%,62%)"
  );

  const ctx = document.getElementById("volume-chart").getContext("2d");

  if (_chart) { _chart.destroy(); _chart = null; }

  _chart = new Chart(ctx, {
    data: {
      labels,
      datasets: [
        {
          type: "bar",
          label: "Volume",
          data: volumes,
          backgroundColor: barColors,
          borderRadius: 2,
          yAxisID: "yVol",
          order: 2,
        },
        {
          type: "line",
          label: "Close",
          data: closes,
          borderColor: "hsl(145,68%,55%)",
          borderWidth: 1.5,
          pointRadius: 0,
          tension: 0.3,
          yAxisID: "yPrice",
          order: 1,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "hsl(230,18%,13%)",
          borderColor: "hsl(230,14%,22%)",
          borderWidth: 1,
          titleColor: "hsl(230,20%,95%)",
          bodyColor : "hsl(230,12%,65%)",
          callbacks: {
            label: ctx => {
              if (ctx.dataset.label === "Volume")
                return " Vol: " + _fmt(ctx.parsed.y);
              return " ₹" + ctx.parsed.y.toFixed(2);
            },
          },
        },
      },
      scales: {
        x: {
          ticks:  { color: "hsl(230,12%,45%)", maxTicksLimit: 10, font: { size: 10 } },
          grid:   { color: "hsl(230,14%,17%)" },
        },
        yVol: {
          position: "left",
          ticks: { color: "hsl(230,12%,45%)", callback: _fmt, font: { size: 10 } },
          grid:  { color: "hsl(230,14%,17%)" },
        },
        yPrice: {
          position: "right",
          ticks: { color: "hsl(145,68%,50%)", font: { size: 10 }, callback: v => "₹" + v },
          grid:  { display: false },
        },
      },
    },
  });
}
