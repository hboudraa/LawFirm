(function () {
  var root = document.documentElement;
  var shell = document.querySelector(".app-shell");

  function safeGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function safeSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* ignore */ } }

  var themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = root.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-bs-theme", next);
      safeSet("anie-theme", next);
    });
  }

  var sideBtn = document.getElementById("sidebar-toggle");
  if (shell && sideBtn) {
    if (safeGet("anie-sidebar") === "collapsed") shell.classList.add("is-collapsed");
    sideBtn.addEventListener("click", function () {
      if (window.matchMedia("(max-width: 768px)").matches) {
        shell.classList.toggle("mobile-open");
      } else {
        shell.classList.toggle("is-collapsed");
        safeSet("anie-sidebar", shell.classList.contains("is-collapsed") ? "collapsed" : "open");
      }
    });
  }

  // Dependent selects for Algeria geo (wilaya -> daira/commune) on client form.
  function initGeoSelects() {
    var wilaya = document.querySelector('[data-geo="wilaya"]');
    var daira = document.querySelector('[data-geo="daira"]');
    var commune = document.querySelector('[data-geo="commune"]');
    if (!wilaya || !daira || !commune) return;
    var url = wilaya.getAttribute("data-geo-url") || "/clients/geo/wilaya/";

    function fill(select, items, placeholder, keepValue) {
      var current = keepValue ? select.value : "";
      select.innerHTML = "";
      var opt0 = document.createElement("option");
      opt0.value = "";
      opt0.textContent = placeholder || "---------";
      select.appendChild(opt0);
      (items || []).forEach(function (item) {
        var opt = document.createElement("option");
        opt.value = item.code;
        opt.textContent = item.name;
        if (item.code === current) opt.selected = true;
        select.appendChild(opt);
      });
      if (current && !Array.from(select.options).some(function (o) { return o.value === current; })) {
        select.value = "";
      }
    }

    function loadByWilaya() {
      var code = wilaya.value || "";
      if (!code) {
        fill(daira, [], "---------", false);
        fill(commune, [], "---------", false);
        return;
      }
      fetch(url + "?wilaya=" + encodeURIComponent(code), { headers: { "X-Requested-With": "XMLHttpRequest" } })
        .then(function (r) { return r.ok ? r.json() : Promise.reject(r); })
        .then(function (data) {
          fill(daira, data.dairas || [], "---------", false);
          fill(commune, data.communes || [], "---------", false);
        })
        .catch(function () { /* keep existing options on transient failure */ });
    }

    function loadByDaira() {
      var w = wilaya.value || "";
      var d = daira.value || "";
      if (!w) {
        fill(commune, [], "---------", false);
        return;
      }
      var q = "?wilaya=" + encodeURIComponent(w) + (d ? "&daira=" + encodeURIComponent(d) : "");
      fetch(url + q, { headers: { "X-Requested-With": "XMLHttpRequest" } })
        .then(function (r) { return r.ok ? r.json() : Promise.reject(r); })
        .then(function (data) {
          fill(commune, data.communes || [], "---------", false);
        })
        .catch(function () { /* ignore */ });
    }

    wilaya.addEventListener("change", loadByWilaya);
    daira.addEventListener("change", loadByDaira);
  }

  function initFeeAgreementClients() {
    var fileSelect = document.getElementById("id_case_file");
    var clientSelect = document.getElementById("id_client");
    if (!fileSelect || !clientSelect || !fileSelect.dataset.clientsUrlTemplate) return;

    function loadClients(fileId, selectedId) {
      clientSelect.innerHTML = '<option value="">---------</option>';
      if (!fileId) return;
      var url = fileSelect.dataset.clientsUrlTemplate.replace("__id__", fileId);
      fetch(url, { headers: { "X-Requested-With": "XMLHttpRequest" } })
        .then(function (r) { return r.ok ? r.json() : Promise.reject(r); })
        .then(function (data) {
          (data.clients || []).forEach(function (c) {
            var opt = document.createElement("option");
            opt.value = c.id;
            opt.textContent = c.name;
            if (selectedId && String(selectedId) === String(c.id)) opt.selected = true;
            clientSelect.appendChild(opt);
          });
        })
        .catch(function () {});
    }

    fileSelect.addEventListener("change", function () { loadClients(fileSelect.value, ""); });
    if (fileSelect.value) {
      loadClients(fileSelect.value, clientSelect.value);
    } else {
      clientSelect.innerHTML = '<option value="">---------</option>';
    }
  }

  function init() {
    initGeoSelects();
    initFeeAgreementClients();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
