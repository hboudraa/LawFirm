(function () {
  var el = document.getElementById("charts-data");
  if (!el || typeof Chart === "undefined") return;
  var d = JSON.parse(el.textContent);
  var dark = document.documentElement.getAttribute("data-bs-theme") === "dark";
  var ink = dark ? "#e6ebf2" : "#1c2733";
  var navy = "#0f2a4a", gold = "#b8923a", teal = "#2b7a78", red = "#b23a48", grey = "#8a97a8";
  var palette = [navy, gold, teal, red, grey, "#6b4e9b", "#3d85c6", "#c27c0e"];
  Chart.defaults.font.family = "CairoLat, CairoAr, Cairo, Tahoma, sans-serif";
  Chart.defaults.color = ink;
  Chart.defaults.plugins.legend.rtl = true;
  Chart.defaults.plugins.legend.textDirection = "rtl";
  Chart.defaults.plugins.tooltip.rtl = true;
  Chart.defaults.plugins.tooltip.textDirection = "rtl";

  function make(id, config) {
    var c = document.getElementById(id);
    if (c) new Chart(c, config);
  }
  var rtlScale = { x: { reverse: true }, y: { position: "right", beginAtZero: true } };

  make("chart-cases-monthly", { type: "line", data: { labels: d.labels, datasets: [{ label: "قضايا جديدة", data: d.cases_monthly, borderColor: navy, backgroundColor: navy, tension: .3 }] }, options: { scales: rtlScale, maintainAspectRatio: false } });
  if (d.cases_by_type) make("chart-cases-type", { type: "doughnut", data: { labels: d.cases_by_type.labels, datasets: [{ data: d.cases_by_type.values, backgroundColor: palette }] }, options: { maintainAspectRatio: false } });
  if (d.cases_by_stage) make("chart-cases-stage", { type: "bar", data: { labels: d.cases_by_stage.labels, datasets: [{ label: "عدد القضايا", data: d.cases_by_stage.values, backgroundColor: gold }] }, options: { scales: rtlScale, maintainAspectRatio: false } });
  if (d.income_monthly) {
    var sets = [{ label: "المحصّل", data: d.income_monthly, backgroundColor: navy }];
    if (d.expenses_monthly) sets.push({ label: "المصاريف", data: d.expenses_monthly, backgroundColor: gold });
    make("chart-income", { type: "bar", data: { labels: d.labels, datasets: sets }, options: { scales: rtlScale, maintainAspectRatio: false } });
  }
  if (d.paid_vs_remaining) make("chart-paid", { type: "doughnut", data: { labels: ["المحصّل", "المتبقي"], datasets: [{ data: [d.paid_vs_remaining.paid, d.paid_vs_remaining.remaining], backgroundColor: [navy, gold] }] }, options: { maintainAspectRatio: false } });
})();
