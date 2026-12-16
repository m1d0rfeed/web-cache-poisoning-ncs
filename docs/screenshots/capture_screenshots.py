#!/usr/bin/env python3
"""Capture real screenshots of the running laboratory (Kali + Xvfb + Selenium).

The script produces the evidence images stored in ``docs/screenshots/``. It
does not draw or simulate anything: every terminal image is an xterm window
showing real command output, and every browser image is a Chromium screenshot
of real pages served by the running Docker laboratory.

Requirements on Kali: Xvfb, xterm, ImageMagick (import), xdotool, Selenium,
chromium and chromedriver. Start the lab first (the script also runs the
deploy/attack commands itself between captures).

Usage:
    python3 docs/screenshots/capture_screenshots.py v   # vulnerable phase
    python3 docs/screenshots/capture_screenshots.py s   # secure phase
    python3 docs/screenshots/capture_screenshots.py x   # unit + expiry phase
"""

import base64
import math
import os
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parents[2]
SHOTS = Path(__file__).resolve().parent
TMP = Path("/tmp/shots_work")
BASE = "http://127.0.0.1:8088"
DISPLAY = ":99"
TERM_BG = "#101411"
TERM_RGB = (16, 20, 17)
TERM_FG = "#e8e5da"

TERM_HEADER = r"""
P='\033[1;32mkali@kali\033[0m:\033[1;34m~/web-cache-poisoning-ncs\033[0m$ '
run() { printf "\n${P}%s\n" "$1"; eval "$1"; }
H='^(HTTP/|Date:|X-Cache-Status:|X-Lab-Mode:|X-Rendered-At:|Cache-Control:)'
show_headers() { grep -iE "$H" "$1" | tr -d '\r'; grep -qi '^cache-control:' "$1" || echo 'Cache-Control: (not sent by Flask)'; }
link() { grep -o 'id="canonical-link">[^<]*' "$1" | head -n 1 | sed 's/.*>//'; }
heading() { grep -o '<h1>[^<]*' "$1" | head -n 1 | sed 's/<h1>//'; }
msg() { grep -o 'Notice #[0-9]* does not exist on the notice board.' "$1" | head -n 1; }
"""


def ensure_xvfb():
    check = subprocess.run(["pgrep", "-f", "Xvfb :99"], capture_output=True)
    if check.returncode != 0:
        subprocess.Popen(
            ["Xvfb", DISPLAY, "-screen", "0", "1920x1080x24", "-nolisten", "tcp"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        time.sleep(1.2)


def env_display():
    env = dict(os.environ)
    env["DISPLAY"] = DISPLAY
    return env


def trim_terminal(src, dst, pad=18):
    image = Image.open(src).convert("RGB")
    background = Image.new("RGB", image.size, TERM_RGB)
    box = ImageChops.difference(image, background).getbbox()
    if box:
        left, top, right, bottom = box
        left = max(0, left - pad)
        top = max(0, top - pad)
        right = min(image.width, right + pad)
        bottom = min(image.height, bottom + pad)
        image = image.crop((left, top, right, bottom))
    image.save(dst)


def terminal_shot(name, body, cols=150, rows=40, font_size=11):
    """Run ``body`` in a real xterm on Xvfb and save a cropped screenshot."""
    ensure_xvfb()
    TMP.mkdir(parents=True, exist_ok=True)
    ready = TMP / f"ready_{name}"
    ready.unlink(missing_ok=True)
    script = TMP / f"{name}.sh"
    content = (
        "#!/usr/bin/env bash\n"
        "cd /home/kali/web-cache-poisoning-ncs\n"
        + TERM_HEADER
        + body
        + f"\nprintf '\\033[?25l'\ntouch {ready}\nsleep 90\n"
    )
    script.write_text(content, encoding="utf-8")
    env = env_display()
    proc = subprocess.Popen(
        ["xterm", "-T", name, "-geometry", f"{cols}x{rows}+0+0",
         "-fa", "DejaVu Sans Mono", "-fs", str(font_size),
         "-bg", TERM_BG, "-fg", TERM_FG,
         "-e", "bash", str(script)],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.time() + 150
        while time.time() < deadline:
            if ready.exists():
                break
            if proc.poll() is not None:
                raise RuntimeError(f"xterm for {name} exited early")
            time.sleep(0.15)
        else:
            raise TimeoutError(f"terminal screenshot {name} timed out")
        time.sleep(0.45)
        ids = subprocess.check_output(["xdotool", "search", "--name", name], env=env, text=True).split()
        if not ids:
            raise RuntimeError(f"xterm window for {name} not found")
        raw = TMP / f"{name}_raw.png"
        subprocess.run(["import", "-window", ids[-1], str(raw)], env=env, check=True)
        trim_terminal(raw, SHOTS / f"{name}.png")
        print("saved", name)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        time.sleep(0.35)


def new_driver(width=1440, height=1000):
    options = Options()
    options.binary_location = "/usr/bin/chromium"
    for arg in ("--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                "--force-device-scale-factor=1", f"--window-size={width},{height}"):
        options.add_argument(arg)
    driver = webdriver.Chrome(service=Service("/usr/bin/chromedriver"), options=options)
    driver.set_window_size(width, height)
    driver.implicitly_wait(0)
    return driver


def save_full_page(driver, name, width=1440, min_height=900, max_height=3600):
    """Capture the whole page through CDP at the requested CSS width."""
    driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
        "width": width, "height": min_height, "deviceScaleFactor": 1, "mobile": False,
    })
    time.sleep(0.4)
    metrics = driver.execute_cdp_cmd("Page.getLayoutMetrics", {})
    size = metrics.get("cssContentSize") or metrics.get("contentSize") or {}
    height = int(math.ceil(size.get("height", min_height)))
    target = int(min(max(height + 2, min_height), max_height))
    driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
        "width": width, "height": target, "deviceScaleFactor": 1, "mobile": False,
    })
    time.sleep(0.4)
    shot = driver.execute_cdp_cmd("Page.captureScreenshot", {
        "format": "png", "captureBeyondViewport": True, "fromSurface": True,
    })
    path = SHOTS / name
    path.write_bytes(base64.b64decode(shot["data"]))
    driver.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})
    print("saved", name, "size", f"{width}x{target}")


def click_probe(driver, index):
    """Click a probe button and wait until its real request has finished."""
    WebDriverWait(driver, 15).until(
        lambda d: d.find_elements(By.CSS_SELECTOR, ".probe-button")[index].is_enabled()
    )
    driver.find_elements(By.CSS_SELECTOR, ".probe-button")[index].click()
    time.sleep(0.25)
    WebDriverWait(driver, 20).until(
        lambda d: d.find_elements(By.CSS_SELECTOR, ".probe-button")[index].is_enabled()
    )
    WebDriverWait(driver, 10).until(
        lambda d: d.find_elements(By.CSS_SELECTOR, ".probe-result")[index].find_elements(
            By.CSS_SELECTOR, ".status-pill"
        )
    )
    time.sleep(0.25)


def sh(command):
    subprocess.run(["bash", "-lc", f"cd {ROOT} && {command}"], check=True)


def curl(args):
    subprocess.run(["bash", "-lc", f"curl -sS {args}"], check=True)


# ---------------------------------------------------------------------------
# Phase V: vulnerable environment
# ---------------------------------------------------------------------------


def phase_vulnerable():
    sh("./scripts/deploy.sh vulnerable >/tmp/shots_deploy_v.log 2>&1")

    terminal_shot(
        "01_deploy_vulnerable",
        r'''
run './scripts/deploy.sh vulnerable 2>&1 | tail -n 13'
''',
        cols=150, rows=26, font_size=10,
    )

    terminal_shot(
        "02_containers_healthy_loopback",
        r'''
run 'docker compose ps --format "table {{.Name}}\t{{.Service}}\t{{.Status}}\t{{.Ports}}"'
run 'docker compose port nginx 8080'
run 'curl -sS http://127.0.0.1:8088/healthz; echo'
run 'curl -sS -o /dev/null -w "GET / -> HTTP %{http_code}\n" http://127.0.0.1:8088/'
''',
        cols=150, rows=26, font_size=10,
    )

    # 03: public home page in vulnerable mode (clean cache)
    sh("./scripts/reset-cache.sh >/dev/null")
    driver = new_driver()
    try:
        driver.get(BASE + "/")
        save_full_page(driver, "03_web_home_vulnerable.png")
    finally:
        driver.quit()

    # 04 / 05: normal cache MISS then HIT
    terminal_shot(
        "04_cache_miss",
        r'''
run './scripts/reset-cache.sh'
run 'curl -sS -D /tmp/shot_home.html -o /tmp/shot_home.b http://127.0.0.1:8088/ >/dev/null; show_headers /tmp/shot_home.html'
run 'printf "Permanent link: "; link /tmp/shot_home.b'
''',
        cols=150, rows=30, font_size=11,
    )

    terminal_shot(
        "05_cache_hit",
        r'''
run 'sleep 2; curl -sS -D /tmp/shot_home2.h -o /tmp/shot_home2.b http://127.0.0.1:8088/ >/dev/null; show_headers /tmp/shot_home2.h'
run 'printf "Permanent link: "; link /tmp/shot_home2.b'
run 'echo "First render : $(grep -i "^x-rendered-at:" /tmp/shot_home.html | tr -d "\r" | cut -d" " -f2-)"'
run 'echo "HIT render   : $(grep -i "^x-rendered-at:" /tmp/shot_home2.h | tr -d "\r" | cut -d" " -f2-)"'
''',
        cols=150, rows=26, font_size=11,
    )

    # 06: observer on normal pages
    sh("./scripts/reset-cache.sh >/dev/null")
    driver = new_driver()
    try:
        driver.get(BASE + "/lab")
        click_probe(driver, 0)
        click_probe(driver, 0)
        click_probe(driver, 1)
        click_probe(driver, 1)
        save_full_page(driver, "06_observer_normal.png", min_height=1000, max_height=2600)
    finally:
        driver.quit()

    # 07: vulnerable nginx configuration excerpts
    terminal_shot(
        "07_vulnerable_nginx_config",
        r'''
run 'nl -ba nginx/vulnerable/default.conf.template | sed -n "8,15p;46,51p;83,93p"'
''',
        cols=150, rows=34, font_size=10,
    )

    # 08: Scenario A with cURL (attacker request + independent visitor)
    terminal_shot(
        "08_wcp_curl_attack_victim",
        r'''
run './scripts/reset-cache.sh'
run 'curl -sS -D /tmp/w_att.h -o /tmp/w_att.b -H "X-Forwarded-Host: campus-notices.example" -A attacker-curl http://127.0.0.1:8088/; show_headers /tmp/w_att.h; printf "Permanent link: "; link /tmp/w_att.b'
run 'curl -sS -D /tmp/w_vic.h -o /tmp/w_vic.b -A independent-visitor http://127.0.0.1:8088/; show_headers /tmp/w_vic.h; printf "Permanent link: "; link /tmp/w_vic.b'
''',
        cols=150, rows=34, font_size=10,
    )

    # 09: observer showing the poisoned cached home page
    sh("./scripts/reset-cache.sh >/dev/null")
    curl(f'-o /dev/null -H "X-Forwarded-Host: campus-notices.example" {BASE}/')
    driver = new_driver()
    try:
        driver.get(BASE + "/lab")
        click_probe(driver, 0)   # HIT -> poisoned permanent link
        click_probe(driver, 1)   # MISS -> legitimate notice
        click_probe(driver, 1)   # HIT  -> legitimate notice
        save_full_page(driver, "09_observer_wcp_poisoned.png", min_height=1000, max_height=2700)
    finally:
        driver.quit()

    # 10: nginx access log for Scenario A
    terminal_shot(
        "10_wcp_nginx_logs",
        r'''
run './scripts/reset-cache.sh'
run 'curl -sS -o /dev/null -H "X-Forwarded-Host: campus-notices.example" -A attacker-curl http://127.0.0.1:8088/'
run 'curl -sS -o /dev/null -A independent-visitor http://127.0.0.1:8088/'
run 'docker compose logs --no-log-prefix --tail=4 nginx | grep -E "GET / HTTP"'
''',
        cols=176, rows=26, font_size=10,
    )

    # 11: normal notice page in the browser
    sh("./scripts/reset-cache.sh >/dev/null")
    driver = new_driver()
    try:
        driver.get(BASE + "/notice?id=1")
        save_full_page(driver, "11_web_notice_normal.png", min_height=1000, max_height=1900)
    finally:
        driver.quit()

    # 12: Scenario B with cURL
    terminal_shot(
        "12_cpdos_curl_attack_victim",
        r'''
run './scripts/reset-cache.sh'
run 'curl -sS -D /tmp/c_att.h -o /tmp/c_att.b -A attacker-curl "http://127.0.0.1:8088/notice?id=999" >/dev/null; show_headers /tmp/c_att.h; printf "Heading: "; heading /tmp/c_att.b; msg /tmp/c_att.b'
run 'curl -sS -D /tmp/c_v1.h -o /tmp/c_v1.b -A independent-visitor "http://127.0.0.1:8088/notice?id=1" >/dev/null; show_headers /tmp/c_v1.h; printf "Heading: "; heading /tmp/c_v1.b; msg /tmp/c_v1.b'
run 'sleep 1; curl -sS -D /tmp/c_v2.h -o /tmp/c_v2.b -A visitor-one-second-later "http://127.0.0.1:8088/notice?id=1" >/dev/null; show_headers /tmp/c_v2.h; msg /tmp/c_v2.b'
''',
        cols=150, rows=44, font_size=10,
    )

    # 13: observer showing the cached 404 for the featured notice
    sh("./scripts/reset-cache.sh >/dev/null")
    curl(f'-o /dev/null "{BASE}/notice?id=999"')
    driver = new_driver()
    try:
        driver.get(BASE + "/lab")
        click_probe(driver, 1)   # HIT -> cached 404
        click_probe(driver, 0)   # MISS -> home page still works
        save_full_page(driver, "13_observer_cpdos_blocked.png", min_height=1000, max_height=2700)
    finally:
        driver.quit()

    # 14: recovery after a controlled cache reset
    terminal_shot(
        "14_cpdos_recovery_after_reset",
        r'''
run './scripts/reset-cache.sh'
run 'curl -sS -D /tmp/r1.h -o /tmp/r1.b "http://127.0.0.1:8088/notice?id=1" >/dev/null; show_headers /tmp/r1.h; printf "Heading: "; heading /tmp/r1.b'
run 'curl -sS -D /tmp/r2.h -o /tmp/r2.b "http://127.0.0.1:8088/notice?id=1" >/dev/null; show_headers /tmp/r2.h; printf "Heading: "; heading /tmp/r2.b'
''',
        cols=150, rows=30, font_size=10,
    )

    # 15: nginx access log for Scenario B
    terminal_shot(
        "15_cpdos_nginx_logs",
        r'''
run './scripts/reset-cache.sh'
run 'curl -sS -o /dev/null -A attacker-curl "http://127.0.0.1:8088/notice?id=999"'
run 'curl -sS -o /dev/null -A independent-visitor "http://127.0.0.1:8088/notice?id=1"'
run 'docker compose logs --no-log-prefix --tail=4 nginx | grep -E "GET /notice"'
''',
        cols=176, rows=26, font_size=10,
    )

    # 16: vulnerable automated test run
    terminal_shot(
        "16_pytest_vulnerable",
        r'''
run 'python3 -m pytest tests/test_security_regression.py tests/test_live_lab.py -q -rs --tb=short 2>&1 | tail -n 24'
''',
        cols=176, rows=46, font_size=10,
    )


# ---------------------------------------------------------------------------
# Phase S: secure environment
# ---------------------------------------------------------------------------


def phase_secure():
    sh("./scripts/deploy.sh secure >/tmp/shots_deploy_s.log 2>&1")

    terminal_shot(
        "17_switch_to_secure",
        r'''
run './scripts/deploy.sh secure 2>&1 | tail -n 13'
run 'curl -sS http://127.0.0.1:8088/healthz; echo'
''',
        cols=150, rows=26, font_size=10,
    )

    # Functional diff for the screenshot: comment-only lines, blank lines and
    # the mode label header (X-Lab-Mode) are omitted for readability.
    terminal_shot(
        "18_config_changes_diff",
        r'''
run 'diff -u <(grep -vE "^[[:space:]]*#|^[[:space:]]*$|X-Lab-Mode" nginx/vulnerable/default.conf.template) <(grep -vE "^[[:space:]]*#|^[[:space:]]*$|X-Lab-Mode" nginx/secure/default.conf.template)'
''',
        cols=150, rows=40, font_size=9.5,
    )

    # 20: secure retest of Scenario A
    terminal_shot(
        "19_secure_retest_wcp",
        r'''
run './scripts/reset-cache.sh'
run 'curl -sS -D /tmp/s_att.h -o /tmp/s_att.b -H "X-Forwarded-Host: campus-notices.example" -A attacker-curl http://127.0.0.1:8088/; show_headers /tmp/s_att.h; printf "Permanent link: "; link /tmp/s_att.b'
run 'curl -sS -D /tmp/s_vic.h -o /tmp/s_vic.b -A independent-visitor http://127.0.0.1:8088/; show_headers /tmp/s_vic.h; printf "Permanent link: "; link /tmp/s_vic.b'
run 'curl -sS -o /dev/null -H "Host: campus-notices.example" http://127.0.0.1:8088/; echo "curl exit code: $?"'
run 'curl -sS -D /tmp/s_vic2.h -o /tmp/s_vic2.b -A independent-visitor http://127.0.0.1:8088/; show_headers /tmp/s_vic2.h; printf "Permanent link: "; link /tmp/s_vic2.b'
''',
        cols=150, rows=44, font_size=10,
    )

    # 21: secure retest of Scenario B
    terminal_shot(
        "20_secure_retest_cpdos",
        r'''
run './scripts/reset-cache.sh'
run 'curl -sS -D /tmp/s_e1.h -o /tmp/s_e1.b -A attacker-curl "http://127.0.0.1:8088/notice?id=999" >/dev/null; show_headers /tmp/s_e1.h'
run 'curl -sS -D /tmp/s_e2.h -o /tmp/s_e2.b -A attacker-curl "http://127.0.0.1:8088/notice?id=999" >/dev/null; show_headers /tmp/s_e2.h'
run 'curl -sS -D /tmp/s_n1.h -o /tmp/s_n1.b -A independent-visitor "http://127.0.0.1:8088/notice?id=1" >/dev/null; show_headers /tmp/s_n1.h; printf "Heading: "; heading /tmp/s_n1.b'
run 'curl -sS -D /tmp/s_n2.h -o /tmp/s_n2.b -A independent-visitor "http://127.0.0.1:8088/notice?id=1" >/dev/null; show_headers /tmp/s_n2.h; printf "Heading: "; heading /tmp/s_n2.b'
''',
        cols=150, rows=42, font_size=10,
    )

    # 22: observer in secure mode after attack attempts
    sh("./scripts/reset-cache.sh >/dev/null")
    curl(f'-o /dev/null -H "X-Forwarded-Host: campus-notices.example" {BASE}/')
    curl(f'-o /dev/null "{BASE}/notice?id=999"')
    curl(f'-o /dev/null "{BASE}/notice?id=999"')
    driver = new_driver()
    try:
        driver.get(BASE + "/lab")
        click_probe(driver, 0)   # HIT -> legitimate cached home page
        click_probe(driver, 1)   # MISS -> legitimate notice
        click_probe(driver, 1)   # HIT  -> legitimate notice
        save_full_page(driver, "21_observer_secure.png", min_height=1000, max_height=2700)
    finally:
        driver.quit()

    # 23: secure home page in the browser
    sh("./scripts/reset-cache.sh >/dev/null")
    driver = new_driver()
    try:
        driver.get(BASE + "/")
        save_full_page(driver, "22_web_home_secure.png")
    finally:
        driver.quit()

    # 24: responsive mobile layout (secure home page)
    sh("./scripts/reset-cache.sh >/dev/null")
    driver = new_driver(width=430, height=900)
    try:
        driver.get(BASE + "/")
        save_full_page(driver, "23_web_home_mobile_secure.png", width=430, min_height=900, max_height=2400)
    finally:
        driver.quit()

    # 25: complete test suite in secure mode
    terminal_shot(
        "24_pytest_secure_full",
        r'''
run 'python3 -m pytest tests -q -rs --tb=short 2>&1 | tail -n 12'
''',
        cols=150, rows=26, font_size=10,
    )


# ---------------------------------------------------------------------------
# Phase X: unit tests and cache expiry
# ---------------------------------------------------------------------------


def phase_extra():
    terminal_shot(
        "25_pytest_unit_tests",
        r'''
run 'python3 -m pytest tests/test_app_unit.py -q 2>&1 | tail -n 4'
''',
        cols=150, rows=14, font_size=11,
    )

    terminal_shot(
        "26_expiry_test_short_ttl",
        r'''
run './scripts/run-expiry-test.sh 2>&1 | grep -E "Deploying|PASSED|passed|failed|Restoring|Cache expiry|test_live_lab"'
''',
        cols=150, rows=18, font_size=10,
    )

    # Leave the secure environment deployed.
    sh("./scripts/deploy.sh secure >/tmp/shots_deploy_final.log 2>&1")


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "v"
    SHOTS.mkdir(parents=True, exist_ok=True)
    if phase == "v":
        phase_vulnerable()
    elif phase == "s":
        phase_secure()
    elif phase == "x":
        phase_extra()
    else:
        print("Usage: capture_screenshots.py [v|s|x]")
        sys.exit(2)
