// Copy-to-clipboard buttons: <button data-copy="text">. The text is never shown on screen.
(function () {
  "use strict";

  function fallbackCopy(text) {
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    area.remove();
    return ok ? Promise.resolve() : Promise.reject(new Error("copy failed"));
  }

  document.querySelectorAll("[data-copy]").forEach(function (button) {
    var label = button.textContent;
    var status = button.parentElement && button.parentElement.querySelector('[role="status"]');
    button.addEventListener("click", function () {
      var text = button.getAttribute("data-copy");
      var copy = navigator.clipboard && window.isSecureContext
        ? navigator.clipboard.writeText(text)
        : fallbackCopy(text);
      copy
        .then(function () {
          button.textContent = "Copied ✓";
          if (status) status.textContent = "Install code copied. Paste it into your site's HTML.";
        })
        .catch(function () {
          if (status) status.textContent = "Couldn't copy automatically. Try again or use a different browser.";
        })
        .then(function () { setTimeout(function () { button.textContent = label; }, 2000); });
    });
  });
})();
