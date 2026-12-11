# HANDOFF — the baton

Written 2026-10-10 ≈13:30 UTC by the Claude instance that built everything so far, for the next instance (and for the user).
Update this file at the end of every working session: *state → what changed → what's next → what you need from the user*.

## 0. The user's goal (updated 2026-10-11) — read before choosing work
The owner's goal is to build this into a business, not only a research record (personal details: OPS_LOCAL.md, gitignored). Honest read given to them: trading $500 will not be the business
(four tested ideas failed costs; carry projects ~$25–40/yr). Routes discussed: (1) freelance quant/data work (user is open to contacting individuals),
(2) a paid data/research product (e.g. a public HIP-3/funding analytics page built from `data/hip3` and the scorer), (3) tools (tamper-evident paper trading, backtest harness),
(4) managed money later (needs record + licences; HK SFC rules — check). Keep the carry run as the free credential. Selling signals/advice may be regulated: say so, don't give
personalised investment advice. Still needed from the user: hours per week, whether to start with a product or a service offer, jurisdiction constraints. Do NOT keep adding
small-edge strategy trials; more research should serve the business (assets, evidence, write-ups) or a genuinely different idea.

## 0d. AWS is EMPTY ($0/month) since 2026-12-11 — read before any server work
- Deleted at the owner's request: the old `stat-arb-bot` instance + disk, the S3 bucket, all instances/volumes. All-region scan: no instances, volumes,
  IPs, snapshots or buckets. Kept (free): the `cap-5usd` budget alert (emails the owner at $2 and $5), IAM role, key pair, security group.
  The account is pay-as-you-go: anything started later is billed.
- **The only copies of the data are on the owner's Mac (gitignored):** `data/s3_archive/` (L2 order books 2026-10-10 to 2026-11-26 + history pulls;
  26,902 files, 3,275,151,624 bytes, verified identical to S3) and `data/recovery/disk_shadow.tgz` (the carry forward log, 513,253 records, chain OK).
  Suggest the owner back these up off the Mac.
- `scripts/check_server.sh`, `deploy/*` and the `.env.local` host/bucket values now point at deleted resources.

## 0c. Outcome of 2026-12-11 recovery (READ THIS)
- The carry forward run crashed 2026-10-21 and crash-looped (DNS failure at start-up) until the account closed: **only 11.5 days of data; pre-registration
  INCOMPLETE** (research_log DEV-02). Log recovered intact to data/recovery/disk_shadow.tgz. Recovery cost: a few cents of EC2 time.
- AWS now: paid plan, $5/month budget alert to the owner's email. Deleted: hl-recorder instance + disk, temporary instances. **Formerly remaining, now deleted (see 0d):**
  `stat-arb-bot` t3.micro (stopped; 8 GB disk, about $0.77/month; the owner's pre-project bot) and the S3 bucket (~3.4 GB of L2 + history, about $0.09/month).
- Nothing is running anymore. Any future forward test needs start-up retries, an external health check with alerts, and a new pre-registration.

## 0b. Session 2026-12-11 (after a ~2-month gap)
- Created private repo `Pustak-007/hyperliquid-quant-research` (remote `showcase`) via the user's Edge browser (Claude in Chrome extension works in Edge), rewrote README.md as a showcase, pushed to both remotes.
- **Server NOT checked**: SSH reset (VPN exit IP changed) and `aws login` expired. The carry forward run passed its 8-week minimum ~2026-12-04; next step is user `aws login` + `./scripts/allow_my_ip.sh`, then check_server.sh, pull the log, run tearsheet.py, and update the README results row (currently "Running; final scoring pending").
- **RISK (2026-12-11): AWS account may be closed/suspended.** `aws login` sign-in returned a 404 for the user; they recall an AWS email about expiry (date unknown). SSH to the box: TCP port 22 opens, then the handshake resets (cause unknown: VPN allow-list, or the instance is gone and the address reassigned). The carry forward log exists ONLY on the instance and in S3: no local copy. If the account was closed, AWS (believed, unverified) keeps data ~90 days post-closure and the account can be reopened/upgraded in that window. First step once access returns: download data/shadow and the S3 bucket to the Mac. If the data is lost, disclose it in research_log as a deviation (the forward test could not be scored) rather than re-running it silently.
- **CONFIRMED (AWS email of 2026-12-10): the AWS account was CLOSED because all free-plan credits were used** (earlier emails: $49, $24, $9 remaining). Access and all content (EC2 instance, S3 bucket with the carry forward log) are restored only by **upgrading to a paid plan by 2027-03-09**; after that everything is permanently deleted. The forward run lasted ~2026-10-09 → ~2026-12-10 (~8.8 weeks, past the 8-week minimum), so the log is scoreable IF recovered. Recovery plan (user's money, user's decision): upgrade → immediately copy the shadow logs + S3 bucket to the Mac → terminate the instance and empty S3 so charges stop (rough cost: a few dollars) → score with tearsheet.py → update README. Credits ran out ~4 months earlier than estimated; lesson: set a billing alert.
- **Recovery budget cap (owner, 2026-12-11): spend no more than $7–10 total.** Plan: $5 AWS budget alert first; download only the shadow log (from S3, no EC2 start if possible); skip L2 data (Mac has ~10 GB free); then terminate the instance, delete EBS/IP, empty + delete the bucket.
- User asked for a resume summary of the project (given in chat; they're having another AI design the resume).

## 1. State at handoff (be precise; verify before trusting)
| Thing | State | Evidence / where to look |
|---|---|---|
| Locked pre-registration | `PR-20261010-spot-perp-carry` locked 2026-10-10, registry chain OK | `scripts/prereg.py verify` |
| Forward shadow run (paper) | **Running on EC2** since 2026-10-09 18:07:53 UTC; holds long spot / short perp on BTC, ETH, HYPE (~$110 per leg, equal units) | `research/research_log.md` E-06, DEV-01 |
| Order-book recorder | Running on EC2 since 2026-10-10; 17 perps + 4 spot pairs; ~1 snapshot / 5.4 s per market (exchange feed limit) | `~/recorder.log` on the box |
| Backups | Hourly cron syncs `data/l2`, `data/hist`, `data/shadow` to a private S3 bucket (shadow sync added 2026-10-10) | `.env.local` for bucket |
| Tests | 29 passing (`tests/test_core.py`) | run them |
| Git | Initialised 2026-10-10; pushed to the **private** GitHub remote; keep committing + pushing (CLAUDE.md) | `git log`, `git status -sb` |

**Server verified 2026-10-10 13:45 UTC** (after the user ran `aws login` and `scripts/allow_my_ip.sh`): up ~21 h, load ~0, memory
560/1905 MB used; `hl-shadow` and `hl-recorder` active; chain intact; the 2026-10-10 00:05 UTC decision fired on time (1.8 s) and the three
pairs are held; shadow log synced to S3 hourly. See `research/research_log.md` OPS-LOG for the feed-error episode (exchange 502s, guard worked).

**Re-checked 2026-10-10 13:56 UTC** (next session, SSH worked without re-running allow_my_ip): tests 29 OK, `prereg.py verify` OK, both services active, chain intact (36,721 records), S3 backup fresh, pairs still held. Nothing needed fixing; P1 (tearsheet) is the next build.

**Why the first check failed (resolved):** the user is behind a VPN (needed to reach Claude) whose exit address rotates; the SSH security
group allowed one fixed address, so SSH silently failed after the exit address changed (symptoms: banner-exchange timeout / reset).
Fix now: user runs `aws login` then `./scripts/allow_my_ip.sh` (user-run; it edits access settings) whenever SSH stops working. **Never tell
the user to disconnect the VPN.** Durable fix (proposed, not built): SSM Session Manager — attach AmazonSSMManagedInstanceCore to the
instance role, install `session-manager-plugin`, SSH via ProxyCommand over `aws ssm start-session`, then close port 22. The earlier
suspicion that the VPN caused the websocket drops on the Mac is **weakened**: the server (no VPN) also sees exchange-side 502s/expiries.

## 2. Do this first (checklist)
1. (Server was verified OK at 13:45 UTC on 2026-10-10; repeat this checklist at the start of each session.) Ask the user to run `aws login` (browser sign-in; you must not do it). Then read-only: `aws ec2 describe-instances`,
   `aws ec2 describe-instance-status`, `aws ec2 describe-security-groups --group-names hl-recorder-sg`,
   `aws s3 ls s3://$HL_BUCKET/shadow/` (is the shadow-log backup still advancing?).
2. Run `./scripts/check_server.sh`. Confirm: both services `active`; chain integrity OK; **the 2026-10-10 00:05 UTC daily
   decision was recorded** (`_meta.delay_after_0005_s` near 0) and the three pairs are still held (or exited per rules);
   `feed_error` / `stale_books` / `margin_warning` counts; the next decision is 2026-10-11 00:05 UTC.
3. If SSH is blocked (VPN exit address changed), have the user run `./scripts/allow_my_ip.sh` (after `aws login`). Do not run it
   yourself. Longer term: SSM Session Manager (see §1).
4. If the instance is wedged (memory), the services restart themselves (`Restart=always`) and the shadow run **resumes from
   its log** — no data/evidence loss as long as the log files on disk and in S3 are intact. Disclose any downtime >6 h
   in `research/research_log.md` (the pre-registration requires it).
5. Update this file with what you found.

## 3. Next work, prioritised
**P0 — protect the forward experiment** (it is the main asset): the checks above; a daily/weekly monitoring routine; keep S3
backups verified; never alter locked files. Consider a scheduled health check (the `schedule` skill / scheduled tasks) that
runs `scripts/check_server.sh` and notifies the user — only if the user wants it.

**P1 — scorer DONE 2026-10-10 (`scripts/tearsheet.py`, 2 unit tests; run `.venv/bin/python scripts/tearsheet.py <log.jsonl>` on a copy pulled from the server/S3 — the log lives only there + S3). First run at 0.8 days: S1/S3 FAIL as expected (entry costs front-loaded, funding barely accrued), S2/S4 pass; not meaningful yet. Re-run weekly; do not tune. Original spec:** The forward period ends no earlier than ~2026-12-04 (8 weeks after 2026-10-09 18:07 UTC). Criteria
S1–S5 and kill rules are in the locked document (sections 7–8). Write `scripts/tearsheet.py` *now* (while idle) that reads
`data/shadow/*.jsonl` and computes: net annualized return on total $500 capital (idle included), max drawdown, costs ÷ gross
funding, median per-leg slippage, 3-day block-bootstrap 80% interval of mean daily net return, downtime/gap disclosure,
`feed_error` counts. Unit-test it on synthetic logs. Do not tune anything against live results.

**P2 — verify the two unverified assumptions** before any real money: (i) do spot UBTC/UETH/HYPE count as perp collateral or net
against the short? (docs silent; we assume NOT) — needs a tiny real position, **user action, user's money**; (ii) read the
user's actual fee tier/discounts in their account. Also confirm the Unit-wrapped spot assets' redemption/bridge risk.

**P3 — next research idea (pre-register first):** candidates in `research/research_log.md` → equity-style perps vs crypto perps
(HIP-3 markets; screenshot strategy #3 = "RWA Perpetuals: TradFi equities vs digital perps", details in research_log Next candidates; image at gitignored data/refs/strategies_screenshot.webp; *not examined yet* — feasibility survey DONE (research_log E-07, scripts/hip3_survey.py): liquid and deep enough; fees + weekday behaviour still unverified), cross-venue funding/price gaps, less-liquid tokens below the
$15M gate, L2 microstructure with maker-only execution (note: public `l2Book` feed is ~5.4 s resolution; for sub-second work use the
`bbo`/trades feeds or node data — check before promising anything).

**Update 2026-10-10 (late): HIP-3 pairs idea tested and FAILED.** PR-20261010-hip3-semis-pairs was locked and its one historical gate run came out net -$56.59 (gross +$5, costs ~$62): not deployed. Details in research_log E-07/E-08. Locked file stays as-is. Remaining ideas for P3: HIP-3 funding-dispersion carry (funding sd ~35% APR on stock perps; needs fee verification), cross-venue funding gaps, less-liquid tokens, maker-only microstructure. **Also tested and failed (E-09): HIP-3 funding-differential carry** (gate net -$26.5, only 2 entries; price noise dominates, like E-04). Binance/Bybit funding is geo-blocked from the Mac's VPN (OKX works; the AWS box may reach the others - untested). Remaining: cross-venue funding gaps, less-liquid tokens, maker-only microstructure. Honest pattern so far: every taker-cost, small-edge idea dies; consider whether more idea-hunting beats just running the carry experiment and improving the tearsheet/track-record process.

**P4 — engineering hygiene:** resize the instance to t3.micro after checking memory (extends the $100 AWS credit past April
2027); MFA on the AWS root account; a billing alert; download the whole S3 bucket to the Mac before credits end; add the
perp-margin top-up logic if the strategy ever goes live; consider moving to a non-root IAM user for AWS CLI use.

## 4. What you need from the user (ask, don't assume)
- `aws login` whenever a session has expired (they do it in the browser).
- Their go-ahead before: pushing to the GitHub repo (it is private; standing permission to push already given), any real-money step, resizing/stopping the instance, any change
  to the live shadow service.
- Decisions only they can make: when to start the $50 live phase (only after the shadow period passes S1–S5), whether to keep
  paying attention to AWS credits vs. downsizing, which research idea to pre-register next.
- Their timezone is in `.env.local` (`USER_TZ`); translate UTC times for them.

## 5. Troubleshooting access
- **The user is ALWAYS on a VPN (needed to reach Claude).** Don't suggest turning it off. If SSH fails: **check the exit address:** `route -n get <host> | grep interface` (a `utun*` interface = tunnel), `scutil --nc list`
  (shows Connected VPNs), `curl -s https://checkip.amazonaws.com` (does the egress IP match the allowed one?). A VPN exit IP is
  not on the SSH allow-list and VPN clients can also produce "banner exchange timeout"/"reset" instead of a clean connect timeout.
- Symptom: SSH `Connection timed out` at connect → firewall allow-list doesn't match the user's current IP.
- Symptom: SSH `kex_exchange_identification … reset` with port 22 open → sshd refusing/overloaded, or a middlebox. Check instance status
  checks and console output via AWS (read-only), try from another network, look at memory.
- The instance's public IP **changes if it is stopped and started** — look it up in AWS, update `.env.local`.
- The AWS login (`aws login`) expires; "Your session has expired" is normal, not a fault.

## 6. Hard-won lessons (so you don't repeat them)
- Test the start-up/restart path, not just steady state (DEV-01: a mid-day start traded immediately; no test covered it).
- A significant statistic is not an economic edge: the 3–6 h reversal had IC≈-0.02 and died on costs.
- Rank weights, not z-weights: z-weights are dominated by extreme movers that trend.
- Closing a position must be sized by quantity, not mid-price dollars (left a residual short).
- Homebrew's Python 3.14 shadowed `python3` after `brew install awscli` → use `.venv/bin/python`.
- The websocket feed dropped in short episodes on the user's Mac (cause undetermined); the runner now guards against stale books
  and logs every drop. Don't conclude "network" without evidence.
