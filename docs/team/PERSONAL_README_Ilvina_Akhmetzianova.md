# Personal README — Ilvina Akhmetzianova

**Work package 02 — Vulnerability Research**
**Suggested Git branch:** `feature/02-vulnerability-research`

## 1. Assigned responsibilities

- Research Web Cache Poisoning (Scenario A) and Cache-Poisoned Denial of Service (Scenario B).
- Build controlled local demonstrations with cURL and verify them manually in Burp Suite Community Edition.
- Perform root cause analysis and clearly separate WCP, cache-poisoned DoS and volumetric DoS.
- Collect experimental evidence (headers, HTML fragments, Nginx logs, observer results, Burp captures, screenshots).
- Document CWE identifiers and the CVSS v3.1 assessment for both scenarios.

## 2. Files owned by this work package

| Path | Purpose |
|---|---|
| `scripts/poc_scenario_a.sh` | Repeatable Scenario A demonstration with cURL against the vulnerable environment (asserts MISS → poisoned HIT, then resets the cache). |
| `scripts/poc_scenario_b.sh` | Repeatable Scenario B demonstration: baseline, poison request, blocked visitors, Nginx log entries, recovery after reset. |
| `docs/research/WEB_CACHE_POISONING.md` | Scenario A definition, distinction from CPDoS/DDoS, attack steps, evidence, impact, CWE-349/346/16, CVSS 4.0 Medium. |
| `docs/research/CACHE_POISONED_DOS.md` | Scenario B definition, distinction table (CPDoS vs WCP vs volumetric DoS), steps, evidence, CWE-444/16/754, CVSS 7.5 High. |
| `docs/research/ROOT_CAUSE_ANALYSIS.md` | Causal chains, necessary conditions, fix mapping and verification summary. |
| `docs/research/BURP_VERIFICATION.md` | Burp Suite manual procedure, observed results, screenshot checklist. |
| `docs/architecture/04_scenario_a_web_cache_poisoning.puml/.png`, `05_scenario_b_cache_poisoned_dos.puml/.png` | Attack-flow diagrams drawn in PlantUML. |
| `docs/results/evidence/` | Real captured outputs: `scenario_a_vulnerable.txt`, `scenario_b_vulnerable.txt`, `nginx_logs_vulnerable.txt`, `secure_retest_evidence.txt`, `burp_requests.txt`. |
| Screenshots `08`–`15`, `27`, `28` (evidence collected in this package; image files are captured and packaged by work package 04) | cURL attack/victim results, observer states, Nginx logs, Burp Repeater and HTTP history. |

## 3. Implementation explanation

**Scenario A.** The vulnerable configuration forwards the client header
`X-Forwarded-Host` to Flask and does not include it in the cache key. Flask in
vulnerable mode trusts it through `ProxyFix`, so the permanent link rendered in
the cached home page becomes `http://campus-notices.example/`. The PoC script
resets the cache, sends one attacker request (expects `MISS` and the modified
link), sends an independent visitor request (expects `HIT` with the same
modified link and the attacker's `X-Rendered-At`), prints the real Nginx log
entries and cleans up. A harmless reserved `.example` host is used, so no
external system is involved.

**Scenario B.** The vulnerable cache key is `"$scheme$host$uri"` and the
configuration contains `proxy_cache_valid 404`. The script first shows that the
valid notice `/notice?id=1` works with normal caching (`200 MISS` → `200 HIT`),
then resets the cache and sends a single request for `/notice?id=999`. The 404
page is stored under the key `/notice`. Visitors asking for `/notice?id=1`
receive `404 HIT` with "Notice #999 does not exist on the notice board."; a
request one second later shows that the error persists. After a controlled
cache reset the page returns to `200 MISS` with the correct heading. The
default-TTL behaviour of expiry is verified separately by the expiry test.

**Burp Suite.** Burp Community Edition 2026.7.2 was started in the isolated
virtual display. Requests were sent through Burp's proxy, captured in HTTP
history and opened in Repeater. The captured screenshots show the attacker
request with `X-Forwarded-Host` and the response HTML containing the poisoned
permanent link (Repeater), and the independent `burp-victim` request receiving
`X-Cache-Status: HIT` (HTTP history). Scenario B in Repeater is documented
step by step in `BURP_VERIFICATION.md`.

**CWE and CVSS.** Scenario A is mapped primarily to CWE-349 (accepting
extraneous untrusted data with trusted data; CAPEC-141), with CWE-346 and
CWE-16 as contributing weaknesses. Its lab-specific vector is
`CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:L/A:N` = 4.0 Medium; the report
explains that the real-world impact can be higher (`I:H` → 8.6) and why no CVE
was invented. Scenario B is mapped primarily to CWE-444 for the cache/origin
interpretation mismatch of the request target (the CWE text explicitly covers
caching one URL under another), with CWE-16 and CWE-754; its vector is
`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H` = 7.5 High.

## 4. Reviewing and integrating this contribution (for Ilvina)

The contribution archive is `02_Ilvina_Akhmetzianova.zip` and contains this
PERSONAL_README, `files/` (every new file at its final state),
`patches/02_vulnerability_research.patch` (a unified diff to apply on top of
work package 01) and `CONTRIBUTION_GUIDE.md`.

Integration order: apply **after** work package 01 (Diana) and **before**
work packages 03 and 04. This package only adds new files; it does not modify
Diana's application or Nginx files, so the merge should be conflict-free.

```bash
# In your own clone, with your own GitHub account configured
cd web-cache-poisoning-ncs
git checkout main
git pull
git checkout -b feature/02-vulnerability-research
unzip ../02_Ilvina_Akhmetzianova.zip -d ../c02
git apply --check ../c02/patches/02_vulnerability_research.patch
git apply ../c02/patches/02_vulnerability_research.patch
# alternative if the patch does not apply cleanly: cp -a ../c02/files/. .
chmod +x scripts/poc_scenario_a.sh scripts/poc_scenario_b.sh

./scripts/deploy.sh vulnerable
./scripts/poc_scenario_a.sh
./scripts/poc_scenario_b.sh
git status
git add scripts/poc_scenario_a.sh scripts/poc_scenario_b.sh docs/research docs/architecture docs/results/evidence docs/team/PERSONAL_README_Ilvina_Akhmetzianova.md
git commit -m "feat(research): add cache poisoning and CPDoS demonstrations and evidence"
git push -u origin feature/02-vulnerability-research
```

You may split the commit by topic using the suggested messages below. Do not
commit screenshots or logs that were not generated by your own run; re-run the
PoC scripts if you want fresh evidence files.

## 5. Testing instructions

```bash
./scripts/deploy.sh vulnerable
./scripts/reset-cache.sh
./scripts/poc_scenario_a.sh     # exits 0 only if the independent visitor gets the poisoned cached link
./scripts/reset-cache.sh
./scripts/poc_scenario_b.sh     # exits 0 only if victim gets 404 HIT and recovery returns 200
```

Both scripts refuse to run in the secure environment (exit code 2) because they
are positive vulnerability demonstrations. In secure mode the prevention is
verified by `tests/test_live_lab.py` and `tests/test_security_regression.py`.

Manual check in a second terminal:

```bash
./scripts/reset-cache.sh
curl -sS -H 'X-Forwarded-Host: campus-notices.example' http://127.0.0.1:8088/ | grep canonical-link
curl -sS http://127.0.0.1:8088/ | grep canonical-link           # same poisoned link, header X-Cache-Status: HIT
```

## 6. Suggested commit messages

1. `feat(research): add Scenario A web cache poisoning cURL demonstration`
2. `feat(research): add Scenario B cache-poisoned DoS cURL demonstration`
3. `docs(research): document web cache poisoning scenario with evidence and CWE/CVSS`
4. `docs(research): document cache-poisoned DoS and its difference from WCP and volumetric DoS`
5. `docs(research): add root cause analysis and Burp Suite verification guide`
6. `docs(research): add attack-flow evidence logs from the vulnerable laboratory`

## 7. Short oral defense explanation

> I tested both attacks against our running Docker lab. For web cache poisoning,
> we send one request with an `X-Forwarded-Host` header. Nginx caches the page
> without including that header in the cache key, and Flask trusts the header
> when it builds the permanent link. The next visitor gets a cached page whose
> link points to the attacker's host. For cache-poisoned DoS, we send one
> request for a non-existent notice. Its 404 page is cached under the same key
> as the valid notice because the cache key ignores the query string, so every
> visitor gets the cached error until it expires or we reset the cache. The
> first attack breaks content integrity; the second breaks availability. Neither
> is a volumetric attack: both need only one request, and the cache amplifies
> it. I also reproduced the header attack in Burp Repeater and verified the
> root causes, CWEs and CVSS scores.

## 8. Potential professor questions and answers

**Q: Is cache-poisoned DoS really different from web cache poisoning?**
A: Yes. In classical web cache poisoning the attacker makes the cache store
malicious or modified content, so the impact is on integrity. In cache-poisoned
DoS the cached object is a legitimate error response for another request, and
the impact is availability. Our Scenario A changes the permanent link in a 200
page; Scenario B makes a valid 200 page return a cached 404. Both abuse the
cache, but the payload, the victim's experience and the security property are
different.

**Q: Why is Scenario B not just a volumetric DoS?**
A: Our script sends one request. No traffic flood, no resource exhaustion. The
cache stores the 404 because it is configured to cache errors and because the
key ignores the query string. The cache then repeats the error for every
visitor, so a single request has a large effect.

**Q: Why does the attack work only when the cache is empty?**
A: The poisoned response is stored only on a cache miss. If a legitimate
response is already cached under that key, Nginx serves it and never contacts
Flask. In real systems attackers wait for TTL expiry or target pages that are
not cached yet; in the lab we use a deterministic cache reset before the attack
so every run is repeatable.

**Q: Why did you use `campus-notices.example`?**
A: It is a reserved `.example` domain defined for documentation and examples.
It cannot resolve to a real service, so the payload is harmless. The host
appears only as text in the page's permanent link.

**Q: How do you know the second client is independent?**
A: The visitor request is sent as a separate cURL call (or a separate browser
probe) with no `X-Forwarded-Host` header and a different User-Agent. It does not
share cookies or connection state with the attacker request, and Flask is not
contacted for it; the response comes from Nginx with `X-Cache-Status: HIT` and
the same `X-Rendered-At` as the attacker's render.

**Q: What do the Nginx logs prove?**
A: The custom log format records `cache=` and `xfh=`. In Scenario A the attacker
line shows `cache=MISS ... xfh="campus-notices.example"`, and the next line
with `xfh="-"` shows `cache=HIT`. In Scenario B the 404 line for `?id=999` is a
`MISS`, and the line for `?id=1` is a `HIT` with status 404. That connects the
cache decision to the real requests.

**Q: Why is the CVSS score for Scenario A only 4.0?**
A: Because we scored what the lab actually demonstrates: the attacker changes a
link to a harmless `.example` host, so integrity impact is Low, and storing the
entry before legitimate traffic requires timing (`AC:H`). With full content
injection in a production system, integrity would be High and the score rises
to 8.6. We state these assumptions explicitly rather than inflating the score.

**Q: Why CWE-444 for Scenario B? Is that not request smuggling?**
A: CWE-444 is about an HTTP intermediary interpreting requests inconsistently
with the origin. Here Nginx treats `/notice?id=1` and `/notice?id=999` as the
same cache key while Flask treats them as different resources. CWE-444's own
description lists associating one URL with another URL's cached page. The
framing-smuggling variant is not involved; the underlying inconsistency is.
We list CWE-16 and CWE-754 as configuration contributing factors.

**Q: Is there a CVE for this vulnerability?**
A: No. The vulnerable application is a custom teaching lab written by us, not a
published product, so there is no CVE and we did not invent one. The
weaknesses are mapped to CWEs and the class of attacks is documented in the
CPDoS paper from ACM CCS 2019.
