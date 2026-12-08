# x-node-search

Resumable X/Twitter following-graph scouting pipeline, 365-signal decision system, and AI agent skills (`x_node_search` and `ef-candidate-review`) for Entrepreneur First (EF) talent discovery.

**Internal EF Playbook (how-to notes and rationale):**
- Markdown: [docs/SCOUTING_PLAYBOOK.md](docs/SCOUTING_PLAYBOOK.md)
- Printable PDF: [docs/EF_X_Graph_Scouting_Playbook.pdf](docs/EF_X_Graph_Scouting_Playbook.pdf)

Given any high-signal public figure on X (a VC, frontier lab researcher, founder, or operator), **x-node-search** pulls their full public `Following` graph with cursor checkpointing, filters tens of thousands of accounts using a configurable JSON spec, packages compact candidate profiles, screens them across our 365-signal decision bank via OpenRouter's Decisions API (`respan/span-02`), and structures final human shortlists through an 8-dimension evidence-ledger review.

Stages 2, 3 (offline), 4, and 5 run on **Python 3.10+ standard library alone** with zero third-party pip installs required beyond `twitter-cli` for Stage 1 X graph pulling.

---

## 5-Stage Pipeline Architecture

```text
Seed X Handle (@pmarca, VC, lab lead)
  │
  ▼  Stage 1: Full-Graph Resumable Pull      scripts/run_pull.sh, pull_following.py, monitor.sh
  ▼  Stage 2: Collision-Guarded Coarse Filter  scripts/filter_accounts.py + references/filter-recipes.md
  ▼  Stage 3: Profile Packager & Enrichment    scripts/prepare_profiles.py
  ▼  Stage 4: 365-Signal Decision Engine       decision_system/screen_leads.py + bucket_signals.py
  ▼  Stage 5: Deep 8-Dim Evidence Review       decision_system/review/ (ef-candidate-review skill + validate_review.py)
```

### What Each Stage Pulls and Produces

- **Stage 1 (`following.jsonl`, `following.jsonl.state`):** Captures every public followee record (`id`, `screenName`, `name`, `bio`, `location`, `url`, `followers`, `following`, `tweets`, `likes`, `verified`, `createdAt`) beyond `twitter-cli`'s 500-account cap.
- **Stage 2 (`filtered_broad.csv`, `filtered_strict.csv`):** Grades location matches (`strong` primary location vs. `weak` bio-only or split locations like `SF / BLR`), clears city-name collisions (`none_of`), scores domain and role keywords separately, and logs blank-location coverage.
- **Stage 3 (`profiles/<handle>.json`, `manifest.csv`):** Normalizes filtered rows and raw JSONL records into compact profile JSONs, with opt-in flags (`--fetch-tweets N`, `--fetch-github`) off by default.
- **Stage 4 (`judgments.csv`, `leads.csv`, `summary.md`):** Evaluates profiles against any of 13 composable sets in `decision_system/questions/sets/` (default `x-scout`: 78 signals, 38 gated behind `ask_if` umbrellas) on OpenRouter's structured Decisions endpoint (`openrouter_decisions.py`), then buckets leads into `Strong signal`, `Signal`, `No signal`, `Deprioritised`, or `Eliminated`. Edit or build custom sets locally via `python3 decision_system/question_ui.py`.
- **Stage 5 (`review_report.json`):** The sanitized `ef-candidate-review` skill guides deep evaluation across 8 rubric dimensions (`ertp`, `agency`, `drive`, `learning`, `clarity`, `technical`, `commerciality`, `followership`) using `lookup_signals.py`, institutional de-prestiging, `achievement_id` deduplication, and `validate_review.py` structural checks.

---

## Quick Start (Choose Your Workflow)

### Option A: Use with an AI Coding Agent (Recommended)

Works out of the box with **Claude Code**, **Codex**, **Antigravity**, and **pi**.

1. **Clone and install both skills (`x_node_search` and `ef-candidate-review`):**
   ```bash
   git clone https://github.com/lockedin25/x-node-search.git
   cd x-node-search
   ./install.sh
   ```
   *(Pass `--force` to update an existing installation.)*

2. **Install `twitter-cli` and verify X authentication** (see [Prerequisites and Authentication](#prerequisites-and-authentication)):
   ```bash
   twitter status   # must show authenticated: true
   ```

3. **Prompt your agent** with a seed handle, target criteria, and Stage 5 follow-through:
   - *India:* `"Use x_node_search on @pmarca to find AI founders and early-career ML engineers primarily based in India, then package top leads and review with ef-candidate-review."`
   - *London / Europe:* `"Use x_node_search on @<investor_or_researcher> to find early-career robotics and foundation model builders in London, Paris, Berlin, or Zurich."`
   - *Early-career global AI:* `"Use x_node_search on @<researcher> to find PhD students, research fellows, and founding engineers working on RL or inference globally, excluding VPs and professors."`

---

### Option B: Run Directly from the Terminal

1. **Dry-run Stages 2 to 4 offline** using the included synthetic dataset (`examples/sample-accounts.jsonl`, zero API keys needed):
   ```bash
   python3 scripts/filter_accounts.py \
     examples/sample-accounts.jsonl examples/india-ai-builders.json /tmp/test_leads.csv

   python3 scripts/prepare_profiles.py \
     /tmp/test_leads.csv --raw-jsonl examples/sample-accounts.jsonl --out-dir /tmp/test_profiles

   python3 decision_system/screen_leads.py \
     /tmp/test_profiles/manifest.csv --data-dir /tmp/test_profiles --set x-scout --dry-run
   ```

2. **Confirm the target handle and following count:**
   ```bash
   twitter user <handle>
   ```

3. **Run Stage 1 under the resumable supervisor:**
   ```bash
   mkdir -p runs/<handle>
   nohup ./scripts/run_pull.sh <handle> runs/<handle>/following.jsonl 2.5 40 <following_count> > /dev/null 2>&1 &
   ./scripts/monitor.sh runs/<handle>/following.jsonl <following_count>
   ```
   *(If the pull stops early, re-run the exact same `run_pull.sh` command; it resumes from `following.jsonl.state` and deduplicates by `id`.)*

4. **Run Stage 2 and Stage 3 (filter and package):**
   ```bash
   python3 scripts/filter_accounts.py \
     runs/<handle>/following.jsonl examples/india-ai-builders.json runs/<handle>/leads_strict.csv --strict-only

   python3 scripts/prepare_profiles.py \
     runs/<handle>/leads_strict.csv \
     --raw-jsonl runs/<handle>/following.jsonl \
     --out-dir runs/<handle>/profiles
   ```
   *(Optionally add `--fetch-tweets 20` and/or `--fetch-github` on shortlists to pull recent posts via `twitter` and public repos via `gh`.)*

5. **Run Stage 4 (365-signal decision screening and bucketing):**
   ```bash
   python3 decision_system/question_sets.py list
   python3 decision_system/question_sets.py show x-scout

   export OPENROUTER_API_KEY="<your_openrouter_key>"
   python3 decision_system/screen_leads.py \
     runs/<handle>/profiles/manifest.csv \
     --data-dir runs/<handle>/profiles \
     --set x-scout \
     --out runs/<handle>/results

   python3 decision_system/bucket_signals.py \
     runs/<handle>/results \
     --data-dir runs/<handle>/profiles \
     --set x-scout \
     --no-summary
   ```
   *(Omit `--no-summary` when `claude` CLI is installed to generate evidence-grounded markdown notes per lead. Launch `python3 decision_system/question_ui.py` to edit signals or build custom sets in a local browser.)*

6. **Run Stage 5 (deep evidence-ledger lookup and validation):**
   ```bash
   python3 decision_system/review/scripts/lookup_signals.py --family OJ HK FT
   python3 decision_system/review/scripts/validate_review.py runs/<handle>/review_report.json
   python3 decision_system/review/scripts/refresh_sources.py --check --bank decision_system/questions/bank.json
   ```

---

## Prerequisites and Authentication

- **Python 3.10+** (standard library only for Stages 2 through 5)
- **`twitter-cli`** (Stage 1 X cookie auth and GraphQL pagination):
  ```bash
  pipx install twitter-cli
  # or: uv tool install twitter-cli
  ```
- **X cookie auth (Stage 1):** Sign into `x.com` in Chrome, Firefox, Edge, or Brave on the same machine, or export `TWITTER_AUTH_TOKEN` and `TWITTER_CT0` in your shell, then check:
  ```bash
  twitter status
  ```
- **OpenRouter API key (Stage 4 live screening):** Set `OPENROUTER_API_KEY` in your shell or `~/.config/openrouter/credentials.env`.
- **Optional enrichment tools:** `gh` (for `--fetch-github` in `prepare_profiles.py`) and `claude` (for Stage 4 narrative summaries when omitting `--no-summary`).

> **Security and Account-Safety Note:**
> - **Never commit cookies, tokens, candidate reviews, or raw `.jsonl` pulls.** `.gitignore` excludes `runs/`, `output/`, `results/`, `profiles/`, `judgments.csv`, `*.jsonl` (except `examples/sample-accounts.jsonl`), `*.state`, `*.log`, `*.csv`, and `.env` by default.
> - **Use a dedicated secondary X account** for large pulls (>10,000 accounts) given X rate limits and Terms of Service.
> - **Protected traits and age proxies excluded:** 17 legacy bank IDs (`H2`, `C2`, `C3`, `EA1` through `EA7`, `P29`, `P35`, `PG8`, `DT3`, `UC4`, `IK2`, `IK3`) are hard-locked `archival_only` in `lookup_signals.py` and excluded from `x-scout`.

---

## Writing Custom Filter Specs (Stage 2)

Filter specs are plain JSON files passed to `scripts/filter_accounts.py`. See `examples/` for templates and [`references/filter-recipes.md`](references/filter-recipes.md) for proven regex collision guards.

| Key | Type | Purpose |
|---|---|---|
| `name` | string | Descriptive label for the spec |
| `location.require` | boolean | If `true`, drops accounts without a location match |
| `location.search_in` | list | `["location"]` or `["location", "bio"]` (`bio`-only matches are graded `weak`) |
| `location.any_of` | list of regex | Target countries, cities, airports, or anchor institutions |
| `location.none_of` | list of regex | False-positive guards cleared from `location` before matching (e.g., `Delhi, New York`) |
| `location.other_places` | list of regex | Non-target cities/countries; if present alongside target, demotes `match` to `weak` |
| `location.demote_when_other_present` | boolean | Enables split-location demotion (recommended: `true`) |
| `groups` | list of objects | Weighted keyword groups: `{"name", "weight", "require", "terms"}`. Keep `require: true` on at most one core group |
| `min_score` | number | Minimum weighted group score required to emit a row |
| `min_followers` | integer | Optional follower floor (`0` by default; low-follower accounts are often high EF arbitrage) |
| `exclude.patterns` | list of regex | Drop accounts matching unwanted terms in bio/name/url (e.g., `VP`, `Chief`, `PC optimization`) |
| `exclude.handles` | list of strings | Case-insensitive X handles to skip |
| `sort_by` | list | Ordering fields from `["match", "score", "followers"]` |

---

## Auditing and Shortlisting Discipline

Never treat raw CSV output as a finished EF shortlist:

1. **Geo collisions:** City names collide globally (`Delhi, NY`, `Kochi, Japan`, `London, Ontario`, `Cambridge, MA`). Read `location` and `hits` literally.
2. **Split locations (`SF / BLR`, `NYC / Pune`):** Keep diaspora/split-location accounts separate from strict local cohort lists.
3. **Employer-only matches:** A frontier lab name in a bio does not verify personal technical ownership or willingness to move.
4. **Company and aggregator accounts:** Brand pages and news bots match domain terms; remove them visually during audit.
5. **No protected-trait or age-proxy scoring:** In Stage 5 (`ef-candidate-review`), never rate or filter candidates by age, graduation-year age proxies, gender, nationality, caste, religion, or family status. Verify cohort eligibility and availability directly against the active cohort brief.

---

## Rate Limits and Timing

- **~50 accounts per page** (`count=40` requested per cursor step; X varies exact page size).
- **Default delay `2.5s`** (with `0.7x` to `1.5x` jitter) sustains roughly **360 pages per 15-minute window**.
- Faster delays (~0.7s) typically hit `HTTP 429` after 400 to 450 pages.
- Expect **20 to 30+ minutes** for ~35,000 accounts, including automatic `60s` to `300s` backoff sleeps and supervisor restarts.

---

## Repository Structure

```text
x-node-search/
├── README.md
├── LICENSE
├── SKILL.md                                  # Stage 1-2 AI agent skill (x_node_search)
├── install.sh                                # Installs both x_node_search & ef-candidate-review
├── docs/
│   ├── SCOUTING_PLAYBOOK.md                  # Internal EF how-to notes & mental model write-up
│   ├── scouting-playbook.html                # Print-styled HTML source for PDF
│   └── EF_X_Graph_Scouting_Playbook.pdf      # Publication-ready internal PDF playbook
├── scripts/
│   ├── pull_following.py                     # Stage 1: Resumable GraphQL following-list puller
│   ├── run_pull.sh                           # Stage 1: Supervisor (auto-detects python + restarts on 429)
│   ├── monitor.sh                            # Stage 1: Live progress & ETA watcher
│   ├── filter_accounts.py                    # Stage 2: Stdlib config-driven JSONL -> CSV filter
│   └── prepare_profiles.py                   # Stage 3: CSV/JSONL -> compact profile JSONs + manifest.csv
├── decision_system/
│   ├── openrouter_decisions.py               # Stage 4: OpenRouter structured Decisions API client
│   ├── question_sets.py                      # Stage 4: Question-set resolver & CLI inspector
│   ├── question_ui.py / question_ui.html     # Stage 4: Local web UI for editing signals & sets
│   ├── screen_leads.py                       # Stage 4: Round-based Decisions API runner (--dry-run supported)
│   ├── bucket_signals.py                     # Stage 4: High-confidence lead bucketer & summarizer
│   ├── questions/
│   │   ├── bank.json                         # 365-signal bank across 30 families
│   │   └── sets/*.json                       # 13 composable sets (x-scout, default, cto, ceo, full, etc.)
│   └── review/                               # Stage 5: Sanitized ef-candidate-review skill
│       ├── SKILL.md
│       ├── scripts/{lookup_signals,validate_review,refresh_sources}.py
│       └── references/{rubric,evidence-and-output,calibration,taste-principles}.md + snapshots
├── references/
│   └── filter-recipes.md                     # Geo collision guards, vocabularies, and iteration checklist
└── examples/
    ├── india-ai-builders.json
    ├── europe-ai-builders.json
    ├── early-career-global-ai.json
    └── sample-accounts.jsonl                 # 10 synthetic accounts for offline end-to-end testing
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `twitter status` fails | Missing or expired X browser cookies | Log into `x.com` in your browser or set `TWITTER_AUTH_TOKEN` and `TWITTER_CT0`, then re-run `twitter status` |
| `run_pull.sh` cannot find `twitter-cli` | `twitter` not on `PATH` or installed in a custom venv | Install with `pipx install twitter-cli`, or export `XNS_PYTHON=/path/to/venv/bin/python` |
| Only 200 to 500 accounts returned | Using `twitter following` directly | Use `scripts/run_pull.sh` or `scripts/pull_following.py` instead |
| Repeated `HTTP 429` backoffs | Request pace too fast for current window | Keep delay at `2.5` (or raise to `3.5` to `4.0`); `run_pull.sh` resumes automatically from `.state` |
| `OPENROUTER_API_KEY` error in Stage 4 | Key not configured | Export `OPENROUTER_API_KEY` or run `screen_leads.py --dry-run` to validate offline |
| `lookup_signals.py` omits `H2` / `EA1` prompt | Excluded as `archival_only` age/sensitive proxy | Expected by design; assess availability and cohort eligibility directly from current brief |
| `validate_review.py` rejects report | Missing evidence link, post-cutoff leakage, or >3-dim single-item halo | Inspect cited `evidence_ids`, `event_date`/`available_date`, and distinct `achievement_id` entries |
