/*
 * Cache observer for the Campus Notice Board laboratory.
 *
 * The page is served by Nginx with caching disabled. Every probe is a real
 * HTTP request to a public page. The result panel is built only from the
 * actual response status, headers and HTML returned by that request.
 */
(function () {
  "use strict";

  var pageHost = window.location.host;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function addRow(list, label, value, asCode) {
    var row = el("div", "kv__row");
    row.appendChild(el("dt", null, label));
    var dd = el("dd");
    if (asCode) {
      dd.appendChild(el("code", null, value));
    } else {
      dd.textContent = String(value);
    }
    row.appendChild(dd);
    list.appendChild(row);
  }

  function pill(text, kind) {
    return el("span", "status-pill status-pill--" + kind, text);
  }

  function cacheKind(cacheStatus) {
    if (cacheStatus === "HIT") {
      return "ok";
    }
    if (cacheStatus === "MISS") {
      return "info";
    }
    return "muted";
  }

  function hostOf(url) {
    try {
      return new URL(url, window.location.origin).host;
    } catch (error) {
      return "";
    }
  }

  /*
   * Open-source Nginx does not send an Age header for cached responses.
   * The age of a response is therefore calculated from two real headers:
   * Date (when Nginx sent the response) and X-Rendered-At (when Flask
   * generated the page). For a cached HIT the difference keeps growing.
   */
  function secondsSinceRender(renderedHeader, dateHeader) {
    if (!renderedHeader || !dateHeader) {
      return null;
    }
    var iso = renderedHeader.trim().replace(" UTC", "Z").replace(" ", "T");
    var rendered = Date.parse(iso);
    var sent = Date.parse(dateHeader);
    if (isNaN(rendered) || isNaN(sent)) {
      return null;
    }
    var seconds = Math.round((sent - rendered) / 1000);
    return seconds >= 0 ? seconds : null;
  }

  /*
   * Build a short interpretation from the real response values. Nothing here
   * is hard-coded: every branch depends on the status, headers and HTML that
   * were just received.
   */
  function interpret(result) {
    if (result.status >= 400) {
      return {
        kind: "danger",
        text: "Error response (" + result.status + "). A visitor requesting this page would not receive the expected content."
      };
    }
    if (result.canonical && hostOf(result.canonical) !== pageHost) {
      return {
        kind: "danger",
        text: "Modified response. The page is served with status " + result.status +
          ", but its permanent link points to " + hostOf(result.canonical) +
          " instead of " + pageHost + "."
      };
    }
    if (result.cacheStatus === "HIT") {
      return {
        kind: "ok",
        text: "Legitimate page served from the Nginx cache. The stored copy was reused without contacting Flask."
      };
    }
    if (result.cacheStatus === "MISS") {
      return {
        kind: "info",
        text: "Legitimate page rendered by Flask (cache MISS). This response is now stored by Nginx for the cache TTL."
      };
    }
    return {
      kind: "muted",
      text: "Response received. Cache status: " + result.cacheStatus + "."
    };
  }

  function renderError(container, message) {
    container.replaceChildren();
    container.appendChild(el("p", "interpretation interpretation--danger", message));
  }

  async function probe(card) {
    var target = card.getAttribute("data-target");
    var container = card.querySelector("[data-probe-result]");
    var button = card.querySelector(".probe-button");

    button.disabled = true;
    container.replaceChildren(el("p", "probe-empty", "Sending a real request to " + target + " ..."));

    var response;
    var html;
    try {
      // cache: "no-store" keeps the browser HTTP cache out of the way. The
      // request itself still passes through Nginx and its server-side cache.
      response = await fetch(target, {
        method: "GET",
        cache: "no-store",
        credentials: "omit",
        headers: { "Accept": "text/html" }
      });
      html = await response.text();
    } catch (error) {
      renderError(container, "Request failed: " + error.message);
      button.disabled = false;
      return;
    }

    var doc = new DOMParser().parseFromString(html, "text/html");
    var headingNode = doc.querySelector("h1");
    var canonicalNode = doc.querySelector("#canonical-link");
    var requestUrlNode = doc.querySelector("#request-url");
    var renderedNode = doc.querySelector("#rendered-at");

    var result = {
      status: response.status,
      statusText: response.statusText || "",
      cacheStatus: response.headers.get("X-Cache-Status") || "not set",
      cacheControl: response.headers.get("Cache-Control") || "not set",
      renderedHeader: response.headers.get("X-Rendered-At") || "not set",
      date: response.headers.get("Date") || "not set",
      labMode: response.headers.get("X-Lab-Mode") || "not set",
      heading: headingNode ? headingNode.textContent.trim() : "(no heading found)",
      canonical: canonicalNode ? canonicalNode.textContent.trim() : "",
      requestUrl: requestUrlNode ? requestUrlNode.textContent.trim() : "",
      renderedHtml: renderedNode ? renderedNode.textContent.trim() : ""
    };

    container.replaceChildren();

    var pills = el("div", "probe-pills");
    pills.appendChild(pill("HTTP " + result.status, result.status >= 400 ? "danger" : "ok"));
    pills.appendChild(pill("Cache: " + result.cacheStatus, cacheKind(result.cacheStatus)));
    container.appendChild(pills);

    var age = secondsSinceRender(result.renderedHeader, result.date);

    var list = el("dl", "kv kv--result");
    addRow(list, "HTTP status", result.status + (result.statusText ? " " + result.statusText : ""), false);
    addRow(list, "Cache status", result.cacheStatus, true);
    addRow(list, "Response age (computed)", age !== null ? age + " s after render" : "not available", false);
    addRow(list, "Cache-Control", result.cacheControl, true);
    addRow(list, "X-Rendered-At", result.renderedHeader, true);
    addRow(list, "Response Date", result.date, false);
    addRow(list, "X-Lab-Mode", result.labMode, true);
    addRow(list, "Page heading", result.heading, false);
    if (result.status < 400) {
      addRow(list, "Permanent link in HTML", result.canonical || "(not found)", true);
    } else if (result.requestUrl) {
      addRow(list, "Requested URL in HTML", result.requestUrl, true);
    }
    addRow(list, "Rendered at (HTML)", result.renderedHtml || "(not found)", true);
    container.appendChild(list);

    var verdict = interpret(result);
    container.appendChild(el("p", "interpretation interpretation--" + verdict.kind, verdict.text));

    var details = el("details", "raw-headers");
    details.appendChild(el("summary", null, "Raw response headers"));
    var lines = [];
    response.headers.forEach(function (value, name) {
      lines.push(name + ": " + value);
    });
    details.appendChild(el("pre", null, lines.join("\n")));
    container.appendChild(details);

    button.disabled = false;
  }

  document.querySelectorAll("[data-probe-card]").forEach(function (card) {
    var button = card.querySelector(".probe-button");
    if (button) {
      button.addEventListener("click", function () {
        probe(card);
      });
    }
  });

  var probeAll = document.getElementById("probe-all");
  if (probeAll) {
    probeAll.addEventListener("click", async function () {
      var cards = document.querySelectorAll("[data-probe-card]");
      for (var i = 0; i < cards.length; i += 1) {
        await probe(cards[i]);
      }
    });
  }
})();
