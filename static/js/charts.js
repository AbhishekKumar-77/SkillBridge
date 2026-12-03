/**
 * SkillBridge Chart.js Helpers (Light-Mode High-Contrast Radar, Bar, Line)
 */
window.SkillBridgeCharts = (function () {
  const gridColor = "rgba(15, 23, 42, 0.08)";
  const tickColor = "#475569";
  const labelColor = "#0f172a";

  function renderGapRadar(canvasId, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !data || !data.labels.length) return;
    new Chart(ctx, {
      type: "radar",
      data: {
        labels: data.labels,
        datasets: [
          {
            label: "Required Level",
            data: data.required,
            borderColor: "#4f46e5",
            backgroundColor: "rgba(79, 70, 229, 0.14)",
            pointBackgroundColor: "#4f46e5",
          },
          {
            label: "Current Level",
            data: data.current,
            borderColor: "#0284c7",
            backgroundColor: "rgba(2, 132, 199, 0.20)",
            pointBackgroundColor: "#0284c7",
          },
        ],
      },
      options: {
        animation: { duration: 1100, easing: "easeOutQuart" },
        scales: {
          r: {
            min: 0,
            max: 5,
            ticks: { stepSize: 1, color: tickColor, backdropColor: "transparent" },
            grid: { color: gridColor },
            angleLines: { color: gridColor },
            pointLabels: { color: labelColor, font: { size: 11, weight: "600" } },
          },
        },
        plugins: { legend: { labels: { color: labelColor } } },
      },
    });
  }

  function renderGapBar(canvasId, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !data || !data.labels.length) return;
    const colors = (data.severities || []).map((s) => {
      if (s === "Critical") return "rgba(220, 38, 38, 0.85)";
      if (s === "High") return "rgba(234, 88, 12, 0.85)";
      if (s === "Medium") return "rgba(217, 119, 6, 0.85)";
      return "rgba(5, 150, 105, 0.85)";
    });
    new Chart(ctx, {
      type: "bar",
      data: {
        labels: data.labels,
        datasets: [
          {
            label: "Gap (Required - Current)",
            data: data.gaps,
            backgroundColor: colors,
            borderRadius: 6,
          },
        ],
      },
      options: {
        animation: { duration: 1000, easing: "easeOutCubic" },
        scales: {
          y: { min: 0, max: 5, grid: { color: gridColor }, ticks: { color: tickColor } },
          x: { grid: { display: false }, ticks: { color: tickColor } },
        },
        plugins: { legend: { display: false } },
      },
    });
  }

  function renderHistoryLine(canvasId, series) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !series || !series.labels.length) return;
    new Chart(ctx, {
      type: "line",
      data: {
        labels: series.labels,
        datasets: series.datasets,
      },
      options: {
        scales: {
          y: { min: 0, max: 5, grid: { color: gridColor }, ticks: { color: tickColor } },
          x: { grid: { color: gridColor }, ticks: { color: tickColor } },
        },
        plugins: { legend: { labels: { color: labelColor } } },
      },
    });
  }

  return { renderGapRadar, renderGapBar, renderHistoryLine };
})();
