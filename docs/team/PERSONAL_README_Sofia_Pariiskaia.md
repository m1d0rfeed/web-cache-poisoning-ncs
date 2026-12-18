# Personal README — Sofia Pariiskaia

**Work package 03 — Mitigation and Security Engineering**
**Suggested Git branch:** `feature/03-mitigation`

## 1. Assigned responsibilities

- Design and implement the secure Nginx configuration.
- Choose cache-security mechanisms based on the actual root causes.
- Verify and, where needed, strengthen application-level controls in secure mode.
- Compare the vulnerable and secure configurations and document every change with its reasoning and trade-offs.
- Verify the mitigations with security regression tests and cURL retests.
- Confirm that legitimate HTTP caching is preserved after mitigation.

## 2. Files owned by this work package

| Path | Purpose |
|---|---|
| `nginx/secure/default.conf.template` | Secure Nginx configuration: default server `return 444`, `server_name 127.0.0.1 localhost`, `X-Forwarded-Host $http_host`, cache key with `$is_args$args`, `proxy_cache_valid 200` only, `BYPASS` locations, same log format. |
| `tests/test_security_regression.py` | 5 secure-mode unit tests and 6 live secure regression tests. |
| `scripts/diff-configs.sh` | Prints the full unified diff between the vulnerable and secure Nginx templates. |
| `docs/mitigation/MITIGATION.md` | Change-by-change analysis: original behaviour, problem, exact change, why, how it prevents the attack, limitations/trade-offs, retest results. |
| `docs/architecture/06_mitigated_request_processing.puml/.png` | Mitigated request-flow diagram (PlantUML source and rendered PNG). |
| `docs/results/evidence/secure_retest_evidence.txt` | Captured cURL retest output in the secure environment (XFH ignored, Host 444, 404 `no-store`, valid notice `200 MISS → HIT`). |
| Screenshots `17`–`22`, `24` (evidence collected in this package; image files are captured and packaged by work package 04) | Secure deployment, functional config diff, Scenario A retest, Scenario B retest, secure observer, full secure test run. |

The application-side secure controls live in `app/app.py` (`LAB_MODE=secure`):
`ProxyFix` is not enabled, the hostname is checked against `ALLOWED_HOSTS`, and
4xx responses receive `Cache-Control: no-store`. They are exercised by the
tests in this package even though the file was created by work package 01.

## 3. Implementation explanation

**Scenario A fix (Nginx + Flask).** The secure Nginx template adds a default
server that returns `444` for any `Host` other than `127.0.0.1` or `localhost`.
Requests for allowed hosts enter a dedicated server block that overwrites
`X-Forwarded-Host` with the already validated `$http_host`; the client value is
never forwarded. In Flask secure mode `ProxyFix` is not installed and
`before_request` rejects hostnames outside `ALLOWED_HOSTS` with HTTP 400. The
response no longer depends on any unkeyed header, so caching it is safe.

**Scenario B fix (Nginx + Flask).** The cache key becomes
`"$scheme$host$uri$is_args$args"`, so every distinct query string has its own
entry. The `proxy_cache_valid 404` line is removed; only `200` responses are
cached. In secure mode Flask also sends `Cache-Control: no-store` on 400/404
responses. Errors are never stored, while `/` and `/notice?id=1` still go
`MISS → HIT` with the configured TTL.

**Why caching is not simply disabled.** Disabling the cache would remove the
performance benefit that motivated the proxy. The secure configuration keeps
`proxy_cache campus_cache` and `proxy_cache_valid 200` active; tests assert
both `HIT` responses and distinct query-string entries. What changes is which
requests may fill the cache and under which keys.

**Configuration diff.** `./scripts/diff-configs.sh` shows the complete diff.
The functional changes are five lines: `return 444`, the new application server
with `server_name`, overwriting `X-Forwarded-Host`, the extended cache key, and
the removal of the 404 cache rule. The remaining diff is comments, the
`X-Lab-Mode` label, and documentation.

**Verification.** In secure mode, Scenario A attempts leave the cache clean
(`200 MISS` with the legitimate link, then `HIT` with the same clean link);
`Host: campus-notices.example` is closed by Nginx (curl exit code 52). Scenario
B attempts return `404 MISS` with `no-store` every time, and `/notice?id=1`
returns `200 MISS` then `200 HIT` with the legitimate heading. The complete
pytest run in secure mode reports 47 passed and 3 skipped (the vulnerable-only
tests).

## 4. Reviewing and integrating this contribution (for Sofia)

The contribution archive is `03_Sofia_Pariiskaia.zip` with this
PERSONAL_README, `files/` (final versions of the secure config, tests, docs,
diagram), `patches/03_mitigation.patch` and `CONTRIBUTION_GUIDE.md`.

Integration order: apply **after** work packages 01 and 02 and **before** work
package 04. The patch only adds new files (the secure template, the regression
test file, documentation, diagram); it does not modify existing files.

```bash
# In your own clone, with your own GitHub account configured
cd web-cache-poisoning-ncs
git checkout main && git pull
git checkout -b feature/03-mitigation
unzip ../03_Sofia_Pariiskaia.zip -d ../c03
git apply --check ../c03/patches/03_mitigation.patch
git apply ../c03/patches/03_mitigation.patch
# alternative: cp -a ../c03/files/. .
chmod +x scripts/diff-configs.sh

./scripts/deploy.sh secure
./scripts/healthcheck.sh
python3 -m pytest tests/test_security_regression.py -v -rs
./scripts/diff-configs.sh | less

git status
git add nginx/secure scripts/diff-configs.sh tests/test_security_regression.py docs/mitigation docs/architecture/06_mitigated_request_processing.png docs/results/evidence/secure_retest_evidence.txt docs/team/PERSONAL_README_Sofia_Pariiskaia.md
git commit -m "feat(security): add secure Nginx config with host, header and cache key fixes"
git commit -m "test(security): add regression tests for both mitigated scenarios"
git push -u origin feature/03-mitigation
```

Use separate commits per topic as suggested below. Do not alter the vulnerable
configuration: it is required for the demonstrations.

## 5. Testing instructions

```bash
# unit + live secure regression tests (live tests run only in secure mode)
./scripts/deploy.sh secure
python3 -m pytest tests/test_security_regression.py -v -rs     # 11 passed in secure mode

# manual retest
./scripts/reset-cache.sh
curl -sS -D - -o /dev/null -H 'X-Forwarded-Host: campus-notices.example' http://127.0.0.1:8088/ | grep -iE 'HTTP/|X-Cache-Status|X-Lab-Mode'
curl -sS http://127.0.0.1:8088/ | grep -o 'id="canonical-link">[^<]*'
./scripts/reset-cache.sh
curl -sS -D - -o /dev/null 'http://127.0.0.1:8088/notice?id=999' | grep -iE 'HTTP/|X-Cache-Status|Cache-Control'
curl -sS 'http://127.0.0.1:8088/notice?id=1' | grep -o '<h1>[^<]*'
./scripts/reset-cache.sh
curl -sS -D - -o /dev/null http://127.0.0.1:8088/ | grep -i x-cache-status   # MISS
curl -sS -D - -o /dev/null http://127.0.0.1:8088/ | grep -i x-cache-status   # HIT (caching preserved)
```

In the vulnerable environment the six live tests in
`test_security_regression.py` are skipped with the reason "secure regression
tests require secure mode"; the five unit tests still run.

## 6. Suggested commit messages

1. `feat(security): add secure Nginx configuration with host allowlist and header normalization`
2. `feat(security): include query string in cache key and cache only 200 responses`
3. `test(security): add secure-mode regression tests for both scenarios`
4. `docs(security): document mitigation decisions, trade-offs and configuration comparison`
5. `docs(architecture): add mitigated request processing diagram`
6. `docs(team): add Sofia personal README with defense notes`

## 7. Short oral defense explanation

> I implemented the mitigations in the secure Nginx configuration, working from
> the two root causes. For web cache poisoning, the proxy must not trust
> client-supplied forwarding headers and must only accept allowed Host values.
> The default server closes unknown hosts with 444, and Nginx overwrites
> `X-Forwarded-Host` with the validated host. Flask also stops trusting the
> header and checks the hostname itself. For cache-poisoned DoS, the cache key
> now includes the query string, and only 200 responses are cached; the 404
> rule is removed and Flask marks errors as `no-store`. I did not disable
> caching: the tests show that `/` and `/notice?id=1` still get a `MISS` and
> then a `HIT`. The regression tests prove that both attacks fail in the secure
> environment and that legitimate caching still works.

## 8. Potential professor questions and answers

**Q: Why not simply add `Vary: X-Forwarded-Host` to the response?**
A: That would make the cache store a separate copy for every header value,
including attacker-chosen ones. It does not stop the attacker from filling the
cache with a poisoned variant and it fragments the cache. The correct fix is to
stop trusting the client header, so the response no longer varies by it.
`Vary` is useful for legitimate dimensions such as encoding or language, not
for untrusted forwarding headers.

**Q: Why keep the cache enabled instead of turning it off?**
A: The cache is a legitimate performance component. The vulnerability came from
which responses were cached and under which keys, not from caching itself. Our
tests show `HIT` responses and separate cache entries for `?id=1` and `?id=2`,
so the mitigation preserves the benefit.

**Q: What happens if someone adds a cache rule for 404 again in the future?**
A: Nginx respects the upstream `Cache-Control: no-store` header that Flask sends
on 400/404 responses in secure mode, so a 404 would still not be stored. That
is the defence-in-depth layer. The regression test checks both the header and
the repeated `MISS`.

**Q: Why does the default server return 444 instead of 400 or 404?**
A: `444` closes the connection without sending a response. It avoids creating
any cacheable error object and saves resources, which is a common Nginx pattern
for rejecting unknown hosts. A `400` from the application also works — we test
it at the Flask layer — but at the edge `444` is cleaner.

**Q: Is the `Host` header part of the cache key?**
A: Yes, Nginx's default key includes `$host`. Our explicit key includes `$host`
as well. The problem in vulnerable mode was not that `Host` was unkeyed, but
that an attacker could set `X-Forwarded-Host` to an arbitrary value while the
key stayed the same. With the allowlist, only `127.0.0.1` and `localhost` can
reach the cache, so the host dimension is both keyed and restricted.

**Q: What are the trade-offs of including the full query string in the key?**
A: Every distinct query string is cached separately, so tracking parameters
reduce the hit ratio. We accepted this for correctness and simplicity. In a
larger site we would normalise the key with an allowlist of meaningful
parameters instead of dropping all arguments.

**Q: Where is the `Cache-Control` logic implemented?**
A: In Flask `after_request` in `app/app.py`. Public 200 pages get
`public, max-age=<CACHE_TTL_SECONDS>`; `/lab` and `/healthz` get `no-store`;
secure-mode 4xx responses get `no-store`. Nginx adds `X-Cache-Status` and
`X-Lab-Mode` and respects the upstream caching headers.

**Q: How did you verify that the secure mode is not just breaking all caching?**
A: `test_secure_live_legitimate_caching_still_works` and the live integration
tests assert `200 MISS` followed by `200 HIT` for `/` and `/notice?id=1`, the
same `X-Rendered-At` on the HIT, `Cache-Control: public, max-age=300`, and a
separate cache entry with the correct title for `/notice?id=2`. Screenshots
`19`, `20` and `21` show the same results from cURL and the browser observer.

**Q: Could an attacker still poison the cache through another unkeyed header?**
A: In this lab the response only depends on the request host for absolute URLs,
and the host is now validated and overwritten. Other client headers are not
reflected into cached content. For a real application we recommend a general
rule: every input that changes a cacheable response must be either in the key
or removed at the edge, and the cache policy should only allow explicitly
reviewed status codes.

Final verification (16 December 2026): reviewed the integrated mitigation configuration, security tests, and report sections 13, 14, and 15 at commit 8bc59bd.
