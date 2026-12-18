# Demo Recording Guide

This guide lets any team member record the complete demonstration on the Kali
VM without having developed the project. Everything is copy-paste. The target
is a **6-minute MP4 at 1920×1080, 30 fps**, without narration or music. You add
the English voiceover afterwards using `voiceover_en.txt`.

Files in this folder:

| File | Use |
|---|---|
| `DEMO_RECORDING_GUIDE.md` | This step-by-step recording manual. |
| `demo_timeline.txt` | Exact timeline: scenes, commands, expected results, transitions. |
| `voiceover_en.txt` | Narration text with timestamps matching the timeline. |
| `demo.mp4` | **Silent recorded demonstration (6:09, 1920×1080, 25 fps, H.264, no audio)** recorded on the Kali VM from live terminal and browser sessions. The team records the narration separately from `voiceover_en.txt` and can mux it onto this video (see below) or re-record with this guide. |

## 0. The recorded video in this archive

`demo/demo.mp4` is already recorded and included. It follows the scenes in
`demo_timeline.txt` (1920×1080, 25 fps, H.264, 369 s, no audio). To produce the
narrated version, record the text in `voiceover_en.txt` with your voice and
mux it onto the existing video:

```bash
ffmpeg -i demo/demo.mp4 -i narration.wav -map 0:v:0 -map 1:a:0 \
       -c:v copy -c:a aac -b:a 160k -shortest demo_narrated.mp4
```

The silent video was produced by `director.py`-style automation on a virtual
X display: real `xterm` terminals ran the actual project commands, and a real
Chromium window loaded the application and clicked the observer buttons; all
frames are screen captures of those windows. Use the rest of this guide only if
you want to re-record or improve the video.

## 1. Before you record (5 minutes)

1. Log in to the Kali desktop (not SSH), open a terminal and go to the project:
   ```bash
   cd ~/web-cache-poisoning-ncs
   ```
2. Make sure nothing else is using the lab containers and start from scratch:
   ```bash
   ./scripts/stop.sh
   ./scripts/deploy.sh vulnerable        # builds/starts the lab once; may take ~1 min the first time
   ./scripts/stop.sh                     # clean state before recording
   ```
3. Check your display resolution: `xrandr | grep '\*'` should show `1920x1080`.
   If not, set it in the display settings or run `xrandr --output <name> --mode 1920x1080`.
4. **Do a 30-second test recording** to check that the terminal font is readable
   at 1080p. Use a terminal font size of 14–16 pt, dark background, and a window
   of about 150 columns × 40 rows. Example: in the terminal preferences set the
   font to `DejaVu Sans Mono 15`.
5. Close notifications, chat apps and unrelated windows. Hide bookmarks in the
   browser if they contain personal data.

## 2. Windows to open before recording

| Window | What to open | Position / notes |
|---|---|---|
| **Terminal** (main) | `~/web-cache-poisoning-ncs`, clear screen (`clear`) | Left/top, large enough for ~150×40 characters. You will paste commands here. |
| **Browser** | Tab 1: `http://127.0.0.1:8088/` · Tab 2: `http://127.0.0.1:8088/lab` | Right side or full screen when needed; set zoom to 100%. Use Chromium or Firefox. |
| **Document viewer** (optional) | `docs/architecture/01_system_architecture.png`, `02_http_request_flow.png`, and `report/report.pdf` title page | For the intro and architecture scenes. `xdg-open docs/architecture/01_system_architecture.png` |
| **Burp Suite** (optional) | Burp Community, HTTP history / Repeater | Only needed for a short optional cut-away in Scene 8. You can skip it if short on time. |

Tip: keep a text editor with `demo/demo_timeline.txt` open on a second monitor
or use your phone. The commands and timings below are in the timeline file.

## 3. Start recording

**Option A — OBS Studio** (if installed): add a *Screen Capture* source for the
whole 1920×1080 display, set output resolution 1920×1080, 30 fps, record to
`demo/demo.mp4` (MKV/MP4), no audio track needed (or mute desktop audio).

**Option B — ffmpeg** (installed on the lab Kali VM). In a separate terminal
(not the one you will show), run:

```bash
cd ~/web-cache-poisoning-ncs
ffmpeg -f x11grab -video_size 1920x1080 -framerate 30 -i :0.0 \
       -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p \
       -movflags +faststart demo/demo.mp4
```

Replace `:0.0` with your `$DISPLAY` if different. Press `q` in that terminal to
stop the recording. Do not show this recording terminal in the capture.

## 4. Scene-by-scene instructions

The exact commands, expected output and narration references are in
`demo_timeline.txt`. Summary:

| Time | Scene | What you do | What you should see |
|---|---|---|---|
| 00:00–00:20 | 1. Introduction | Show `report/report.pdf` title page (or the project folder). | Project title and team names. |
| 00:20–00:50 | 2. Architecture | Show `01_system_architecture.png`, then `02_http_request_flow.png`. | Diagram readable on screen. |
| 00:50–01:20 | 3. Docker infrastructure | Terminal: `./scripts/deploy.sh vulnerable`, `docker compose ps ...`, `./scripts/healthcheck.sh`. | Both containers healthy; `127.0.0.1:8088->8080/tcp`; `"mode":"vulnerable"`. |
| 01:20–01:50 | 4. Normal caching | Terminal: reset cache, two curls for headers. Browser: home page then `/lab`, press "Probe both pages". | First `MISS`, second `HIT`; observer shows legitimate `200 / HIT`. |
| 01:50–02:40 | 5. Scenario A (WCP) | Terminal: reset; attacker curl with `X-Forwarded-Host`; visitor curl. Browser `/lab`: probe Home (poisoned red), probe Featured notice twice (green). Optional: Nginx logs. | Visitor gets `HIT` and permanent link `http://campus-notices.example/`. |
| 02:40–03:30 | 6. Scenario B (CPDoS) | Terminal: baseline notice, reset, attacker `?id=999`, visitor `?id=1` (404 HIT), one second later still 404 HIT. Browser `/lab`: probe Featured notice (404 HIT red) and Home (200). Terminal: reset and show recovery `200`. | Cached 404 served to valid notice; recovery after reset. |
| 03:30–04:30 | 7. Mitigation | Terminal: `./scripts/diff-configs.sh`, show secure config lines, `./scripts/deploy.sh secure`, `/healthz`. | Diff shows `444`, `$http_host`, `$is_args$args`, removal of 404 cache; health says `"mode":"secure"`. |
| 04:30–05:30 | 8. Retesting | Terminal: repeat Scenario A request + visitor + forged `Host`; reset; repeat Scenario B attempts; valid notice. Browser `/lab`: "Probe both pages". Optional: Burp Repeater. | Links stay `127.0.0.1:8088`; forged Host gives curl exit 52; 404s are `MISS` with `no-store`; notice is `200 MISS` then `200 HIT`; observer all green. |
| 05:30–06:00 | 9. Tests & conclusion | Terminal: `python3 -m pytest tests -q -rs --tb=short 2>&1 \| tail -n 10`. Hold on the result. | `47 passed, 3 skipped`. |

### Handy copy-paste cheat sheet

Copy the file `demo/demo_timeline.txt` sections into your terminal block by
block. If a command returns an error, stop recording, read section 6
(Troubleshooting), fix the state, and restart from the beginning of the scene.

## 5. Voiceover and final export

1. Record the narration in a quiet room using `voiceover_en.txt`. Read each
   `[mm:ss]` paragraph and start it at the same timestamp in the video. If your
   scenes are slightly longer or shorter, shift the following paragraphs by the
   same amount — the order of the text never changes.
2. In a video editor (Kdenlive, Shotcut, DaVinci Resolve, or ffmpeg), combine
   `demo.mp4` (video, muted) with the narration audio. Do **not** add background
   music. Export MP4, H.264 + AAC, 1920×1080, 30 fps, to `demo/demo.mp4`.
3. Watch the final video once and check:
   - [ ] Terminal text is readable at 1080p.
   - [ ] The poisoned link is visible on screen in Scene 5 (`campus-notices.example`).
   - [ ] The cached 404 is visible in Scene 6.
   - [ ] The configuration diff is visible in Scene 7.
   - [ ] All four retest checks are visible in Scene 8.
   - [ ] The final test summary (`47 passed, 3 skipped`) is visible in Scene 9.
   - [ ] Audio matches the timestamps in `voiceover_en.txt`.

## 6. Troubleshooting

| Symptom | Fix |
|---|---|
| `ERROR: the lab is not reachable at http://127.0.0.1:8088` | Run `docker compose ps`; wait 10 s and retry `./scripts/deploy.sh vulnerable`. |
| A test or command shows unexpected cache state | Run `./scripts/reset-cache.sh` before the scene and repeat the exact order from the timeline. |
| Port 8088 already in use | Another process is using it: `ss -ltnp \| grep 8088`. Stop it or change the mapping. Do not run the lab and another copy at the same time. |
| `curl: (52) Empty reply from server` | This is **expected** in Scene 8 when sending `Host: campus-notices.example` to the secure environment (Nginx `return 444`). |
| Scenario A does not poison the page | You are in secure mode or the cache was already warm. Run `./scripts/deploy.sh vulnerable` then `./scripts/reset-cache.sh` and attack first. |
| Scenario B visitor gets 200 instead of 404 | The cache already had the valid notice (`?id=1` caches the same key in vulnerable mode). Run `./scripts/reset-cache.sh` and send `?id=999` before requesting `?id=1`. |
| Observer shows `Not probed yet` | Press "Probe now" or "Probe both pages". The observer does not auto-probe so that it does not warm the cache before an attack. |
| Browser shows an old page | Press Ctrl+Shift+R once, or the cache is warm; the observer is never cached, but the public page may be a `HIT` from the lab cache (which is the point). |
| No sound in the recording | Expected — the screen recording has no audio; narration is added in post-production. |

## 7. If you want to submit without re-recording

The silent `demo/demo.mp4`, this guide, `voiceover_en.txt` and
`demo_timeline.txt` are all included in the archive. You only need to record
and add the voiceover if the course requires narration; the video itself shows
every demonstration step live. All technical evidence is also available as 28
real screenshots, the automated `./scripts/demo.sh` run log in
`docs/results/demo_run.txt`, and the test result logs in `docs/results/`.
