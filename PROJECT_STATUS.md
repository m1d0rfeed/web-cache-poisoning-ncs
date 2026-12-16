# Project Status — Web Cache Poisoning: Denial of Service Attack and Mitigation

**Last updated:** 16 December 2026
**Course:** Network and Cyber Security · Innopolis University · Application Security group project
**Team:** Diana Kalugina, Ilvina Akhmetzianova, Sofia Pariiskaia, Sergey Lashmanov

## 1. Overall status

The technical project is **complete, tested and packaged**. The full laboratory,
both vulnerability demonstrations, both mitigations, the automated test suite,
the 28 real screenshots, the silent demonstration video (`demo/demo.mp4`), the
recording/narration materials, the academic report (Markdown source and PDF
exported from Obsidian), the PlantUML diagram sources, the contribution archives
and the final archive are present. Diana Kalugina's work
package 01 is pushed to GitHub; work packages 02–04 are prepared as contribution
archives for their owners to apply, test, commit with their own GitHub accounts
and push.

Two items are intentionally left for the team:

1. **Voiceover and public video link** — the silent 6:09 demonstration video
   (`demo/demo.mp4`, 1920×1080, 25 fps, no audio) is recorded and included. The
   timestamped English narration is in `demo/voiceover_en.txt`; the team records
   the voiceover, muxes it onto the video (command in
   `demo/DEMO_RECORDING_GUIDE.md`) and adds the public link (for example
   YouTube) to Moodle/README when required.
2. **Pushing branches 02–04** — these must be committed by the respective team
   members with their own GitHub accounts; the archive provides patches,
   complete files, personal READMEs, suggested commit messages and testing
   instructions. The order is 01 → 02 → 03 → 04.

## 2. Deliverable checklist

| Deliverable | Status | Location / evidence |
|---|---|---|
| Flask application + UI + observer | ✅ Complete, tested | `full_project/app/`; 23 unit tests pass |
| Dockerfile, Compose, isolation, health checks | ✅ Complete | `full_project/Dockerfile`, `docker-compose.yml`; only `127.0.0.1:8088` published |
| Vulnerable Nginx configuration | ✅ Complete | `full_project/nginx/vulnerable/default.conf.template` |
| Secure Nginx configuration | ✅ Complete | `full_project/nginx/secure/default.conf.template` |
| Scenario A — Web Cache Poisoning | ✅ Reproduced and documented | `poc_scenario_a.sh`, `docs/research/WEB_CACHE_POISONING.md`, evidence logs, screenshots 08–10, 27–28 |
| Scenario B — Cache-Poisoned DoS | ✅ Reproduced and documented | `poc_scenario_b.sh`, `docs/research/CACHE_POISONED_DOS.md`, evidence logs, screenshots 12–15, 26 |
| Root cause analysis, CWE, CVSS, distinction | ✅ Complete | `docs/research/ROOT_CAUSE_ANALYSIS.md`, report sections 7, 11, 12 |
| Mitigations and configuration changes | ✅ Implemented and analysed | `docs/mitigation/MITIGATION.md`, report sections 13–14 |
| Automated tests (unit, regression, live, expiry) | ✅ All pass | 23 unit; 16 passed/11 skipped vulnerable; 24 passed/3 skipped secure; 47 passed/3 skipped full secure; 1 expiry passed |
| End-to-end demo script | ✅ Exit code 0 | `scripts/demo.sh`, `docs/results/demo_run.txt` |
| Real screenshots (15–25 required) | ✅ 28 captured | `screenshots/` (also `full_project/docs/screenshots/`) |
| Academic report | ✅ Markdown + PDF (Obsidian export), 19 pages (shortened to the required sections) | `report/report.md`, `report/report.pdf`; print snippet `report/obsidian/ncs-print.css`; natural prose, long dashes removed, redesigned cover without banner/university/course lines, 16 figures, 8 tables |
| Diagrams | ✅ PlantUML sources + PNGs | `docs/architecture/01–06_*.puml` rendered with PlantUML 1.2026.10 to matching PNG files via `render_diagrams.sh`; embedded in the report |
| Team personal READMEs | ✅ Complete | `full_project/docs/team/`, inside each contribution archive |
| GitHub repository | ✅ Public, `main` + branch 01 pushed | <https://github.com/m1d0rfeed/web-cache-poisoning-ncs> |
| Diana Kalugina branch and commits | ✅ Pushed and verified | `feature/01-infrastructure-diana` at `b7a7e08`; commits `ce8a06d`, `aaa3afd`, `97332fe`, `364f9ad`, `b7a7e08` |
| Contribution archives (01–04) | ✅ Prepared | `contributions/01_Diana_Kalugina.zip` … `04_Sergey_Lashmanov.zip` |
| Demo guide, voiceover, timeline | ✅ Complete | `demo/DEMO_RECORDING_GUIDE.md`, `voiceover_en.txt`, `demo_timeline.txt` |
| Demonstration video `demo.mp4` | ✅ Recorded (silent) and included | `demo/demo.mp4` — 6:09, 1920×1080, 25 fps, H.264, 5.1 MB, no audio; recorded from live terminal and browser sessions. Team records the English voiceover from `voiceover_en.txt` and may mux/upload it. |
| Burp Suite verification | ✅ Captured for Scenario A; Scenario B manual guide | screenshots 27–28; `docs/research/BURP_VERIFICATION.md` |
| Docker Hub publishing of the custom app image | ℹ️ Not published (not required) | Base images on Docker Hub (`python`, `nginx`); app image built locally from `Dockerfile` |
| CI pipeline (optional) | ℹ️ Not configured | Tests are scripted and can be added to GitHub Actions later |

## 3. Verified GitHub state

| Item | Value |
|---|---|
| Repository | <https://github.com/m1d0rfeed/web-cache-poisoning-ncs> |
| `main` | `11d07f9e44f33f00709474b8b798586c5f81a58b` — `chore: initialize repository` |
| `feature/01-infrastructure-diana` | `b7a7e08866b6eb88fd6060f02c7c2983772e8218` — 5 commits on top of `main` |
| Author identity | `Diana Kalugina <132262468+m1d0rfeed@users.noreply.github.com>` (repo-local config) |
| Compare link | <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/compare/main...feature/01-infrastructure-diana> |

Commit links:

- <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/ce8a06d6aa77deaf8d7dde131af632b806fc5338> — application and unit tests
- <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/aaa3afd31527d0de663f123304e21db9710bd545> — Docker infrastructure and scripts
- <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/97332fe979b4dfcaa1eedaae5310d8a85d8e610a> — vulnerable Nginx configuration
- <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/364f9adc0a74817bf25528ac363b2547ea5f4cef> — architecture documentation and diagrams
- <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/b7a7e08866b6eb88fd6060f02c7c2983772e8218> — README and personal README

## 4. Final QA performed

- Clean stop and clean deployment of the vulnerable and secure environments: both containers healthy; Nginx reachable only via `127.0.0.1:8088`.
- Verified both vulnerability scenarios with cURL, browser observer, Nginx logs and Burp Suite.
- Verified both mitigations, including unknown `Host` rejection and query-string separation.
- Verified legitimate caching (`MISS → HIT`), cache reset, and real cache expiry with a 6-second TTL.
- Ran the full test suites and the end-to-end demo script; saved all outputs in `docs/results/`.
- Redesigned the web interface as a minimal dark application (one theme for all pages, compact tables, muted accent, state colours only for results) and recaptured the eight browser screenshots.
- Exported the shortened Markdown report to PDF with Obsidian 1.15.1 (A4, print snippet `ncs-print.css`), inspected the 19 pages: 16 figures, 8 tables, redesigned cover with no banner/university/course lines, zero em/en dashes; checked that all 21 section headings, CWE/CVSS vectors and the demo-video reference are present in the PDF.
- Verified the final ZIP archive structure and the absence of keys, credentials, virtual environments and caches.
- Verified the GitHub repository, branch and commit pages.
- Verified `demo/demo.mp4`: 369 s (6:09), 1920×1080, 25 fps, H.264, yuv420p, 9,225 frames, no audio; inspected frames from every scene (terminal commands and outputs, observer pages with real probe results, diagrams, test summary, outro).

## 5. Remaining manual actions

1. **Voiceover for `demo/demo.mp4`** — the silent video is already in `demo/`. Record the narration from `demo/voiceover_en.txt`, mux it onto the video (for example `ffmpeg -i demo/demo.mp4 -i narration.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 160k -shortest demo_narrated.mp4`), upload it to YouTube (unlisted/public) or Moodle and add the link to the README/submission. Re-recording is optional; `demo/DEMO_RECORDING_GUIDE.md` explains both paths.
2. **Ilvina, Sofia, Sergey:** apply your contribution archive on top of the previous work package, run the listed tests, commit with the suggested messages using your own Git identity, push `feature/02-vulnerability-research`, `feature/03-mitigation`, `feature/04-testing-documentation` and open pull requests in order (see `SUBMISSION_GUIDE.md`). Do not push someone else's commits under your account.
3. **Moodle submission:** each team member uploads the report (`report/report.pdf`; source `report/report.md`) and adds the demonstration video link when available.
4. Optional: create a GitHub release or upload the final ZIP to a cloud drive for the professor; optionally capture Burp Repeater screenshots for Scenario B using the steps in `BURP_VERIFICATION.md`.

## 6. Known limitations

- The expiry test needs a short TTL; it is skipped in the default 300-second run and executed separately by `scripts/run-expiry-test.sh` (verified, passed).
- Burp Suite Community is a GUI tool with no automation API in the installed version; Scenario A is captured in Burp screenshots, Scenario B in Burp is documented as a manual checklist (Scenario B is fully covered by cURL and observer evidence and automated tests).
- The report and screenshots were produced on Kali with DejaVu-substituted fonts in LibreOffice; layout was inspected in the generated PDF.
- No CVE exists for this custom laboratory application; the report explains the CWE/CAPEC/CVSS mapping and explicitly avoids inventing an identifier.
