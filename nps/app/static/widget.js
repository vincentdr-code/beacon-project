/*!
 * Beacon NPS loader. Embed with:
 *   <script src="https://NPS-HOST/widget.js" data-survey="survey-slug" data-intent="signup" async></script>
 * Optional: data-user-id, data-auto="false" (then call window.BeaconNPS.show({ intent })).
 * Runs on the host page, so it must never throw and never touch host styles.
 */
(function () {
  "use strict";

  var DAY = 24 * 60 * 60 * 1000;
  var DONE_DAYS = 30;
  var DISMISS_DAYS = 7;
  var MOBILE_MAX = 640;

  try {
    var existing = window.BeaconNPS;
    if (existing && existing.__loaded) return;

    var script =
      document.currentScript ||
      document.querySelector('script[src*="widget.js"][data-survey]');
    if (!script) return;

    var origin = new URL(script.src, location.href).origin;
    var survey = script.getAttribute("data-survey") || "";
    var defaultIntent = script.getAttribute("data-intent") || "general";
    var userId = script.getAttribute("data-user-id") || "";
    var auto = script.getAttribute("data-auto") !== "false";
    if (!survey) return;

    var container = null;
    var frame = null;
    // Latest context reported by the host (e.g. what the user's last search returned).
    var context = {};

    var store = {
      get: function (key) {
        try { return window.localStorage.getItem(key); } catch (e) { return null; }
      },
      set: function (key, value) {
        try { window.localStorage.setItem(key, value); } catch (e) { /* private mode */ }
      },
    };

    function respondentId() {
      var id = store.get("bnps:rid");
      if (!id) {
        var bytes = new Uint8Array(12);
        (window.crypto || {}).getRandomValues
          ? window.crypto.getRandomValues(bytes)
          : bytes.forEach(function (_, i) { bytes[i] = Math.floor(Math.random() * 256); });
        id = "r_" + Array.prototype.map.call(bytes, function (b) {
          return ("0" + b.toString(16)).slice(-2);
        }).join("");
        store.set("bnps:rid", id);
      }
      return id;
    }

    function recentlyMarked(kind, days) {
      var at = Number(store.get("bnps:" + kind + ":" + survey) || 0);
      return at && Date.now() - at < days * DAY;
    }

    function mark(kind) {
      store.set("bnps:" + kind + ":" + survey, String(Date.now()));
    }

    function isMobile() {
      return window.innerWidth <= MOBILE_MAX;
    }

    function place() {
      if (!container) return;
      var s = container.style;
      if (isMobile()) {
        s.left = "0"; s.right = "0"; s.bottom = "0"; s.width = "100%";
      } else {
        s.left = "auto"; s.right = "20px"; s.bottom = "20px"; s.width = "440px";
      }
    }

    function hide() {
      if (container && container.parentNode) container.parentNode.removeChild(container);
      container = null;
      frame = null;
    }

    function setContext(next) {
      next = next || {};
      context = {
        intent: typeof next.intent === "string" ? next.intent : undefined,
        meta: next.meta && typeof next.meta === "object" ? next.meta : undefined,
      };
    }

    function show(options) {
      // Explicit options win, then the host's latest context, then data-intent.
      options = Object.assign({}, options || {});
      if (!options.intent) options.intent = context.intent;
      if (!options.meta) options.meta = context.meta;
      if (container) return;
      if (!options.force && (recentlyMarked("done", DONE_DAYS) || recentlyMarked("dismiss", DISMISS_DAYS))) {
        return;
      }
      var params = new URLSearchParams({
        survey: survey,
        intent: options.intent || defaultIntent,
        rid: respondentId(),
        uid: options.userId || userId,
        page: location.href,
        ref: document.referrer || "",
      });
      if (options.meta) {
        try { params.set("meta", JSON.stringify(options.meta)); } catch (e) { /* ignore */ }
      }

      container = document.createElement("div");
      container.setAttribute("data-beacon-nps", "");
      var s = container.style;
      s.position = "fixed";
      s.zIndex = "2147483646";
      s.maxWidth = "100%";
      s.height = "0";
      s.overflow = "hidden";
      s.border = "0";
      s.margin = "0";
      s.padding = "0";
      s.background = "transparent";

      frame = document.createElement("iframe");
      frame.src = origin + "/embed?" + params.toString();
      frame.title = "Feedback survey";
      frame.setAttribute("scrolling", "no");
      var f = frame.style;
      f.width = "100%";
      f.height = "100%";
      f.border = "0";
      f.display = "block";
      f.background = "transparent";
      f.colorScheme = "normal";

      container.appendChild(frame);
      place();
      document.body.appendChild(container);
    }

    window.addEventListener("message", function (event) {
      try {
        if (event.origin !== origin || !frame || event.source !== frame.contentWindow) return;
        var data = event.data || {};
        if (data.type === "nps:resize" && container) {
          var height = Math.min(Math.max(Number(data.height) || 0, 0), window.innerHeight);
          container.style.height = height + "px";
        } else if (data.type === "nps:submitted") {
          mark("done");
          setTimeout(hide, 2500);
        } else if (data.type === "nps:dismissed") {
          mark("dismiss");
          hide();
        }
      } catch (e) { /* never break the host page */ }
    });

    // The NPS admin demo console frames the host site and can ask it to show the survey.
    // Accepted only from the NPS origin, and only from the window directly framing this page.
    window.addEventListener("message", function (event) {
      try {
        var data = event.data || {};
        if (data.type !== "nps:show") return;
        if (event.origin !== origin || window.parent === window || event.source !== window.parent) {
          return;
        }
        hide();
        // A blank intent means "use the host's latest context".
        var intent = typeof data.intent === "string" && data.intent.trim() ? data.intent.trim() : undefined;
        show({ intent: intent, force: true });
      } catch (e) { /* ignore */ }
    });

    window.addEventListener("resize", function () {
      try { place(); } catch (e) { /* ignore */ }
    });

    var api = { __loaded: true, show: show, hide: hide, setContext: setContext };
    var queued = existing && Array.isArray(existing.q) ? existing.q : [];
    window.BeaconNPS = api;

    function start() {
      queued.forEach(function (call) {
        try { api[call[0]] && api[call[0]].apply(null, call.slice(1)); } catch (e) { /* ignore */ }
      });
      if (auto) show({});
    }

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", start);
    } else {
      start();
    }
  } catch (e) {
    if (window.console && console.warn) console.warn("[BeaconNPS] disabled:", e);
  }
})();
