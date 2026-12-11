# CLAUDE.md — read this first (auto-loaded by Claude Code)

## What this project is
A solo student quant (budget: at most ~$500, first live test $50) is researching **Hyperliquid perpetual-futures
strategies**. The real goal is not one clever strategy; it is an **honest, verifiable track record** (and possibly a
business around the skill): pre-registered hypotheses, realistic costs, tamper-evident shadow trading, documented failures.

**Update 2026-10-11:** the owner's goal is a growing business around this skill. Trading $500 will not deliver that (see HANDOFF §0 and
research_log E-07–E-10). Steer work toward business-building assets (freelance quant/data work, a public analytics/data product, tools, the verified
record) and be blunt about economics. Not licensed to give personalised investment advice.

**Capture what you learn about the user as it happens (user request, 2026-10-11).** Goals, preferences, constraints and decisions that come up in chat go into the
gitignored `OPS_LOCAL.md` (read it first if present; template of what belongs there is in that file) and memory — not only the research notes. Keep personal details out of the tracked files (the repo is private, but keep it clean in case it is ever shared or made public).

## Read in this order (≈10 min)
1. `HANDOFF.md` — the baton: current state, what is running, what to do next, what you need from the user.
2. `PROGRESS.md` — chronological record of everything done, results, repo map, known issues.
3. `EXPLANATIONS.md` — plain-language explanations of the ideas, terms, and *why* decisions were made.
4. `research/research_log.md` — every idea tested (including failures) and the running variant count.
5. `research/prereg/PR-20261010-spot-perp-carry.md` — the **locked** pre-registration that defines the live experiment.

## Non-negotiable rules
- **Never edit a locked pre-registration** (`research/prereg/*.md` that appears in `research/registry.jsonl`). New idea →
  `scripts/prereg.py new <slug>`, fill every TODO, `lock` it, *then* test. Verify any time: `scripts/prereg.py verify`.
- **Forward-period integrity.** The carry shadow run is live evidence. Do not delete, rewrite or restart-from-scratch its
  logs. Any change to `statarb/strategies.py` (or engine behavior) while it runs must be tested, deployed via resume, and
  **disclosed** in `research/research_log.md` (see DEV-01 for the format). Disclosing beats hiding, every time.
- **Credentials stay with the user.** Never ask for, accept, store, or type AWS/exchange passwords or keys. The user runs
  `aws login` (browser sign-in) themselves. Do not create/modify IAM roles, security groups, or other access settings; hand
  the user the exact command instead. Read-only SSH/AWS checks are fine *when the user has asked for checks*.
- **No real trades / no exchange API keys** in this repo. Shadow trading is paper-only by construction.
- **Python:** always `.venv/bin/python` (a bare `python3` may be a different interpreter without the packages).
  Setup: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.
- **Tests before every commit:** `.venv/bin/python -m unittest tests.test_core` (all must pass).
- **Count trials.** Every config/variant evaluated goes in `research/research_log.md` (running count at the top).
- **Be blunt about economics.** At this capital, dollars are tiny (≈$20–40/yr on $500 for carry). Never oversell an edge; the
  value is the process and the record. Say "I don't know" or "unverified" when that is the truth.

## Git workflow (the user asked for this)
- Commit after each logical change with a message that says **what** changed and **why** (not just "update").
- **No AI co-author trailer.** The owner asked (2026-12-11) that commits show only them: no `Co-Authored-By` line. Author is `Pustak <pustakpoudel@gmail.com>` (set in the repo's git config).
- **Never commit** `data/`, `.venv/`, `.env.local`, `OPS_LOCAL.md`, keys, account ids, IP addresses, bucket names. Machine
  specifics live in the gitignored `.env.local` (template: `.env.local.example`).
- Remote: `https://github.com/Pustak-007/Quant-Strats.git` — **PRIVATE** (user confirmed 2026-10-11; an unauthenticated request returns 404). Still keep secrets/personal data out of tracked files: access can change, and the scan before each push stays mandatory. Note a private repo's commit timestamps are only checkable by people the user grants access to; if the track record is to be shown to others, anchor the registry head hash somewhere shareable (or make the repo/public mirror available then).
- **Second remote `showcase`** = `https://github.com/Pustak-007/hyperliquid-quant-research` (created 2026-12-11 by Claude via the user's browser, **private**, with a showcase README). Push to BOTH: `git push origin main && git push showcase main`. Made **public** 2026-12-11 at the owner's request. History was rewritten that day (author email, no co-author lines; backup bundle in data/backups/).
- **Push it yourself.** Standing instruction from the user (2026-10-10: "don't ask me to push, you push it yourself"): after you
  commit, `git push origin main` without asking. Before each push re-check that nothing secret/personal is in what you're
  pushing (`git grep` for keys, account ids, IPs; `.env.local`/`data/` must stay untracked). If a push needs credentials you
  don't have, tell the user exactly what to run — don't ask for the credentials. Pushing the registry head hash externally also
  strengthens the evidence timestamps.

## End-of-session routine (do this before the user compacts or leaves)
1. Run the tests and, if the server is reachable, `./scripts/check_server.sh`; record anything notable in `research/research_log.md` OPS-LOG.
2. Update `HANDOFF.md` (state, what changed, next steps, what you need from the user) and `PROGRESS.md` (timeline row).
3. Commit with a "what and why" message, scan for secrets/identifiers, `git push origin main` (standing permission).
4. Save any new user preference into this file and into memory.
Start of a new session: read this file → HANDOFF.md, then repeat HANDOFF §2.

## Environment facts about the user
- Always behind a VPN (needed to reach Claude); its exit IP rotates, which breaks the one-address SSH allow-list. Never advise
  disconnecting the VPN. If SSH fails, have the user run `aws login` then `./scripts/allow_my_ip.sh`.
- Timezone HKT (UTC+8) — translate UTC times for them.

## Quick commands
```
.venv/bin/python -m unittest tests.test_core                    # run tests
.venv/bin/python scripts/prereg.py verify                       # registry intact? locked files unmodified?
./scripts/check_server.sh                                       # read-only health check of the AWS box (needs .env.local)
.venv/bin/python scripts/pull_history.py                        # refresh candles/funding (rate-limit aware, resumable)
.venv/bin/python scripts/run_shadow.py --strategy demo_plumbing --coins BTC ETH --exploratory --duration 20   # smoke test
```
Deploy to the server (user-run or user-approved): `./deploy/finish_setup.sh` (code + recorder), `./deploy/start_shadow.sh`
(code + shadow service, resumes the existing log). Both need a valid `aws login`.

## Working style the user likes
**Don't end turns asking "shall I continue?" for routine, read-only, reversible next steps (data pulls, descriptive analysis, tests, docs, commits, pushes). Decide, do it, log it, keep going until a real blocker. (User, 2026-10-10: "just do it, I can't come back every few minutes.") Ask only for: real money, credentials/access settings, changes to the live shadow service, locked pre-registrations, or genuine research-direction choices that only they can make.**
Be autonomous on routine operations (commits, pushes, read-only checks, running tests/scripts) — the user has said twice they
don't want to be asked or to copy-paste things you can do. Save repeated preferences like this into these docs/memory as soon
as the user states them. Run things yourself and read the output; explain *why* in plain language before building; give exact copy-paste commands in
separate code blocks when the user must act; keep replies concrete. The user is newer to AWS/CLI and learning quant
research; they asked for the honest picture, including mistakes — own them quickly (see DEV-01).
