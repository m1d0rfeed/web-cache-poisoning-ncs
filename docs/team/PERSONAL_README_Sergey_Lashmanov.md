# Personal README — Sergey Lashmanov

**Work package 04 — Testing, Automation, and Integration**
**Suggested Git branch:** `feature/04-testing-documentation`

## 1. Assigned responsibilities

- Deployment automation and integration of all work packages.
- Automated verification scripts (integration tests, test orchestration, end-to-end demo).
- Collection of real test results and evidence.
- Documentation integration: final README, test plan/results, screenshots index.
- Preparation of the demonstration: recording guide, voiceover script, timeline and screenshots.
- Compilation of the final academic report (Markdown and PDF exported from Obsidian) with the whole team's inputs.
- Final packaging and quality assurance.

## 2. Files owned by this work package

| Path | Purpose |
|---|---|
| `tests/conftest.py` | Session fixtures: live lab detection, cache reset, mode-specific fixtures (`vulnerable_lab`, `secure_lab`). |
| `tests/test_live_lab.py` | 16 live integration tests: container health, loopback-only publishing, availability, headers, cache lifecycle, reset, vulnerable Scenario A/B, TTL expiry, secure prevention, legitimate caching. |
| `scripts/run-tests.sh` | Orchestrates unit tests and live tests in both environments (`all`, `vulnerable`, `secure`, `unit`). |
| `scripts/run-expiry-test.sh` | Deploys vulnerable with `CACHE_TTL_SECONDS=6`, runs the expiry test, restores the default deployment. |
| `scripts/demo.sh` | Complete end-to-end demonstration script: vulnerable attacks, switch to secure, retests with assertions. |
| `docs/testing/TEST_PLAN.md`, `TEST_RESULTS.md` | Test strategy, coverage matrix, actual results. |
| `docs/results/` | Real logs: `test_results_unit.txt`, `test_results_vulnerable.txt`, `test_results_secure.txt`, `test_results_expiry.txt`, `demo_run.txt`, `evidence/*`. |
| `docs/screenshots/capture_screenshots.py`, `SCREENSHOTS_INDEX.md` | Reproducible capture tooling and index for 28 real screenshots. |
| `demo/DEMO_RECORDING_GUIDE.md`, `demo/voiceover_en.txt`, `demo/demo_timeline.txt` | Recording guide, synchronized narration, scene timeline. |
| `report/report.md`, `report/report.pdf`, `report/obsidian/ncs-print.css` | Final report in Markdown, its PDF exported from Obsidian, and the Obsidian print stylesheet. |
| `README.md` (final sections), `PROJECT_STATUS.md` | Final usage documentation and project status. |

## 3. Implementation explanation

**Test architecture.** Tests are split by cost and dependency. Flask unit tests
load `app/app.py` as a fresh module with `LAB_MODE` set per test, so both modes
can be verified without Docker. Live tests talk to `http://127.0.0.1:8088` with
`requests`, reset the cache through `scripts/reset-cache.sh`, and inspect Docker
state with `docker compose` commands. Tests that only make sense in one mode
are skipped with an explicit reason in the other environment, so a single
`pytest tests` command is meaningful in both.

**Determinism.** The cache lives in a `tmpfs` inside the Nginx container.
`reset-cache.sh` restarts that container and waits for `/healthz`; every live
test that depends on a cold cache uses the `clean_cache` fixture. Container
health is polled for up to 15 seconds before assertion because a restart
temporarily resets the Docker health state to `starting`.

**Expiry verification.** The default TTL is 300 s, too long for a fast test
run. `test_vulnerable_cached_error_expires_after_ttl` is skipped with a clear
reason when TTL > 15 s, and `scripts/run-expiry-test.sh` deploys the vulnerable
environment with `CACHE_TTL_SECONDS=6`, runs only that test (it waits 8 s),
and restores the 300 s deployment. The real result is stored in
`docs/results/test_results_expiry.txt`.

**End-to-end demonstration.** `scripts/demo.sh` is both a demo and an
acceptance test: it deploys vulnerable mode, runs both PoC scripts, switches to
secure mode, repeats the attack requests with cURL and asserts that (a) the
poisoned host does not appear, (b) unknown `Host` is rejected, (c) 404s stay
`MISS` with `no-store`, (d) the valid notice is `200 MISS` then `200 HIT`, and
(e) the observer is `BYPASS`.

**Evidence.** All results in `docs/results/` and all screenshots were produced
by running the commands on the Kali VM. Terminal screenshots are real xterm
windows on Xvfb; browser screenshots are Chromium captures through Selenium;
Burp screenshots come from Burp Suite Community Edition driven through its UI.
`docs/screenshots/capture_screenshots.py` documents the exact commands and UI
actions for each image.

## 4. Reviewing and integrating this contribution (for Sergey)

The contribution archive is `04_Sergey_Lashmanov.zip` with this
PERSONAL_README, `files/` (full final state of the testing, automation,
documentation, screenshots, demo and report files), `patches/04_testing_documentation.patch`
and `CONTRIBUTION_GUIDE.md`.

Integration order: apply **last**, after work packages 01, 02 and 03. Some
files in this package update files from earlier packages (for example
`README.md`, `Makefile` targets are already complete, and `docs/screenshots/`
and `report/` depend on the diagrams from packages 01–03). The patch applies on
top of the stage-3 tree; if you integrate manually, copy `files/` over the
repository after merging 01–03.

```bash
# In your own clone, with your own GitHub account configured
cd web-cache-poisoning-ncs
git checkout main && git pull
git checkout -b feature/04-testing-documentation
unzip ../04_Sergey_Lashmanov.zip -d ../c04
git apply --check ../c04/patches/04_testing_documentation.patch
git apply ../c04/patches/04_testing_documentation.patch
# alternative: cp -a ../c04/files/. .
chmod +x scripts/*.sh

./scripts/run-tests.sh all
./scripts/run-expiry-test.sh
./scripts/demo.sh

git status
git add tests scripts docs report demo README.md PROJECT_STATUS.md
git commit -m "test(integration): add live laboratory tests and test runner"
git commit -m "test(automation): add expiry test and end-to-end demo script"
git commit -m "docs(testing): add test plan, real results and screenshot index"
git commit -m "docs(demo): add recording guide, voiceover and timeline"
git commit -m "docs(report): add final Markdown report, Obsidian PDF export and stylesheet"
git push -u origin feature/04-testing-documentation
```

## 5. Testing instructions

```bash
cd ~/web-cache-poisoning-ncs
./scripts/run-tests.sh all > /tmp/test_all.log 2>&1; echo "exit=$?"
grep -E "passed|failed|skipped|TEST RUN" /tmp/test_all.log

./scripts/run-expiry-test.sh > /tmp/test_expiry.log 2>&1; echo "exit=$?"
grep -E "PASSED|passed|failed|Cache expiry" /tmp/test_expiry.log

./scripts/demo.sh > /tmp/demo.log 2>&1; echo "exit=$?"
grep -E "POISONED|DENIAL OF SERVICE|MITIGATED|REJECTED|Demonstration finished" /tmp/demo.log
```

Expected: test run exit code 0; unit 23 passed; vulnerable 16 passed / 11
skipped; secure 24 passed / 3 skipped; expiry 1 passed; demo prints
`POISONED`, `DENIAL OF SERVICE`, `MITIGATED`, `REJECTED`, `Demonstration finished`.

## 6. Suggested commit messages

1. `test(integration): add conftest fixtures and live laboratory tests`
2. `test(automation): add run-tests.sh orchestration for both environments`
3. `test(automation): add short-TTL cache expiry verification script`
4. `feat(automation): add end-to-end demo script with mitigation assertions`
5. `docs(testing): add test plan, results and screenshot index`
6. `docs(demo): add recording guide, voiceover script and timeline`
7. `docs(report): add Markdown report, Obsidian print CSS and exported PDF`
8. `docs: finalize README and project status`

## 7. Short oral defense explanation

> My part is testing, automation and integration. I wrote live integration
> tests that deploy the real Docker lab and check container health, loopback
> isolation, normal caching, both attacks in the vulnerable environment and
> their prevention in the secure environment. The test runner executes unit
> tests, then the vulnerable stack, then the secure stack. Because the default
> cache TTL is five minutes, a separate script deploys with a six-second TTL to
> prove that a cached 404 really expires. I also built an end-to-end demo
> script that runs both attacks and then retests them after switching to secure
> mode, with assertions so the demo cannot silently pass if something breaks.
> All results in the report come from actual runs stored in `docs/results/`.

## 8. Potential professor questions and answers

**Q: How do you avoid flaky tests caused by leftover cache state?**
A: Any test that depends on a cold cache uses the `clean_cache` fixture.
It calls `scripts/reset-cache.sh`, which restarts Nginx and waits until
`/healthz` responds. Since the cache directory is a `tmpfs`, a restart
guarantees an empty cache and fresh cache-manager state.

**Q: Why are tests skipped instead of run in both modes?**
A: Some assertions are inherently mode-specific. For example, "the attack
works" cannot pass in secure mode, and "the attack is prevented" cannot pass in
vulnerable mode. Those tests are skipped with an explicit reason, and the
orchestrator runs the full suite once in each mode so every test actually runs
in the right environment. In the final secure run: 47 passed, 3 skipped, where
the 3 skipped are exactly the vulnerable-only tests.

**Q: What exactly does the expiry test do?**
A: It deploys vulnerable with `CACHE_TTL_SECONDS=6`, resets the cache, sends
the poisoning request `/notice?id=999` (404 MISS), verifies that `/notice?id=1`
returns 404 HIT, waits 8 seconds, and verifies that `/notice?id=1` returns 200
with the legitimate title again. Then it redeploys the default 300-second
vulnerable environment. The real run took about 9 seconds and passed.

**Q: How does the test suite check container health?**
A: `test_containers_are_running_and_healthy` runs `docker compose ps` with a
format template, verifies that both `app` and `nginx` are `running` and
`healthy`, and polls for up to 15 seconds because a cache-reset restart resets
the health state briefly. `test_nginx_is_published_on_loopback_only` checks that
Nginx maps to `127.0.0.1:8088` and that Flask's port 5000 is not published.

**Q: How do you know the screenshots and logs are real?**
A: The terminal screenshots are captured from live xterm windows that run the
actual commands at capture time; browser screenshots are taken by Selenium
against the running stack; Burp screenshots were taken from the real Burp UI
after sending requests through its proxy. The capture script is included in
`docs/screenshots/capture_screenshots.py`. Logs in `docs/results/` are direct
outputs of the scripts, and timestamps in the headers come from the servers.

**Q: What does the demo script assert in secure mode?**
A: It checks that a request with `X-Forwarded-Host` leaves the permanent link
as `http://127.0.0.1:8088/` and caches a legitimate `HIT`; that an unknown
`Host` is rejected; that two requests for `/notice?id=999` are both `404 MISS`
with `no-store`; and that `/notice?id=1` is `200 MISS` followed by `200 HIT`
with the legitimate title. If any condition fails, the script exits with an
error.

**Q: Why is the repository `main` branch still mostly a skeleton?**
A: The project is submitted by the team through separate work packages.
Diana's work package is completed and pushed on
`feature/01-infrastructure-diana`; the other packages are prepared as
contribution archives so each member can apply, test, commit with their own
GitHub account and open a pull request. The integration order is 01 → 02 → 03
→ 04. The complete integrated project is also included in the final archive
and in the contribution archives.

**Q: What would you add with more time?**
A: Run the test suite in GitHub Actions with Docker, add a GitHub branch
protection rule requiring the tests before merging, and record the voiceover
over the silent demonstration video that is already included. We could also
add an automated Burp/scanner check, but Burp Community automation is limited.
