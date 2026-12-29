(function () {
  try {
    var t = localStorage.getItem("anie-theme");
    if (t) document.documentElement.setAttribute("data-bs-theme", t);
  } catch (e) { /* التخزين المحلي غير متاح */ }
})();
