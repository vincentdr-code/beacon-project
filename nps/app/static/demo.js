(function () {
  "use strict";

  var config = JSON.parse(document.getElementById("demo-config").textContent);
  var csrf = document.getElementById("demo-csrf").value;
  var $ = function (id) { return document.getElementById(id); };
  var surveySelect = $("demo-survey");
  var status = $("demo-status");
  var frame = $("site-frame");
  var seen = null; // response ids already shown; null until first load
  var POLL_MS = 5000;
  var START_KEY = "bnps:demo-start";

  // ---- tabs ----------------------------------------------------------------
  var tabs = [
    { tab: $("tab-site"), panel: $("panel-site") },
    { tab: $("tab-stats"), panel: $("panel-stats") },
  ];

  function select(index) {
    tabs.forEach(function (t, i) {
      var active = i === index;
      t.tab.setAttribute("aria-selected", String(active));
      // Hide with CSS rather than removing, so the Beacon iframe keeps its state.
      t.panel.hidden = !active;
    });
    if (index === 1) refresh();
  }

  tabs.forEach(function (t, i) {
    t.tab.addEventListener("click", function () { select(i); });
  });

  document.addEventListener("keydown", function (event) {
    var tag = (event.target && event.target.tagName) || "";
    if (/INPUT|SELECT|TEXTAREA/.test(tag) || event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.key === "1") select(0);
    if (event.key === "2") select(1);
  });

  // ---- helpers ---------------------------------------------------------------
  function fmt(value, suffix) {
    return value === null || value === undefined ? "–" : String(value) + (suffix || "");
  }

  function say(message) {
    status.textContent = message;
  }

  function post(path, fields) {
    var body = new FormData();
    body.append("csrf", csrf);
    body.append("survey", surveySelect ? surveySelect.value : "");
    Object.keys(fields || {}).forEach(function (k) { body.append(k, fields[k]); });
    return fetch(path, { method: "POST", body: body, credentials: "same-origin" }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (!r.ok) throw new Error(data.detail || data.error || "Request failed (" + r.status + ")");
        return data;
      });
    });
  }

  function cell(row, text, className) {
    var td = document.createElement("td");
    if (className) td.className = className;
    td.textContent = text; // textContent: comments are untrusted input
    row.appendChild(td);
    return td;
  }

  // ---- rendering -------------------------------------------------------------
  function render(data) {
    var s = data.summary;
    document.querySelectorAll('[data-live="nps"], [data-stat="nps"]').forEach(function (el) {
      el.textContent = fmt(s.nps);
    });
    document.querySelectorAll('[data-live="count"], [data-stat="count"]').forEach(function (el) {
      el.textContent = s.count;
    });
    document.querySelector('[data-stat="average"]').textContent = fmt(s.average);
    document.querySelector('[data-stat="split"]').textContent =
      fmt(s.promoter_pct, "%") + " · " + fmt(s.passive_pct, "%") + " · " + fmt(s.detractor_pct, "%");
    ["promoter", "passive", "detractor"].forEach(function (k) {
      document.querySelector('[data-bar="' + k + '"]').style.width = (s[k + "_pct"] || 0) + "%";
    });

    var max = Math.max.apply(null, data.distribution.concat([1]));
    var dist = $("dist");
    dist.textContent = "";
    data.distribution.forEach(function (n, score) {
      var col = document.createElement("div");
      col.className = "col";
      var count = document.createElement("span");
      count.className = "n";
      count.textContent = n;
      var bar = document.createElement("span");
      bar.className = "bar bg-" + (score >= 9 ? "promoter" : score >= 7 ? "passive" : "detractor");
      bar.style.height = (n / max) * 100 + "%";
      var label = document.createElement("span");
      label.className = "s";
      label.textContent = score;
      col.append(count, bar, label);
      dist.appendChild(col);
    });

    var breakdown = $("breakdown");
    breakdown.textContent = "";
    data.breakdown.forEach(function (b) {
      var tr = document.createElement("tr");
      cell(tr, b.intent);
      cell(tr, b.count);
      cell(tr, fmt(b.nps));
      cell(tr, fmt(b.average));
      breakdown.appendChild(tr);
    });

    var tbody = $("responses");
    tbody.textContent = "";
    var fresh = [];
    data.responses.forEach(function (r) {
      var tr = document.createElement("tr");
      var scoreCell = cell(tr, "");
      var badge = document.createElement("span");
      badge.className = "badge bg-" + r.category;
      badge.textContent = r.score;
      scoreCell.appendChild(badge);
      var comment = cell(tr, "", "comment-cell");
      var text = document.createElement("div");
      text.className = "comment";
      text.textContent = r.comment || "No comment";
      if (!r.comment) text.classList.add("muted");
      comment.appendChild(text);
      var intent = cell(tr, r.intent);
      if (r.is_demo) {
        var tag = document.createElement("span");
        tag.className = "tag";
        tag.textContent = "sample";
        intent.append(" ", tag);
      }
      cell(tr, new Date(r.created_at).toLocaleString(), "small nowrap muted");
      if (seen && !seen[r.id]) {
        tr.classList.add("flash");
        fresh.push(r);
      }
      tbody.appendChild(tr);
    });
    $("empty-note").hidden = data.responses.length > 0;

    var nextSeen = {};
    data.responses.forEach(function (r) { nextSeen[r.id] = true; });
    if (seen && fresh.length) say("New response: score " + fresh[0].score + ".");
    seen = nextSeen;
    $("updated-at").textContent = "Updated " + new Date().toLocaleTimeString();
  }

  function refresh() {
    if (!surveySelect || !surveySelect.value) return;
    var params = new URLSearchParams({
      survey: surveySelect.value,
      sort: $("opt-sort").value,
    });
    if (!$("opt-demo").checked) params.set("demo", "0");
    fetch("/admin/demo/data?" + params.toString(), { credentials: "same-origin" })
      .then(function (r) {
        if (r.redirected || r.status === 401 || r.status === 303) {
          say("Session expired: reload and log in again.");
          throw new Error("auth");
        }
        return r.json();
      })
      .then(render)
      .catch(function () { /* keep the last good numbers on screen */ });
  }

  // ---- demo actions ----------------------------------------------------------
  function demoStart() {
    try { return sessionStorage.getItem(START_KEY); } catch (e) { return null; }
  }

  function showStart() {
    var start = demoStart();
    $("btn-reset").disabled = !start;
    if (start) say("Demo started " + new Date(start).toLocaleTimeString() + ".");
  }

  $("btn-start").addEventListener("click", function () {
    try { sessionStorage.setItem(START_KEY, new Date().toISOString()); } catch (e) { /* ignore */ }
    showStart();
  });

  $("btn-reset").addEventListener("click", function () {
    var start = demoStart();
    if (!start) return;
    var when = new Date(start).toLocaleTimeString();
    if (!confirm("Delete every real response to this survey received since " + when + "?\nSample data is kept.")) return;
    post("/admin/demo/reset", { since: start })
      .then(function (data) {
        say("Removed " + data.deleted + " demo response(s). Ready to run again.");
        seen = null;
        refresh();
      })
      .catch(function (e) { say(e.message); });
  });

  $("btn-show").addEventListener("click", function () {
    if (!frame || !config.beaconOrigin) return;
    var intent = $("demo-intent").value.trim() || "general";
    // The loader inside Beacon accepts this only from the NPS origin (this page).
    frame.contentWindow.postMessage({ type: "nps:show", intent: intent }, config.beaconOrigin);
    say("Asked Beacon to show the survey (intent: " + intent + ").");
  });

  $("btn-sample").addEventListener("click", function () {
    if (!confirm("Load fictional sample responses into this survey? They are tagged “sample” and can be removed.")) return;
    post("/admin/demo/sample").then(function (data) {
      say("Loaded " + data.added + " sample responses.");
      refresh();
    }).catch(function (e) { say(e.message); });
  });

  $("btn-sample-remove").addEventListener("click", function () {
    if (!confirm("Remove all sample responses from this survey? Real responses are kept.")) return;
    post("/admin/demo/sample/delete").then(function (data) {
      say("Removed " + data.deleted + " sample responses.");
      refresh();
    }).catch(function (e) { say(e.message); });
  });

  if (surveySelect) surveySelect.addEventListener("change", function () { seen = null; refresh(); });
  $("opt-demo").addEventListener("change", refresh);
  $("opt-sort").addEventListener("change", refresh);

  showStart();
  refresh();
  setInterval(refresh, POLL_MS);
})();
