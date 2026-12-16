/*
 * Cache observer.
 *
 * Every probe is a real HTTP request to a public page through Nginx. The
 * result table is built only from the response status, headers and HTML that
 * come back from that request.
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

  function status(text, kind) {
    return el("span", "status-pill status-pill--" + kind, text);
  }

  function statusKind(code) {
    return code >= 400 ? "bad" : "ok";
  }

  function cacheKind(cacheStatus) {
    if (cacheStatus === "HIT") {
      return "ok";
    }
    if (cacheStatus === "MISS") {
      return "warn";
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

  /* Nginx does not send Age, so compute it from Date and X-Rendered-At. */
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

  function addRow(tbody, label, value, asCode) {
    var tr = el("tr");
    tr.appendChild(el("th", null, label));
    var td = el("td");
    if (value instanceof Node) {
      td.appendChild(value);
    } else if (asCode) {
      td.appendChild(el("code", null, value));
    } else {
      td.textContent = String(value);
    }
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  function interpret(result) {
    if (result.status >= 400) {
      return { kind: "bad", text: "Error response. The page is not available to visitors." };
    }
    if (result.canonical && hostOf(result.canonical) !== pageHost) {
      return {
        kind: "bad",
        text: "Modified page. The permanent link points to " + hostOf(result.canonical) +
          " instead of " + pageHost + "."
      };
    }
    if (result.cacheStatus === "HIT") {
      return { kind: "ok", text: "Cached copy served by Nginx. Page content is legitimate." };
    }
    if (result.cacheStatus === "MISS") {
      return { kind: "muted", text: "Rendered by Flask (cache miss). The response is now cached for the TTL." };
    }
    return { kind: "muted", text: "Response received. Cache status: " + result.cacheStatus + "." };
  }

  async function probe(card) {
    var target = card.getAttribute("data-target");
    var container = card.querySelector("[data-probe-result]");
    var button = card.querySelector(".probe-button");

    button.disabled = true;
    container.replaceChildren(el("p", "empty", "Requesting " + target + " ..."));

    var response;
    var html;
    try {
      response = await fetch(target, {
        method: "GET",
        cache: "no-store",
        credentials: "omit",
        headers: { "Accept": "text/html" }
      });
      html = await response.text();
    } catch (error) {
      container.replaceChildren(el("p", "verdict verdict--bad", "Request failed: " + error.message));
      button.disabled = false;
      return;
    }

    var doc = new DOMParser().parseFromString(html, "text/html");
    var headingNode = doc.querySelector("h1");
    var canonicalNode = doc.querySelector("#canonical-link");
    var requestUrlNode = doc.querySelector("#request-url");

    var result = {
      status: response.status,
      statusText: response.statusText || "",
      cacheStatus: response.headers.get("X-Cache-Status") || "not set",
      cacheControl: response.headers.get("Cache-Control") || "not set",
      renderedHeader: response.headers.get("X-Rendered-At") || "not set",
      date: response.headers.get("Date") || "not set",
      labMode: response.headers.get("X-Lab-Mode") || "not set",
      heading: headingNode ? headingNode.textContent.trim() : "(no heading)",
      canonical: canonicalNode ? canonicalNode.textContent.trim() : "",
      requestUrl: requestUrlNode ? requestUrlNode.textContent.trim() : ""
    };

    var age = secondsSinceRender(result.renderedHeader, result.date);

    container.replaceChildren();
    var table = el("table", "data result");
    var tbody = el("tbody");
    addRow(tbody, "Status", status(result.status + (result.statusText ? " " + result.statusText : ""), statusKind(result.status)));
    addRow(tbody, "Cache", status(result.cacheStatus, cacheKind(result.cacheStatus)));
    addRow(tbody, "Age", age !== null ? age + " s after render" : "n/a");
    addRow(tbody, "Cache-Control", result.cacheControl, true);
    addRow(tbody, "Rendered at", result.renderedHeader, true);
    addRow(tbody, "Response date", result.date);
    addRow(tbody, "Lab mode", result.labMode, true);
    addRow(tbody, "Heading", result.heading);
    if (result.status < 400) {
      addRow(tbody, "Permanent link", result.canonical || "(not found)", true);
    } else {
      addRow(tbody, "Requested URL", result.requestUrl || "(not found)", true);
    }
    table.appendChild(tbody);
    container.appendChild(table);

    var verdict = interpret(result);
    container.appendChild(el("p", "verdict verdict--" + verdict.kind, verdict.text));

    var details = el("details", "headers");
    details.appendChild(el("summary", null, "Response headers"));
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
