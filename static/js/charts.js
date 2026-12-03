/**
 * SkillBridge Chart.js Helpers (Radar, Bar, Line)
 */
window.SkillBridgeCharts = (function () {
  const gridColor = "rgba(148, 163, 184, 0.16)";
  const tickColor = "#94a3b8";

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
            borderColor: "#8b5cf6",
            backgroundColor: "rgba(139, 92, 246, 0.18)",
            pointBackgroundColor: "#8b5cf6",
          },
          {
            label: "Current Level",
            data: data.current,
            borderColor: "#00f5ff",
            backgroundColor: "rgba(0, 245, 255, 0.22)",
            pointBackgroundColor: "#00f5ff",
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
            pointLabels: { color: "#cbd5e1", font: { size: 11 } },
          },
        },
        plugins: { legend: { labels: { color: "#e2e8f0" } } },
      },
    });
  }

  function renderGapBar(canvasId, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !data || !data.labels.length) return;
    const colors = (data.severities || []).map((s) => {
      if (s === "Critical") return "rgba(239, 68, 68, 0.78)";
      if (s === "High") return "rgba(249, 115, 22, 0.78)";
      if (s === "Medium") return "rgba(234, 179, 8, 0.78)";
      return "rgba(34, 197, 94, 0.78)";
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
        plugins: { legend: { labels: { color: "#e2e8f0" } } },
      },
    });
  }

  return { renderGapRadar, renderGapBar, renderHistoryLine };
})();
