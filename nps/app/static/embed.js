(function () {
  "use strict";

  var config = JSON.parse(document.getElementById("nps-config").textContent);
  var form = document.getElementById("nps-form");
  var steps = {
    score: document.querySelector('[data-step="score"]'),
    comment: document.querySelector('[data-step="comment"]'),
    thanks: document.querySelector('[data-step="thanks"]'),
  };
  var comment = document.getElementById("nps-comment");
  var counter = document.querySelector(".counter");
  var errorBox = document.querySelector(".error");
  var submit = document.querySelector(".submit");
  var selected = null;

  // Standalone page (/s/<slug>): no host loader, so remember an anonymous id on this device.
  if (!config.respondentId) {
    var key = "bnps:rid";
    try { config.respondentId = localStorage.getItem(key) || ""; } catch (e) { /* private mode */ }
    if (!config.respondentId) {
      var bytes = new Uint8Array(12);
      if (window.crypto && window.crypto.getRandomValues) {
        window.crypto.getRandomValues(bytes);
      } else {
        for (var i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256);
      }
      config.respondentId = "r_" + Array.prototype.map.call(bytes, function (b) {
        return ("0" + b.toString(16)).slice(-2);
      }).join("");
      try { localStorage.setItem(key, config.respondentId); } catch (e) { /* ignore */ }
    }
  }

  function post(type, extra) {
    var message = Object.assign({ type: type }, extra || {});
    // Only non-sensitive UI events are sent; the loader checks our origin.
    if (window.parent !== window) window.parent.postMessage(message, "*");
  }

  function reportHeight() {
    post("nps:resize", { height: Math.ceil(document.documentElement.getBoundingClientRect().height) });
  }

  if ("ResizeObserver" in window) {
    new ResizeObserver(reportHeight).observe(document.body);
  }
  window.addEventListener("load", reportHeight);
  reportHeight();

  document.querySelectorAll(".score").forEach(function (button) {
    button.addEventListener("click", function () {
      selected = Number(button.getAttribute("data-score"));
      document.querySelectorAll(".score").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === button));
      });
      if (steps.comment.hidden) {
        steps.comment.hidden = false;
        comment.focus();
      }
      reportHeight();
    });
  });

  comment.addEventListener("input", function () {
    var left = 1000 - comment.value.length;
    counter.textContent = left < 200 ? left + " characters left" : "";
  });

  var dismiss = document.querySelector('[data-action="dismiss"]');
  if (dismiss) {
    dismiss.addEventListener("click", function () { post("nps:dismissed"); });
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") post("nps:dismissed");
  });

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
    submit.disabled = false;
    submit.textContent = "Retry";
    reportHeight();
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (selected === null) return;
    errorBox.hidden = true;
    submit.disabled = true;
    submit.textContent = "Sending…";

    var metadata = config.meta || null;
    try {
      var meta = new URLSearchParams(location.search).get("meta");
      if (meta) metadata = JSON.parse(meta);
    } catch (e) {
      /* keep config.meta */
    }

    fetch("/api/responses", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        survey: config.survey,
        intent: config.intent,
        score: selected,
        comment: comment.value,
        respondentId: config.respondentId,
        externalUserId: config.externalUserId,
        pageUrl: config.pageUrl,
        referrer: config.referrer,
        metadata: metadata,
      }),
    })
      .then(function (response) {
        if (response.status === 201 || response.status === 409) {
          // 409 means this person already answered: treat it as done.
          form.hidden = true;
          steps.thanks.hidden = false;
          steps.thanks.querySelector(".thanks").focus();
          reportHeight();
          post("nps:submitted");
          return;
        }
        return response
          .json()
          .catch(function () { return {}; })
          .then(function (body) {
            showError(body.error || "Something went wrong. Please try again.");
          });
      })
      .catch(function () {
        showError("Could not reach the server. Check your connection and retry.");
      });
  });
})();
