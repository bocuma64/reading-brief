(function () {
  "use strict";

  var SAVE_DEBOUNCE_MS = 700;
  var timers = {};

  function announce(container, message) {
    var status = container.querySelector('[data-role="save-status"]');
    if (status) status.textContent = message;
  }

  function patchState(paperId, fields, container) {
    return fetch("/api/paper-state/" + paperId, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(fields),
    })
      .then(function (resp) {
        if (!resp.ok) throw new Error("save failed");
        return resp.json();
      })
      .then(function (data) {
        announce(container, "Saved.");
        return data;
      })
      .catch(function () {
        announce(container, "Save failed. Your change is still in the field -- try again.");
      });
  }

  function postFeedback(paperId, feedback, container) {
    return fetch("/api/paper-state/" + paperId + "/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feedback: feedback }),
    })
      .then(function (resp) {
        if (!resp.ok) throw new Error("feedback failed");
        return resp.json();
      })
      .then(function () {
        announce(container, "Noted, thanks.");
      })
      .catch(function () {
        announce(container, "Could not record feedback.");
      });
  }

  // --- Autosave: notes, tags, summary ---

  document.addEventListener("input", function (evt) {
    var field = evt.target.closest("[data-field]");
    if (!field) return;
    var container = field.closest(".editable");
    if (!container) return;
    var paperId = container.getAttribute("data-paper-id");
    var fieldName = field.getAttribute("data-field");

    announce(container, "Saving…");

    var timerKey = paperId + ":" + fieldName;
    clearTimeout(timers[timerKey]);
    timers[timerKey] = setTimeout(function () {
      var value = field.value;
      var payload = {};

      if (fieldName === "tags") {
        payload.tags = value
          .split(",")
          .map(function (t) { return t.trim(); })
          .filter(Boolean);
      } else {
        payload[fieldName] = value;
      }

      patchState(paperId, payload, container).then(function () {
        if (fieldName === "tags") {
          var article = container.closest("article");
          var display = article && article.querySelector('[data-role="tags-display"]');
          if (display) {
            display.textContent = payload.tags.length ? payload.tags.join(", ") : "none yet";
          }
        }
      });
    }, SAVE_DEBOUNCE_MS);
  });

  // --- Buttons: save / read / feedback ---

  document.addEventListener("click", function (evt) {
    var button = evt.target.closest("[data-action]");
    if (button) {
      var container = button.closest(".editable");
      var paperId = container ? container.getAttribute("data-paper-id") : null;
      var action = button.getAttribute("data-action");

      if (action === "toggle-saved" || action === "toggle-read") {
        var pressed = button.getAttribute("aria-pressed") === "true";
        var next = !pressed;
        var field = action === "toggle-saved" ? "saved" : "read";
        var payload = {};
        payload[field] = next;

        button.setAttribute("aria-pressed", String(next));
        button.textContent =
          field === "saved"
            ? next ? "Saved ✓" : "Save"
            : next ? "Read ✓" : "Mark as read";

        patchState(paperId, payload, container);
        return;
      }

      if (action === "feedback") {
        postFeedback(paperId, button.getAttribute("data-feedback"), container);
        return;
      }
    }

    var pdfLink = evt.target.closest(".pdf-link");
    if (pdfLink) {
      handlePdfLinkClick(evt, pdfLink);
    }
  });

  // --- PDF open preference (remembered locally via localStorage) ---

  var PREF_KEY = "readingBrief.pdfOpenPreference";
  var select = document.getElementById("pdf-open-preference");

  function getPreference() {
    return localStorage.getItem(PREF_KEY) || "new-tab";
  }

  if (select) {
    select.value = getPreference();
    select.addEventListener("change", function () {
      localStorage.setItem(PREF_KEY, select.value);
    });
  }

  function handlePdfLinkClick(evt, link) {
    var pref = getPreference();
    var url = link.getAttribute("data-pdf-url") || link.href;

    if (pref === "same-tab") {
      return; // default browser navigation
    }

    evt.preventDefault();

    if (pref === "new-tab") {
      window.open(url, "_blank", "noopener");
      return;
    }

    if (pref === "embedded") {
      toggleEmbeddedPdf(link, url);
    }
  }

  function toggleEmbeddedPdf(link, url) {
    var article = link.closest("article");
    if (!article) return;
    var existing = article.querySelector(".pdf-embed-wrapper");
    if (existing) {
      existing.remove();
      return;
    }

    var wrapper = document.createElement("div");
    wrapper.className = "pdf-embed-wrapper";

    var iframe = document.createElement("iframe");
    iframe.className = "pdf-embed";
    iframe.src = url;
    iframe.title = "Embedded PDF viewer";

    var fallback = document.createElement("p");
    fallback.className = "basis-note";
    fallback.textContent = "If the embedded PDF does not load: ";
    var fallbackLink = document.createElement("a");
    fallbackLink.href = url;
    fallbackLink.target = "_blank";
    fallbackLink.rel = "noopener";
    fallbackLink.textContent = "open the PDF directly";
    fallback.appendChild(fallbackLink);

    wrapper.appendChild(iframe);
    wrapper.appendChild(fallback);
    link.closest("p").insertAdjacentElement("afterend", wrapper);
  }
})();
