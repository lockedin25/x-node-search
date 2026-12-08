# x-node-search

Resumable X/Twitter following-graph scouting pipeline and AI coding agent skill (`x_node_search`) for Entrepreneur First (EF) talent discovery.

Given any high-signal public figure on X (a VC, frontier lab researcher, founder, or operator), **x-node-search** pulls their entire public `Following` list with cursor checkpointing, filters tens of thousands of accounts using a configurable JSON spec, and surfaces high-signal candidate leads ready for manual audit.

> **Why this works:** A raw 30,000-account following list is unreadable noise, and `twitter-cli`'s built-in `twitter following` command stops at 500 accounts without pagination. **x-node-search** handles full-graph resumable pulling with rate-limit backoff and pairs it with battle-tested regex guards so you go from 30k+ accounts to ~25 audited leads in one session.

---

## What Each Pulled Record Contains

Every line in the captured JSONL file holds the public profile fields returned by X's `Following` GraphQL endpoint:

`id`, `screenName`, `name`, `bio`, `location`, `url`, `followers`, `following`, `tweets`, `likes`, `verified`, `createdAt`

---

## Quick Start (Choose Your Workflow)

### Option A — Use with an AI Coding Agent (Recommended)

Works out of the box with **Claude Code**, **Codex**, **Antigravity**, and **pi**.

1. **Clone and install the skill:**
   ```bash
   git clone https://github.com/lockedin25/x-node-search.git
   cd x-node-search
   ./install.sh
   ```
   *(Pass `--force` to update an existing installation.)*

2. **Install `twitter-cli` and verify X authentication** (see [Prerequisites & Authentication](#prerequisites--authentication)):
   ```bash
   twitter status   # must show authenticated: true
   ```

3. **Prompt your agent** with the subject handle and target criteria. Examples for EF cohorts:
   - *Bangalore:* `"Use x_node_search on @pmarca to find AI founders and early-career ML engineers primarily based in India."`
   - *London / Europe:* `"Use x_node_search on @<investor_or_researcher> to find early-career robotics and foundation model builders in London, Paris, Berlin, or Zurich."`
   - *Early-career global AI:* `"Use x_node_search on @<researcher> to find PhD students, research fellows, and founding engineers working on RL or inference globally, excluding VPs and professors."`

The skill enforces a short intake interview (role, primary vs. split geography, domain keywords, seniority/age constraints, strictness, coverage) **before** starting the long pull, then runs the pull, iterates on the filter spec, and helps audit false positives.

---

### Option B — Run Directly from the Terminal

1. **Dry-run the filter engine offline** using the included synthetic sample dataset (`examples/sample-accounts.jsonl`):
   ```bash
   python3 scripts/filter_accounts.py \
     examples/sample-accounts.jsonl \
     examples/india-ai-builders.json \
     /tmp/test_leads.csv
   ```
   Try `--strict-only` to drop `weak` (bio-only or split-location) matches, or `--top 10` to adjust terminal preview length.

2. **Confirm the target handle and following count:**
   ```bash
   twitter user <handle>
   ```
   Note the exact numeric `following` count so you can pass it as the target and track coverage.

3. **Run the resumable pull under the supervisor** (saves raw accounts to `runs/<handle>/following.jsonl` and checkpoints the pagination cursor in `following.jsonl.state`):
   ```bash
   mkdir -p runs/<handle>
   nohup ./scripts/run_pull.sh <handle> runs/<handle>/following.jsonl 2.5 40 <following_count> > /dev/null 2>&1 &
   ```
   Optional — monitor live progress, throughput, and ETA (emits a status update every 120s by default):
   ```bash
   ./scripts/monitor.sh runs/<handle>/following.jsonl <following_count>
   ```
   *(If `run_pull.sh` stops early or your machine sleeps, re-run the exact same `run_pull.sh` command — it resumes from `following.jsonl.state` and deduplicates by `id`.)*

4. **Filter the captured accounts into a CSV:**
   ```bash
   python3 scripts/filter_accounts.py \
     runs/<handle>/following.jsonl \
     examples/india-ai-builders.json \
     runs/<handle>/leads_broad.csv

   python3 scripts/filter_accounts.py \
     runs/<handle>/following.jsonl \
     examples/india-ai-builders.json \
     runs/<handle>/leads_strict.csv \
     --strict-only
   ```

---

## Prerequisites & Authentication

- **Python 3.10+** (standard library only is required for `scripts/filter_accounts.py`)
- **`twitter-cli`** (used by `scripts/pull_following.py` for X cookie auth and GraphQL pagination)

Install `twitter-cli`:

```bash
pipx install twitter-cli
# or:
uv tool install twitter-cli
```

Authenticate using either of these methods:

1. **Browser auto-extract (easiest):** Sign into `x.com` in Chrome, Firefox, Edge, or Brave on the same machine, then verify:
   ```bash
   twitter status
   ```
2. **Environment variables:** Copy your `auth_token` and `ct0` cookies from browser DevTools on `x.com` and export them in your shell:
   ```bash
   export TWITTER_AUTH_TOKEN="<your_auth_token>"
   export TWITTER_CT0="<your_ct0>"
   twitter status
   ```

> **Security & Account-Safety Note:**
> - **Never commit cookies, tokens, or raw `.jsonl` pulls.** `.gitignore` excludes `runs/`, `*.jsonl` (except `examples/sample-accounts.jsonl`), `*.state`, `*.log`, `*.csv`, and `.env` by default.
> - **Use a secondary / dedicated X account** for large pulls (>10,000 accounts). Heavy GraphQL pagination against cookie sessions is subject to X rate limits and Terms of Service enforcement.

---

## Writing Custom Filter Specs

Filter specs are plain JSON files passed to `scripts/filter_accounts.py`. See `examples/` for ready-to-run templates and [`references/filter-recipes.md`](references/filter-recipes.md) for proven regex guards.

| Key | Type | Purpose |
|---|---|---|
| `name` | string | Descriptive label for the spec |
| `location.require` | boolean | If `true`, drops accounts without a location match |
| `location.search_in` | list | `["location"]` or `["location", "bio"]` (`bio`-only matches are graded `weak`) |
| `location.any_of` | list of regex | Target countries, cities, airports, or anchor institutions |
| `location.none_of` | list of regex | False-positive guards cleared from `location` before matching (e.g., `Delhi, New York`) |
| `location.other_places` | list of regex | Non-target cities/countries; if present alongside target, demotes `match` to `weak` |
| `location.demote_when_other_present` | boolean | Enables split-location demotion (recommended: `true`) |
| `groups` | list of objects | Weighted keyword groups: `{"name", "weight", "require", "terms"}`. Keep `require: true` on at most one core group so you don't drop high-signal profiles |
| `min_score` | number | Minimum weighted group score required to emit a row |
| `min_followers` | integer | Optional follower floor (`0` by default — low-follower accounts are often the best EF arbitrage) |
| `exclude.patterns` | list of regex | Drop accounts matching unwanted terms in bio/name/url (e.g., `VP`, `Chief`, `PC optimization`) |
| `exclude.handles` | list of strings | Case-insensitive X handles to skip |
| `sort_by` | list | Ordering fields from `["match", "score", "followers"]` |

---

## Auditing & Shortlisting Discipline

Never treat raw CSV output as a finished EF shortlist. Audit every row in the strict set before sharing or reaching out:

1. **Geo collisions:** City names collide globally (`Delhi, NY`, `Kochi, Japan`, `London, Ontario`, `Cambridge, MA`). Read the literal `location` column and `hits` column rather than trusting the match blindly.
2. **Split locations (`SF / BLR`, `NYC / Pune`):** Surface these in a separate "diaspora / split-location" section instead of silently mixing them into a local cohort pool.
3. **Employer-only matches:** A frontier lab name in a bio doesn't prove what the person builds or whether they are movable. Check linked personal sites and GitHub profiles.
4. **Company & aggregator accounts:** Brand pages and AI news bots match every domain term. Remove them visually during audit.
5. **Age & seniority discipline (`STATED` / `INFERRED` / `UNVERIFIED`):** X exposes no date of birth or age field. Whenever screening for under-30 or early-career founders, verify graduation/batch years from personal sites, CVs, GitHub timelines, or papers, and explicitly label every age as:
   - `STATED` — explicitly written in bio or personal site
   - `INFERRED` — bracketed from a graduation year or dated CV history
   - `UNVERIFIED` — no public anchor found; must be qualified on a call, never stated as fact

---

## Rate Limits & Timing

Measured behavior on X's `Following` GraphQL endpoint:

- **~50 accounts per page** (`count=40` requested per cursor step; X varies exact page size).
- **Default delay `2.5s`** (randomized `0.7x–1.5x` jitter) sustains roughly **360 pages per 15-minute window** before hitting a rate limit.
- **Faster delays (~0.7s)** typically trigger an `HTTP 429` after 400–450 pages.
- Expect **20–30+ minutes** for a ~35,000-account pull, including automatic `60s–300s` backoff sleeps and supervisor restarts.
- Pulls often finish slightly under 100% (e.g., 99.5%) because X reorders the live following graph as accounts follow/unfollow, causing the cursor to stall once 5 consecutive pages yield no unseen IDs.

---

## Repository Structure

```text
x-node-search/
├── README.md
├── LICENSE
├── SKILL.md                           # AI agent skill instructions (7-step workflow)
├── install.sh                         # Installs SKILL.md + scripts into Claude/Codex/Antigravity/pi
├── scripts/
│   ├── pull_following.py              # Resumable GraphQL following-list puller with atomic cursor state
│   ├── run_pull.sh                    # Supervisor wrapper (auto-detects twitter-cli python + restarts on 429)
│   ├── filter_accounts.py             # Stdlib-only config-driven JSONL -> CSV filter & scorer
│   └── monitor.sh                     # Live progress & ETA watcher for background pulls
├── references/
│   └── filter-recipes.md              # Proven geo collision guards, vocabularies, and iteration checklist
└── examples/
    ├── india-ai-builders.json         # Example spec: India-based AI builders & researchers
    ├── europe-ai-builders.json        # Example spec: UK & Europe AI hubs
    ├── early-career-global-ai.json    # Example spec: Global early-career AI (excludes senior exec titles)
    └── sample-accounts.jsonl          # 10 synthetic accounts for offline testing
```

---

## Known Blind Spots & Caveats

- **~30% of X accounts declare no location.** Builders who leave `location` blank are invisible to strict geography filters unless they mention a city/institute in their bio (`weak` match). `filter_accounts.py` prints the blank-location count on every run so this blind spot stays explicit.
- **Bios and locations are self-declared.** Verify claimed employers, shipped products, and links independently.
- **No tweets are scraped.** Profile bios reflect how someone describes themselves, not guaranteed recent shipping activity.
- **Following is not endorsement.** A public figure following an account only means the connection exists publicly — not that they know, vouch for, or have worked with that person.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `twitter status` fails | Missing or expired X browser cookies | Log into `x.com` in your browser or set `TWITTER_AUTH_TOKEN` and `TWITTER_CT0`, then re-run `twitter status` |
| `run_pull.sh` cannot find `twitter-cli` | `twitter` not on `PATH` or installed in a custom venv | Install with `pipx install twitter-cli`, or export `XNS_PYTHON=/path/to/venv/bin/python` |
| Only 200–500 accounts returned | Using `twitter following` directly | Use `scripts/run_pull.sh` or `scripts/pull_following.py` instead |
| Repeated `HTTP 429` backoffs | Request pace too fast for current window | Keep delay at `2.5` (or raise to `3.5`–`4.0`); `run_pull.sh` resumes automatically from `.state` |
| Restart starts from 0 | `.state` file was deleted or moved | Keep `following.jsonl.state` next to `following.jsonl`; `pull_following.py` still dedupes by `id` |
| Empty or tiny CSV | `require: true` set on multiple groups | Require only one primary group (`domain` or `early_career`) and keep secondary groups `require: false` |
| Too many diaspora / non-local rows | `search_in` includes `bio` without `--strict-only` | Pass `--strict-only` to `filter_accounts.py` or set `"search_in": ["location"]` |
