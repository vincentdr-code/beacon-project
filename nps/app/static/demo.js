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
    { tab: $("tab-audience"), panel: $("panel-audience") },
  ];

  function select(index) {
    tabs.forEach(function (t, i) {
      var active = i === index;
      t.tab.setAttribute("aria-selected", String(active));
      // Hide with CSS rather than removing, so the Beacon iframe keeps its state.
      t.panel.hidden = !active;
    });
    if (index >= 1) refresh();
  }

  tabs.forEach(function (t, i) {
    t.tab.addEventListener("click", function () { select(i); });
  });

  document.addEventListener("keydown", function (event) {
    var tag = (event.target && event.target.tagName) || "";
    if (/INPUT|SELECT|TEXTAREA/.test(tag) || event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.key === "1") select(0);
    if (event.key === "2") select(1);
    if (event.key === "3") select(2);
    if (event.key === "f" || event.key === "F") toggleFullscreen();
  });

  function toggleFullscreen() {
    try {
      if (document.fullscreenElement) document.exitFullscreen();
      else document.documentElement.requestFullscreen();
    } catch (e) { /* not supported */ }
  }
  $("btn-fullscreen").addEventListener("click", toggleFullscreen);

  // ---- presenter effects -------------------------------------------------------
  var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function toast(text) {
    var el = document.createElement("div");
    el.className = "toast";
    el.textContent = text;
    $("toasts").appendChild(el);
    setTimeout(function () { el.remove(); }, 4200);
  }

  function confetti() {
    if (reducedMotion) return;
    var colors = ["#15803d", "#a16207", "#171717", "#b42318", "#2563eb"];
    for (var i = 0; i < 60; i++) {
      var piece = document.createElement("span");
      piece.className = "confetti";
      piece.style.left = Math.random() * 100 + "vw";
      piece.style.background = colors[i % colors.length];
      piece.style.animationDelay = Math.random() * 0.4 + "s";
      piece.style.animationDuration = 1.4 + Math.random() * 1.2 + "s";
      document.body.appendChild(piece);
      setTimeout(function (p) { return function () { p.remove(); }; }(piece), 3200);
    }
  }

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
  function npsColor(nps) {
    if (nps === null || nps === undefined) return "var(--line)";
    return nps >= 30 ? "var(--promoter)" : nps >= 0 ? "var(--passive)" : "var(--detractor)";
  }

  function signed(n) {
    return n === null || n === undefined ? "–" : (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n);
  }

  function renderInsight(data) {
    var headline = $("headline");
    var basis = $("headline-basis");
    headline.textContent = "";
    if (data.headline) {
      var h = data.headline;
      var words = h.text.split(String(Math.abs(h.delta)));
      headline.append(words[0]);
      var strong = document.createElement("strong");
      strong.textContent = Math.abs(h.delta);
      headline.append(strong, words.slice(1).join(String(Math.abs(h.delta))));
      basis.textContent =
        "NPS " + signed(h.with_contacts) + " with contacts vs " + signed(h.without_contacts) +
        " without · " + h.basis;
    } else {
      headline.textContent = "Collecting responses…";
      basis.textContent = "Needs at least 3 responses with contacts and 3 without.";
    }

    var outcomes = $("outcomes");
    outcomes.textContent = "";
    var ORDER = ["search_with_contacts", "search_no_contacts", "search_no_results"];
    var rank = function (b) { var i = ORDER.indexOf(b.intent); return i === -1 ? ORDER.length : i; };
    data.breakdown.slice().sort(function (a, b) { return rank(a) - rank(b); }).forEach(function (b) {
      var row = document.createElement("div");
      row.className = "div-row";
      row.setAttribute("role", "listitem");
      var name = document.createElement("div");
      name.className = "name";
      name.textContent = b.label;
      var small = document.createElement("small");
      small.textContent = b.count + " response" + (b.count === 1 ? "" : "s");
      name.appendChild(small);
      var track = document.createElement("div");
      track.className = "div-track";
      var bar = document.createElement("span");
      bar.className = "div-bar";
      var nps = b.nps || 0;
      var width = Math.abs(nps) / 2;
      bar.style.left = (nps >= 0 ? 50 : 50 - width) + "%";
      bar.style.width = width + "%";
      bar.style.background = npsColor(b.nps);
      track.appendChild(bar);
      var val = document.createElement("div");
      val.className = "val";
      val.textContent = signed(b.nps);
      row.append(name, track, val);
      outcomes.appendChild(row);
    });

    var trend = $("trend");
    trend.textContent = "";
    (data.trend || []).forEach(function (w) {
      var col = document.createElement("div");
      col.className = "wk";
      col.setAttribute("role", "listitem");
      col.title = w.week_start + " to " + w.week_end + ": " + w.count + " responses";
      var v = document.createElement("span");
      v.className = "v";
      v.textContent = signed(w.nps);
      var up = document.createElement("div");
      up.className = "up";
      var down = document.createElement("div");
      down.className = "down";
      var bar = document.createElement("span");
      bar.className = "bar";
      bar.style.background = npsColor(w.nps);
      bar.style.height = Math.abs(w.nps || 0) + "%";
      (w.nps !== null && w.nps < 0 ? down : up).appendChild(bar);
      var d = document.createElement("span");
      d.className = "d";
      d.textContent = new Date(w.week_start + "T00:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" });
      col.append(v, up, down, d);
      trend.appendChild(col);
    });
  }

  function renderMarkets(data) {
    var markets = $("markets");
    markets.textContent = "";
    (data.markets || []).forEach(function (m) {
      var row = document.createElement("div");
      row.className = "div-row";
      row.setAttribute("role", "listitem");
      var name = document.createElement("div");
      name.className = "name";
      name.textContent = m.label;
      var small = document.createElement("small");
      small.textContent = m.count + " responses";
      name.appendChild(small);
      var track = document.createElement("div");
      track.className = "div-track";
      var bar = document.createElement("span");
      bar.className = "div-bar";
      var width = Math.abs(m.nps || 0) / 2;
      bar.style.left = ((m.nps || 0) >= 0 ? 50 : 50 - width) + "%";
      bar.style.width = width + "%";
      bar.style.background = npsColor(m.nps);
      track.appendChild(bar);
      var val = document.createElement("div");
      val.className = "val";
      val.textContent = signed(m.nps);
      row.append(name, track, val);
      markets.appendChild(row);
    });
    $("markets-empty").hidden = (data.markets || []).length > 0;
  }

  function renderAudienceState(data) {
    var state = $("audience-state");
    if (!state) return;
    if (data.audience_url) $("audience-url").textContent = data.audience_url.replace(/^https?:\/\//, "");
    if (data.audience_until) {
      state.textContent = "Voting open until " + new Date(data.audience_until).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
      state.classList.add("on");
    } else {
      state.textContent = "Audience mode off";
      state.classList.remove("on");
    }
  }

  function renderAudience(data) {
    var s = data.summary;
    document.querySelector('[data-aud="nps"]').textContent = signed(s.nps);
    document.querySelector('[data-aud="count"]').textContent = s.count;
    ["promoter", "passive", "detractor"].forEach(function (k) {
      document.querySelector('[data-aud-bar="' + k + '"]').style.width = (s[k + "_pct"] || 0) + "%";
    });
    var feed = $("audience-feed");
    feed.textContent = "";
    data.responses.slice(0, 8).forEach(function (r) {
      var li = document.createElement("li");
      var badge = document.createElement("span");
      badge.className = "badge bg-" + r.category;
      badge.textContent = r.score;
      var text = document.createElement("span");
      text.textContent = r.comment || "No comment";
      if (!r.comment) text.className = "muted";
      li.append(badge, text);
      feed.appendChild(li);
    });
  }

  function render(data) {
    renderInsight(data);
    renderMarkets(data);
    renderAudienceState(data);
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
      cell(tr, b.label);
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
      if (r.outcome) {
        var outcome = document.createElement("div");
        outcome.className = "outcome small muted";
        outcome.textContent = r.outcome;
        comment.appendChild(outcome);
      }
      var intent = cell(tr, r.label || r.intent);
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
    if (seen && fresh.length) {
      say("New response: score " + fresh[0].score + ".");
      fresh.slice(0, 3).forEach(function (r) {
        toast("New " + r.score + " · " + (r.label || r.intent));
      });
      if (fresh.some(function (r) { return r.score >= 9; })) confetti();
    }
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

    if ($("audience-feed")) {
      var audience = new URLSearchParams({ survey: surveySelect.value, intent: "live_audience", sort: "newest" });
      fetch("/admin/demo/data?" + audience.toString(), { credentials: "same-origin" })
        .then(function (r) { return r.ok && !r.redirected ? r.json() : Promise.reject(); })
        .then(renderAudience)
        .catch(function () { /* keep last */ });
    }
  }

  function setAudience(hours) {
    post("/admin/demo/audience", { hours: String(hours) })
      .then(function (data) {
        renderAudienceState({ audience_until: data.audience_until });
        say(data.audience_until ? "Voting is open." : "Voting closed.");
      })
      .catch(function (e) { say(e.message); });
  }
  if ($("btn-audience-on")) {
    $("btn-audience-on").addEventListener("click", function () { setAudience(2); });
    $("btn-audience-off").addEventListener("click", function () { setAudience(0); });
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
    // Blank intent = let Beacon use what its last search returned.
    var intent = $("demo-intent").value.trim();
    // The loader inside Beacon accepts this only from the NPS origin (this page).
    frame.contentWindow.postMessage({ type: "nps:show", intent: intent }, config.beaconOrigin);
    say(intent ? "Asked Beacon to show the survey (intent: " + intent + ")." : "Asked Beacon to show the survey for its last search.");
  });

  $("btn-sample").addEventListener("click", function () {
    if (!confirm("Load fictional sample responses into this survey? They are tagged “sample” and can be removed.")) return;
    post("/admin/demo/sample").then(function (data) {
      say("Loaded " + data.added + " sample responses.");
      seen = null;
      refresh();
    }).catch(function (e) { say(e.message); });
  });

  $("btn-sample-remove").addEventListener("click", function () {
    if (!confirm("Remove all sample responses from this survey? Real responses are kept.")) return;
    post("/admin/demo/sample/delete").then(function (data) {
      say("Removed " + data.deleted + " sample responses.");
      seen = null;
      refresh();
    }).catch(function (e) { say(e.message); });
  });

  // ---- AI themes -------------------------------------------------------------
  function renderThemes(data) {
    var box = $("themes");
    box.textContent = "";
    if (!data.groups.length) {
      $("themes-status").textContent = "No comments to summarize yet.";
      return;
    }
    $("themes-status").textContent =
      "AI summary of " + data.analyzed + " comments. Check before quoting.";
    data.groups.forEach(function (g) {
      var group = document.createElement("div");
      group.className = "theme-group";
      var h = document.createElement("h3");
      h.textContent = g.outcome;
      group.appendChild(h);
      g.themes.forEach(function (t) {
        var item = document.createElement("div");
        item.className = "theme";
        var title = document.createElement("div");
        title.className = "theme-title";
        title.textContent = t.title + " · " + t.count + " comment" + (t.count === 1 ? "" : "s");
        var summary = document.createElement("p");
        summary.textContent = t.summary;
        item.append(title, summary);
        t.quotes.forEach(function (q) {
          var quote = document.createElement("blockquote");
          quote.textContent = "“" + q + "”";
          item.appendChild(quote);
        });
        group.appendChild(item);
      });
      box.appendChild(group);
    });
  }

  $("btn-themes").addEventListener("click", function () {
    var button = $("btn-themes");
    button.disabled = true;
    $("themes-status").textContent = "Reading the comments… this can take up to a minute.";
    post("/admin/demo/themes", { demo: $("opt-demo").checked ? "1" : "0" })
      .then(renderThemes)
      .catch(function (e) { $("themes-status").textContent = e.message; })
      .then(function () { button.disabled = false; });
  });

  if (surveySelect) surveySelect.addEventListener("change", function () {
    seen = null;
    if ($("audience-qr")) $("audience-qr").src = "/admin/demo/qr.svg?survey=" + encodeURIComponent(surveySelect.value);
    refresh();
  });
  $("opt-demo").addEventListener("change", refresh);
  $("opt-sort").addEventListener("change", refresh);

  showStart();
  refresh();
  setInterval(refresh, POLL_MS);
})();
