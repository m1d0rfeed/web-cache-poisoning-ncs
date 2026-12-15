#!/usr/bin/env python3
"""Render the architecture and attack-flow diagrams for the project.

The script uses matplotlib only (no external services) and writes PNG files
into ``docs/architecture/``. Every diagram shares the same small visual
language so that the report and the README look consistent.

Usage:
    python3 docs/architecture/render_diagrams.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent

# Palette (matches app/static/css/style.css)
BG = "#f4f2ec"
PAPER = "#fffdf9"
INK = "#1b1f1c"
INK_SOFT = "#343a35"
MUTED = "#5f665f"
LINE = "#c8c2b2"
ACCENT = "#1f4a43"
ACCENT_SOFT = "#e7efec"
AMBER = "#855312"
AMBER_BG = "#f7ecd9"
AMBER_LINE = "#e2caa2"
GREEN = "#1c5b41"
GREEN_BG = "#e3efe7"
GREEN_LINE = "#bcd8c7"
RED = "#8a2c23"
RED_BG = "#f7e5e2"
RED_LINE = "#e6c2bc"
BLUE = "#27486b"
BLUE_BG = "#e8eef5"
BLUE_LINE = "#c3d3e4"

FONT = "DejaVu Sans"
MONO = "DejaVu Sans Mono"
PT = 10.0 / 72.0  # one point in canvas units (canvas is 10 inches wide)


def new_canvas():
    fig = plt.figure(figsize=(10, 6.25), dpi=180)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 62.5)
    ax.axis("off")
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    return fig, ax


def line_h(size, spacing=1.36):
    return size * spacing * PT


def box(
    ax,
    x,
    y,
    w,
    h,
    title,
    lines=(),
    mono=(),
    fill=PAPER,
    edge=LINE,
    tcolor=INK,
    bcolor=INK_SOFT,
    mcolor=INK,
    lw=1.25,
    title_size=10.8,
    body_size=8.9,
    mono_size=8.2,
    align="center",
    dashed=False,
    valign="center",
):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0,rounding_size=0.9",
        linewidth=lw,
        edgecolor=edge,
        facecolor=fill,
        linestyle=(0, (4, 2.5)) if dashed else "solid",
        zorder=3,
    )
    ax.add_patch(patch)

    t_h = line_h(title_size, 1.22)
    b_h = line_h(body_size, 1.36) * len(lines)
    m_h = line_h(mono_size, 1.4) * len(mono)
    gap = 0.55 * PT
    total = t_h + (gap if (lines or mono) else 0) + b_h + (gap if (lines and mono) else 0) + m_h
    if valign == "top":
        top = y + h - 0.95
    else:
        top = y + h - max((h - total) / 2.0, 0.85)

    tx = x + w / 2.0 if align == "center" else x + 1.6
    ha = "center" if align == "center" else "left"

    cy = top
    for part in title.split("\n"):
        ax.text(tx, cy, part, ha=ha, va="top", fontsize=title_size, fontweight="bold",
                color=tcolor, family=FONT, zorder=4)
        cy -= line_h(title_size, 1.22)
    if lines or mono:
        cy -= gap
    for ln in lines:
        ax.text(tx, cy, ln, ha=ha, va="top", fontsize=body_size, color=bcolor,
                family=FONT, zorder=4)
        cy -= line_h(body_size, 1.36)
    if mono:
        if lines:
            cy -= gap
        for ln in mono:
            ax.text(tx, cy, ln, ha=ha, va="top", fontsize=mono_size, color=mcolor,
                    family=MONO, zorder=4)
            cy -= line_h(mono_size, 1.4)
    return patch


def arrow(ax, p1, p2, label=None, color=MUTED, lw=1.5, rad=0.0, style="-|>",
          fontsize=8.0, label_color=INK_SOFT, label_offset=(0, 0), dashed=False,
          ha="center", va="center", label_bg=True):
    ax.add_patch(
        FancyArrowPatch(
            p1, p2,
            arrowstyle=style,
            mutation_scale=11,
            linewidth=lw,
            color=color,
            connectionstyle=f"arc3,rad={rad}",
            linestyle=(0, (4, 2.5)) if dashed else "solid",
            shrinkA=0, shrinkB=0, zorder=2,
        )
    )
    if label:
        lx = (p1[0] + p2[0]) / 2.0 + label_offset[0]
        ly = (p1[1] + p2[1]) / 2.0 + label_offset[1]
        bbox = dict(boxstyle="round,pad=0.25", fc=BG, ec="none", alpha=0.95) if label_bg else None
        ax.text(lx, ly, label, ha=ha, va=va, fontsize=fontsize, color=label_color,
                family=FONT, zorder=5, bbox=bbox, linespacing=1.2)


def chip(ax, cx, cy, text, fill=ACCENT_SOFT, edge=ACCENT, color=ACCENT, fontsize=8.4, weight="bold"):
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fontsize, color=color,
            family=FONT, fontweight=weight, zorder=6,
            bbox=dict(boxstyle="round,pad=0.45", fc=fill, ec=edge, lw=1.0))


def save(fig, name):
    path = OUT_DIR / name
    fig.savefig(path, dpi=180, facecolor=BG)
    plt.close(fig)
    print("wrote", path)


# ---------------------------------------------------------------------------
# 1. System architecture
# ---------------------------------------------------------------------------


def diagram_architecture():
    fig, ax = new_canvas()

    # Host boundary
    host = FancyBboxPatch((1.5, 1.5), 97, 59.5, boxstyle="round,pad=0,rounding_size=1.4",
                          linewidth=1.2, edgecolor=LINE, facecolor="#f8f6f0",
                          linestyle=(0, (6, 3)), zorder=0)
    ax.add_patch(host)
    ax.text(3.2, 59.3, "Kali Linux VM  ·  Docker Compose project: web-cache-poisoning-ncs",
            ha="left", va="top", fontsize=9.2, color=MUTED, family=FONT, fontweight="bold", zorder=1)
    ax.text(96.8, 59.3, "everything runs locally", ha="right", va="top", fontsize=8.2,
            color=MUTED, family=FONT, zorder=1)

    # Clients
    box(ax, 4, 35, 19.5, 18, "Local clients",
        lines=["Browser: visitor,", "lab observer (/lab)", "cURL · tests & scripts", "Burp Suite: manual"],
        fill=BLUE_BG, edge=BLUE_LINE, tcolor=BLUE)
    ax.text(13.75, 32.2, "http://127.0.0.1:8088", ha="center", va="center", fontsize=7.6,
            color=ACCENT, family=MONO, fontweight="bold", zorder=4)
    ax.text(13.75, 30.1, "host loopback only", ha="center", va="center", fontsize=7.4,
            color=MUTED, family=FONT, zorder=4)
    box(ax, 4, 10, 19.5, 15, "No external traffic",
        lines=["All laboratory requests", "stay inside the Kali VM.", "The lab is bound to", "127.0.0.1 and is not", "reachable from the LAN."],
        fill=PAPER, edge=LINE, tcolor=INK, body_size=8.2)

    # Nginx container
    box(ax, 29, 5.5, 30, 50, "Nginx 1.30.6 · reverse proxy + cache", fill=PAPER, edge=ACCENT, lw=1.7,
        tcolor=ACCENT, align="left", title_size=9.6, valign="top")
    box(ax, 31, 40.2, 26, 9.0, "1 · Request handling",
        lines=["Host allowlist (secure mode)", "location: cached / BYPASS"],
        fill=ACCENT_SOFT, edge="#cfe0da", tcolor=ACCENT, title_size=9.6, body_size=8.3)
    box(ax, 31, 28.6, 26, 10.0, "2 · Cache lookup",
        lines=["proxy_cache_key selects entry"],
        mono=["$scheme$host$uri", "   (+ $is_args$args in secure)"],
        fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, title_size=9.6, body_size=8.3, mono_size=7.9)
    box(ax, 31, 17.0, 26, 10.0, "3 · campus_cache (tmpfs)",
        lines=["64 MB in RAM · cleared on restart", "HIT / MISS status header"],
        fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, title_size=9.6, body_size=8.3)
    box(ax, 31, 7.0, 26, 8.4, "4 · Request logging",
        lines=["lab format -> stdout:", "cache=, host=, xfh=, rt="],
        fill=PAPER, edge=LINE, tcolor=INK, title_size=9.6, body_size=8.1, mono_size=7.8)

    # App container
    box(ax, 70, 5.5, 26.5, 50, "Flask app · Gunicorn :5000", fill=PAPER, edge=GREEN, lw=1.7,
        tcolor=GREEN, align="left", title_size=9.6, valign="top")
    box(ax, 72, 41.6, 22.5, 8.8, "Campus Notice Board",
        lines=["GET /", "GET /notice?id=N (200 or 404)"],
        fill=GREEN_BG, edge=GREEN_LINE, tcolor=GREEN, title_size=9.6, body_size=8.3)
    box(ax, 72, 31.2, 22.5, 9.2, "Lab & health endpoints",
        lines=["GET /lab  (observer, never cached)", "GET /healthz  (Docker health)"],
        fill=GREEN_BG, edge=GREEN_LINE, tcolor=GREEN, title_size=9.6, body_size=8.3)
    box(ax, 72, 17.0, 22.5, 13.0, "Mode: LAB_MODE",
        lines=["vulnerable: ProxyFix trusts XFH;", "  errors stay cacheable",
               "secure: no ProxyFix, host allowlist,", "  404 -> Cache-Control: no-store"],
        fill=PAPER, edge=LINE, tcolor=INK, title_size=9.6, body_size=8.1)
    box(ax, 72, 7.0, 22.5, 8.6, "Response headers",
        lines=["X-Rendered-At · Cache-Control",
               "CSP · X-Content-Type-Options"],
        fill=PAPER, edge=LINE, tcolor=INK, title_size=9.6, body_size=8.1)

    # Arrows
    arrow(ax, (23.5, 45.5), (29, 45.8), color=BLUE, lw=1.9)
    arrow(ax, (59, 36.5), (70, 36.5), color=ACCENT, lw=1.9)
    arrow(ax, (70, 32.5), (59, 32.5), color=MUTED, lw=1.4, dashed=True)
    ax.text(64.5, 38.4, "request", ha="center", va="bottom", fontsize=7.0, color=ACCENT,
            family=FONT, fontweight="bold", zorder=5)
    ax.text(64.5, 34.5, "http://app:5000", ha="center", va="center", fontsize=6.8,
            color=MUTED, family=MONO, zorder=5)
    ax.text(64.5, 30.6, "response", ha="center", va="top", fontsize=7.0, color=MUTED,
            family=FONT, zorder=5)
    ax.text(64.5, 27.4, "lab (internal)", ha="center", va="center", fontsize=7.0,
            color=MUTED, family=FONT, zorder=5)

    # Bottom notes
    chip(ax, 18.5, 4.6, "edge bridge: port publishing only", fill=PAPER, edge=LINE, color=MUTED, fontsize=7.4, weight="normal")
    chip(ax, 44.0, 3.2, "Flask 5000/tcp is NOT published on the host", fill=PAPER, edge=LINE, color=MUTED, fontsize=7.4, weight="normal")
    chip(ax, 78.0, 3.2, "lab network is internal: no external route", fill=PAPER, edge=LINE, color=MUTED, fontsize=7.4, weight="normal")

    save(fig, "01_system_architecture.png")


# ---------------------------------------------------------------------------
# 2. HTTP request and response flow
# ---------------------------------------------------------------------------


def diagram_request_flow():
    fig, ax = new_canvas()
    ax.text(3, 60.0, "Request path through the caching reverse proxy", ha="left", va="top",
            fontsize=12.5, color=INK, family=FONT, fontweight="bold")
    ax.text(3, 56.4, "Both environments use the same path; status codes, headers and cacheability differ by configuration.",
            ha="left", va="top", fontsize=8.6, color=MUTED, family=FONT)

    box(ax, 25, 45.2, 50, 8.0, "Client request",
        lines=["GET / or GET /notice?id=1  ·  Host: 127.0.0.1:8088  ·  optional headers (e.g. X-Forwarded-Host)"],
        fill=BLUE_BG, edge=BLUE_LINE, tcolor=BLUE, body_size=8.4)
    box(ax, 25, 34.6, 50, 8.0, "Nginx: server block, location and cache lookup",
        lines=["secure: Host allowlist (unknown -> 444) and X-Forwarded-Host overwritten",
               "key = proxy_cache_key (scheme, host, URI, ...)  ->  HIT, MISS or BYPASS"],
        fill=ACCENT_SOFT, edge="#cfe0da", tcolor=ACCENT, body_size=8.4)
    arrow(ax, (50, 45.2), (50, 42.6), color=MUTED, lw=1.7)

    # HIT branch
    box(ax, 3, 18.6, 30, 11.2, "HIT: cached copy is fresh",
        lines=["Nginx answers directly; Flask is not contacted.", "X-Cache-Status: HIT", "The stored Date changes, X-Rendered-At does not."],
        fill=GREEN_BG, edge=GREEN_LINE, tcolor=GREEN, body_size=8.3)
    # MISS branch
    box(ax, 67, 18.6, 30, 11.2, "MISS: forward to Flask",
        lines=["Flask renders status, HTML and headers, e.g.", "Cache-Control: public, max-age=300", "X-Rendered-At: <time of rendering>"],
        fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, body_size=8.3)
    box(ax, 67, 8.2, 30, 7.8, "Nginx stores the response",
        lines=["only if proxy_cache_valid allows the status code", "(vulnerable: 200 and 404; secure: 200 only)"],
        fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, body_size=8.1)

    arrow(ax, (39, 34.6), (18, 29.8), color=GREEN, lw=1.8, label="HIT", fontsize=8.4,
          label_color=GREEN, label_offset=(-1.5, 2.0))
    arrow(ax, (61, 34.6), (82, 29.8), color=AMBER, lw=1.8, label="MISS", fontsize=8.4,
          label_color=AMBER, label_offset=(1.5, 2.0))
    arrow(ax, (82, 18.6), (82, 16.0), color=AMBER, lw=1.5)

    # BYPASS note
    box(ax, 36, 18.6, 28, 11.2, "BYPASS: cache disabled",
        lines=["/lab (observer), /healthz and /static/", "X-Cache-Status: BYPASS", "Observer page always shows fresh data."],
        fill=PAPER, edge=LINE, tcolor=INK, body_size=8.2)

    # Response
    box(ax, 25, 1.4, 50, 5.4, "Client receives the HTTP response",
        lines=["status code · X-Cache-Status · X-Lab-Mode · X-Rendered-At · Cache-Control · security headers"],
        fill=BLUE_BG, edge=BLUE_LINE, tcolor=BLUE, title_size=10.2, body_size=8.2)
    arrow(ax, (18, 18.6), (33, 6.8), color=GREEN, lw=1.6, rad=-0.08)
    arrow(ax, (82, 8.2), (67, 6.8), color=AMBER, lw=1.6, rad=0.08)
    arrow(ax, (50, 18.6), (50, 6.8), color=MUTED, lw=1.3, dashed=True, label="BYPASS", fontsize=7.8)

    save(fig, "02_http_request_flow.png")


# ---------------------------------------------------------------------------
# 3. Normal caching behaviour
# ---------------------------------------------------------------------------


def diagram_normal_caching():
    fig, ax = new_canvas()
    ax.text(3, 60.0, "Normal HTTP caching in the laboratory", ha="left", va="top",
            fontsize=12.5, color=INK, family=FONT, fontweight="bold")
    ax.text(3, 56.4, "Public pages are rendered once by Flask and then reused from Nginx for the cache TTL (default 300 s).",
            ha="left", va="top", fontsize=8.6, color=MUTED, family=FONT)

    # Row 1: cold request
    ax.text(3, 54.6, "1 · Cold cache: MISS", ha="left", va="top", fontsize=9.6, color=AMBER,
            family=FONT, fontweight="bold")
    box(ax, 3, 39.0, 18, 13.0, "Visitor 1",
        lines=["GET / (no special headers)"], fill=BLUE_BG, edge=BLUE_LINE, tcolor=BLUE, body_size=8.4)
    box(ax, 26, 39.0, 23, 13.0, "Nginx cache lookup",
        lines=["key has no entry", "status: MISS"], mono=["http://127.0.0.1:8088/"],
        fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, body_size=8.4, mono_size=7.6)
    box(ax, 54, 39.0, 21.5, 13.0, "Flask renders page",
        lines=["X-Rendered-At: t0", "Cache-Control: public,", "max-age=300"],
        fill=GREEN_BG, edge=GREEN_LINE, tcolor=GREEN, body_size=8.3)
    box(ax, 80.5, 39.0, 17, 13.0, "Stored and served",
        lines=["Nginx stores response", "in campus_cache (tmpfs)", "client gets 200 · MISS"],
        fill=PAPER, edge=LINE, tcolor=INK, body_size=8.3)
    arrow(ax, (21, 45.5), (26, 45.5), color=MUTED, lw=1.7)
    arrow(ax, (49, 45.5), (54, 45.5), color=MUTED, lw=1.7, label="MISS", fontsize=7.8, label_offset=(0, 1.7))
    arrow(ax, (75.5, 45.5), (80.5, 45.5), color=MUTED, lw=1.7, label="200", fontsize=7.8, label_offset=(0, 1.7))

    # Row 2: warm request
    ax.text(3, 31.0, "2 · Warm cache: HIT", ha="left", va="top", fontsize=9.6, color=GREEN,
            family=FONT, fontweight="bold")
    box(ax, 3, 15.4, 18, 13.0, "Visitor 2",
        lines=["GET / (same URL)"], fill=BLUE_BG, edge=BLUE_LINE, tcolor=BLUE, body_size=8.4)
    box(ax, 26, 15.4, 23, 13.0, "Nginx cache lookup",
        lines=["same key, entry is fresh", "status: HIT"], mono=["http://127.0.0.1:8088/"],
        fill=GREEN_BG, edge=GREEN_LINE, tcolor=GREEN, body_size=8.4, mono_size=7.6)
    box(ax, 54, 15.4, 21.5, 13.0, "Cached copy served",
        lines=["X-Cache-Status: HIT", "X-Rendered-At: t0 (unchanged)", "Date: t1 (later)", "no request to Flask"],
        fill=GREEN_BG, edge=GREEN_LINE, tcolor=GREEN, body_size=8.2)
    box(ax, 80.5, 15.4, 17, 13.0, "Flask",
        lines=["not contacted", "worker stays free"], fill=PAPER, edge=LINE, tcolor=MUTED,
        dashed=True, body_size=8.3)
    arrow(ax, (21, 21.9), (26, 21.9), color=MUTED, lw=1.7)
    arrow(ax, (49, 21.9), (54, 21.9), color=GREEN, lw=1.7, label="HIT", fontsize=7.8,
          label_color=GREEN, label_offset=(0, 1.7))
    arrow(ax, (75.5, 21.9), (80.5, 21.9), color=MUTED, lw=1.3, dashed=True)
    arrow(ax, (37.5, 15.4), (37.5, 11.9), color=LINE, lw=1.2, dashed=True)
    ax.text(37.5, 10.2, "Flask is skipped on a HIT", ha="center", va="top", fontsize=7.8, color=MUTED, family=FONT)

    # Footer note
    box(ax, 3, 1.6, 94.5, 6.8, "Cache lifetime and reset",
        lines=["TTL = CACHE_TTL_SECONDS (default 300 s, sent as Cache-Control: public, max-age=300).",
               "./scripts/reset-cache.sh restarts Nginx: the tmpfs cache is emptied and the next request is a MISS again."],
        fill=PAPER, edge=LINE, tcolor=INK, align="left", body_size=8.2, title_size=9.4)

    save(fig, "03_normal_caching.png")


# ---------------------------------------------------------------------------
# 4. Scenario A: Web Cache Poisoning
# ---------------------------------------------------------------------------


def diagram_wcp():
    fig, ax = new_canvas()
    ax.text(3, 60.0, "Scenario A  ·  Web Cache Poisoning via an unkeyed header", ha="left", va="top",
            fontsize=12.5, color=RED, family=FONT, fontweight="bold")
    ax.text(3, 56.4, "The cache is cold (after a reset or TTL expiry). The attacker sends one request with X-Forwarded-Host: campus-notices.example.",
            ha="left", va="top", fontsize=8.4, color=MUTED, family=FONT)

    ax.text(3, 53.0, "1 · Poisoning request", ha="left", va="top", fontsize=9.2, color=AMBER,
            family=FONT, fontweight="bold")
    box(ax, 3, 35.2, 19.5, 15.2, "Attacker",
        lines=["GET /"], mono=["X-Forwarded-Host:", "campus-notices.example"],
        fill=RED_BG, edge=RED_LINE, tcolor=RED, body_size=8.3, mono_size=7.6)
    box(ax, 27, 35.2, 21.5, 15.2, "Nginx  ·  MISS",
        lines=["forwards the client header", "cache key ignores XFH:"],
        mono=["$scheme$host$uri"], fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, body_size=8.2, mono_size=7.6)
    box(ax, 53, 35.2, 22.5, 15.2, "Flask + ProxyFix",
        lines=["trusts forwarded host;", "renders the permanent link as"],
        mono=["http://campus-notices.example/"],
        fill=RED_BG, edge=RED_LINE, tcolor=RED, body_size=8.2, mono_size=7.6)
    box(ax, 80, 35.2, 17.5, 15.2, "Nginx stores",
        lines=["the modified HTML under", "the legitimate key:"],
        mono=["http://127.0.0.1:8088/"],
        fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, body_size=8.2, mono_size=7.5)
    arrow(ax, (22.5, 42.8), (27, 42.8), color=RED, lw=1.7)
    arrow(ax, (48.5, 42.8), (53, 42.8), color=RED, lw=1.7)
    arrow(ax, (75.5, 42.8), (80, 42.8), color=RED, lw=1.7, label="200", fontsize=7.8, label_offset=(0, 1.6))

    ax.text(3, 31.4, "2 · Victim request", ha="left", va="top", fontsize=9.2, color=BLUE,
            family=FONT, fontweight="bold")
    box(ax, 3, 13.6, 19.5, 14.2, "Independent visitor",
        lines=["GET /", "no special headers"], fill=BLUE_BG, edge=BLUE_LINE, tcolor=BLUE, body_size=8.3)
    box(ax, 27, 13.6, 21.5, 14.2, "Nginx  ·  HIT",
        lines=["same cache key", "Flask is not contacted"], fill=GREEN_BG, edge=GREEN_LINE,
        tcolor=GREEN, body_size=8.2)
    box(ax, 53, 13.6, 44.5, 14.2, "Cached response served to the visitor",
        lines=["HTTP 200  ·  X-Cache-Status: HIT  ·  same X-Rendered-At as the attack",
               "permanent link shown on the page:"],
        mono=["http://campus-notices.example/"],
        fill=RED_BG, edge=RED, tcolor=RED, body_size=8.3, mono_size=7.8, lw=1.6)
    arrow(ax, (22.5, 20.7), (27, 20.7), color=BLUE, lw=1.7)
    arrow(ax, (48.5, 20.7), (53, 20.7), color=BLUE, lw=1.7, label="HIT", fontsize=7.8,
          label_color=GREEN, label_offset=(0, 1.6))
    arrow(ax, (88.7, 35.2), (88.7, 27.8), color=RED, lw=1.5, dashed=True)
    ax.text(87.4, 31.5, "stored copy\nfor 300 s", ha="right", va="center", fontsize=7.5, color=RED,
            family=FONT, zorder=5, bbox=dict(boxstyle="round,pad=0.2", fc=BG, ec="none", alpha=0.95))

    # Callouts
    box(ax, 3, 1.8, 45.5, 9.2, "Root causes",
        lines=["1. Unkeyed input: Nginx cache key does not include X-Forwarded-Host.",
               "2. Origin trust: Flask ProxyFix accepts the client-supplied header."],
        fill=PAPER, edge=AMBER_LINE, tcolor=AMBER, align="left", title_size=9.6, body_size=8.1)
    box(ax, 51.5, 1.8, 46, 9.2, "Security impact",
        lines=["Integrity: every visitor receives the attacker-selected permanent link.",
               "Lab payload is harmless (.example host); in production this enables phishing."],
        fill=PAPER, edge=RED_LINE, tcolor=RED, align="left", title_size=9.6, body_size=8.1)

    save(fig, "04_scenario_a_web_cache_poisoning.png")


# ---------------------------------------------------------------------------
# 5. Scenario B: Cache-Poisoned Denial of Service
# ---------------------------------------------------------------------------


def diagram_cpdos():
    fig, ax = new_canvas()
    ax.text(3, 60.0, "Scenario B  ·  Cache-Poisoned Denial of Service", ha="left", va="top",
            fontsize=12.5, color=RED, family=FONT, fontweight="bold")
    ax.text(3, 56.4, "Precondition: the cache entry is empty (after reset, TTL expiry, or the first request after a restart).",
            ha="left", va="top", fontsize=8.4, color=MUTED, family=FONT)

    ax.text(3, 53.0, "1 · Poisoning request (single request, no traffic flood)", ha="left", va="top",
            fontsize=9.2, color=AMBER, family=FONT, fontweight="bold")
    box(ax, 3, 35.2, 19.5, 15.2, "Attacker",
        lines=["one request:"], mono=["GET /notice?id=999"],
        fill=RED_BG, edge=RED_LINE, tcolor=RED, body_size=8.3, mono_size=7.6)
    box(ax, 27, 35.2, 23.5, 15.2, "Nginx  ·  MISS",
        lines=["query string dropped from key:"],
        mono=["key = $scheme$host$uri", "    = http://127.0.0.1:8088/notice"],
        fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, body_size=8.2, mono_size=7.25)
    box(ax, 55, 35.2, 20.5, 15.2, "Flask",
        lines=["unknown notice id:", "HTTP 404, no no-store"], mono=["\"Notice #999 not found\""],
        fill=RED_BG, edge=RED_LINE, tcolor=RED, body_size=8.2, mono_size=7.4)
    box(ax, 80, 35.2, 17.5, 15.2, "Nginx caches 404",
        lines=["error stored under key", ".../notice for 300 s"],
        fill=RED_BG, edge=RED, tcolor=RED, body_size=8.2, lw=1.5)
    arrow(ax, (22.5, 42.8), (27, 42.8), color=RED, lw=1.7)
    arrow(ax, (50.5, 42.8), (55, 42.8), color=RED, lw=1.7)
    arrow(ax, (75.5, 42.8), (80, 42.8), color=RED, lw=1.7, label="404", fontsize=7.8, label_offset=(0, 1.6))

    ax.text(3, 31.4, "2 · Legitimate visitor requests the real notice", ha="left", va="top",
            fontsize=9.2, color=BLUE, family=FONT, fontweight="bold")
    box(ax, 3, 13.6, 19.5, 14.2, "Legitimate visitor",
        lines=["wants notice #1:"], mono=["GET /notice?id=1"],
        fill=BLUE_BG, edge=BLUE_LINE, tcolor=BLUE, body_size=8.3, mono_size=7.6)
    box(ax, 27, 13.6, 23.5, 14.2, "Nginx  ·  HIT",
        lines=["same key as ?id=999:", "http://127.0.0.1:8088/notice"],
        fill=AMBER_BG, edge=AMBER_LINE, tcolor=AMBER, body_size=8.2, mono_size=7.4)
    box(ax, 55, 13.6, 26, 14.2, "Cached 404 page served",
        lines=["HTTP 404  ·  X-Cache-Status: HIT", "the valid notice is unavailable",
               "error mentions \"#999\""],
        fill=RED_BG, edge=RED, tcolor=RED, body_size=8.25, lw=1.6)
    box(ax, 84.5, 13.6, 13, 14.2, "Persistence",
        lines=["for 300 s", "until TTL", "expires or", "cache reset"],
        fill=PAPER, edge=LINE, tcolor=INK, body_size=7.9)
    arrow(ax, (22.5, 20.7), (27, 20.7), color=BLUE, lw=1.7)
    arrow(ax, (50.5, 20.7), (55, 20.7), color=BLUE, lw=1.7, label="HIT", fontsize=7.8,
          label_color=AMBER, label_offset=(0, 1.6))
    arrow(ax, (81, 20.7), (84.5, 20.7), color=MUTED, lw=1.4)
    arrow(ax, (88.7, 35.2), (88.7, 27.8), color=RED, lw=1.5, dashed=True)
    ax.text(87.4, 31.5, "same cached\nentry", ha="right", va="center", fontsize=7.5, color=RED,
            family=FONT, zorder=5, bbox=dict(boxstyle="round,pad=0.2", fc=BG, ec="none", alpha=0.95))

    box(ax, 3, 1.8, 45.5, 9.2, "Root causes",
        lines=["1. Cache key drops the query string (?id=...): different URLs collide.",
               "2. 404 error responses are cached for the full TTL."],
        fill=PAPER, edge=AMBER_LINE, tcolor=AMBER, align="left", title_size=9.6, body_size=8.1)
    box(ax, 51.5, 1.8, 46, 9.2, "Security impact",
        lines=["Availability: one request makes the valid notice unreachable for everyone.",
               "Not volumetric: no bandwidth flood; the cache itself keeps serving the error."],
        fill=PAPER, edge=RED_LINE, tcolor=RED, align="left", title_size=9.6, body_size=8.1)

    save(fig, "05_scenario_b_cache_poisoned_dos.png")


# ---------------------------------------------------------------------------
# 6. Mitigated request processing
# ---------------------------------------------------------------------------


def diagram_mitigated():
    fig, ax = new_canvas()
    ax.text(3, 60.0, "Mitigated request processing  ·  secure environment", ha="left", va="top",
            fontsize=12.5, color=GREEN, family=FONT, fontweight="bold")
    ax.text(3, 56.4, "Nginx enforces a host allowlist, overwrites forwarding headers and caches only complete 200 responses.",
            ha="left", va="top", fontsize=8.4, color=MUTED, family=FONT)

    box(ax, 3, 42.0, 23.5, 12.0, "Attacker request",
        lines=["X-Forwarded-Host:", "campus-notices.example", "or Host: campus-notices.example"],
        fill=RED_BG, edge=RED_LINE, tcolor=RED, body_size=7.9, title_size=10.2)
    box(ax, 3, 10.0, 23.5, 10.4, "Legitimate visitor",
        lines=["GET / or GET /notice?id=1", "Host: 127.0.0.1:8088"],
        fill=BLUE_BG, edge=BLUE_LINE, tcolor=BLUE, body_size=8.2, title_size=10.2)

    box(ax, 33, 8.2, 31.5, 46.0, "Nginx  ·  secure config", fill=PAPER, edge=GREEN,
        lw=1.7, tcolor=GREEN, align="left", title_size=10.2, valign="top")
    nginx_items = [
        ("Host allowlist", ["server_name 127.0.0.1 localhost;", "any other Host -> default server: return 444"]),
        ("Header normalization", ["proxy_set_header X-Forwarded-Host $http_host;",
                                  "(client-supplied value is overwritten)"]),
        ("Cache key includes query string", ["proxy_cache_key \"$scheme$host$uri$is_args$args\";",
                                             "/notice?id=1 and /notice?id=999 never collide"]),
        ("Cache only successful responses", ["proxy_cache_valid 200 ${CACHE_TTL_SECONDS}s;", "404 and 5xx responses are never stored"]),
    ]
    yy = 51.2
    for head, body in nginx_items:
        ax.text(34.6, yy, head, ha="left", va="top", fontsize=8.6, color=ACCENT,
                family=FONT, fontweight="bold", zorder=4)
        yy -= line_h(8.6, 1.3) + 0.15
        for b in body:
            ax.text(35.4, yy, b, ha="left", va="top", fontsize=7.7, color=INK_SOFT, family=FONT, zorder=4)
            yy -= line_h(7.7, 1.4)
        yy -= 1.35

    box(ax, 69.5, 8.2, 27.5, 46.0, "Flask  ·  secure mode", fill=PAPER, edge=GREEN,
        lw=1.7, tcolor=GREEN, align="left", title_size=10.2, valign="top")
    flask_items = [
        ("ProxyFix disabled", ["X-Forwarded-* headers are not trusted", "for URL generation or request host"]),
        ("Host allowlist check", ["before_request: hostname must be in", "ALLOWED_HOSTS (127.0.0.1, localhost)"]),
        ("Cacheable success responses", ["200 -> Cache-Control: public, max-age=300", "no Set-Cookie header is sent"]),
        ("Non-cacheable errors", ["400 and 404 -> Cache-Control: no-store", "no error response enters the cache"]),
    ]
    yy = 51.2
    for head, body in flask_items:
        ax.text(71.1, yy, head, ha="left", va="top", fontsize=8.6, color=GREEN,
                family=FONT, fontweight="bold", zorder=4)
        yy -= line_h(8.6, 1.3) + 0.15
        for b in body:
            ax.text(71.9, yy, b, ha="left", va="top", fontsize=7.7, color=INK_SOFT, family=FONT, zorder=4)
            yy -= line_h(7.7, 1.4)
        yy -= 1.35

    arrow(ax, (26.5, 46.0), (33, 46.0), color=RED, lw=1.7)
    arrow(ax, (26.5, 15.2), (33, 15.2), color=BLUE, lw=1.7)
    arrow(ax, (64.5, 35.0), (69.5, 35.0), color=GREEN, lw=1.7)
    arrow(ax, (69.5, 31.0), (64.5, 31.0), color=MUTED, lw=1.4, dashed=True)
    ax.text(67.0, 37.0, "valid", ha="center", va="bottom", fontsize=7.2, color=GREEN, family=FONT, fontweight="bold")
    ax.text(67.0, 28.8, "response", ha="center", va="top", fontsize=7.0, color=MUTED, family=FONT)
    ax.text(29.8, 50.2, "rejected or\nsanitized", ha="center", va="bottom", fontsize=7.2, color=RED, family=FONT)

    box(ax, 3, 1.6, 45.5, 6.2, "Attacks have no cache effect",
        lines=["Unknown Host -> 444; X-Forwarded-Host is overwritten; no poisoned link appears."],
        fill=GREEN_BG, edge=GREEN_LINE, tcolor=GREEN, align="left", title_size=9.2, body_size=7.7)
    box(ax, 51.5, 1.6, 45.5, 6.2, "Legitimate caching is preserved",
        lines=["/ and /notice?id=1: MISS then HIT; ?id=2 cached separately; 404 never stored."],
        fill=GREEN_BG, edge=GREEN_LINE, tcolor=GREEN, align="left", title_size=9.2, body_size=7.7)

    save(fig, "06_mitigated_request_processing.png")


if __name__ == "__main__":
    diagram_architecture()
    diagram_request_flow()
    diagram_normal_caching()
    diagram_wcp()
    diagram_cpdos()
    diagram_mitigated()
