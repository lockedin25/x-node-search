# Borrowing the scouts: finding unknown outliers via the X following graph and a 365-signal decision system

Internal field notes for Entrepreneur First (EF) scouting teams.  
Open-source repository: https://github.com/lockedin25/x-node-search

---

## 1. The scouting thesis: borrow the scouts who already did the work

Some of the strongest unannounced founders have already been spotted by sharp scouts, VCs, frontier lab leads, and prolific founders long before a seed announcement or press release. Their private CRM notes and group chats stay hidden, yet a meaningful part of their attention graph is public on X.

When someone like Marc Andreessen (`@pmarca`), a frontier research lead, or a top seed investor hits Follow on an unknown 135-follower engineer, that follow is a public trace of an asymmetric discovery. A single high-signal investor follows thousands or tens of thousands of people, so browsing their following list in a web browser fails almost immediately. Once you pull the full following graph and pass it through a structured signal system, that noisy public list becomes a repeatable sourcing channel.

This playbook documents both halves of the workflow and open-sources the entire codebase:

1. Pulling and filtering public X following graphs at full coverage (`scripts/run_pull.sh`, `scripts/filter_accounts.py`, `scripts/prepare_profiles.py`).
2. Running those candidates through our 365-signal decision system (`decision_system/`) and an 8-dimension evidence-ledger review (`decision_system/review/`) so high-potential builders surface with inspectable evidence and zero prestige inflation.

Treat a follow as a discovery prior, never as proof of quality or personal acquaintance. Following someone publicly only tells you the node paid attention once; the signal pipeline determines whether the person belongs in an EF review queue.

---

## 2. Why X, compared to LinkedIn and inbound forms

Every sourcing channel captures a different slice of talent and embeds a different lag.

| Dimension | Inbound application forms | LinkedIn profiles and search | X public following graph |
|---|---|---|---|
| **Time lag** | Fires only after someone decides to apply to EF | Backwards-looking: updated months after a title change or exit | Real-time: reflects what builders ship, benchmark, or debate this week |
| **Who it misses** | High-agency builders heads-down on prototypes who rarely fill out forms | Early-career outliers before brand-name employers or formal titles exist | Quiet builders with blank locations or zero public X presence |
| **Signal type** | Self-written pitch and answers | Chronological titles and school pedigree | Public artefacts, technical taste, peer reactions, and asymmetric follows |
| **Discovery bottleneck** | Screening volume and narrative polish | Keyword spam and title inflation | Raw graph size (10k to 35k follows) and noisy self-declared bios |

LinkedIn answers who already holds a credentialed role. Inbound answers who wants a program today. Mining the following list of a sharp public figure answers a harder question: who are the best domain scouts already watching while the rest of the market still ignores them?

---

## 3. How the 5-stage pipeline works

The open-source repository connects five clean stages through plain JSONL, JSON, and CSV files. Stages 2 through 5 run on Python 3.10+ standard library alone (Stage 1 uses `twitter-cli` for X cookie session auth, and Stage 4 calls OpenRouter's structured Decisions API when screening at scale).

```text
Seed X Handle (@pmarca, lab lead, seed VC)
  │
  ▼  Stage 1: Full-Graph Resumable Pull (scripts/run_pull.sh + pull_following.py + monitor.sh)
     Captures full public Following list (~50/page, 2.5s delay, atomic .state resume)
  │
  ▼  Stage 2: Collision-Guarded Coarse Filter (scripts/filter_accounts.py + references/filter-recipes.md)
     Grades primary vs. split/bio geo ("strong" / "weak"), scores domain & role separately
  │
  ▼  Stage 3: Profile Packager & Optional Enrichment (scripts/prepare_profiles.py)
     Normalizes JSONL + CSV into compact <handle>.json records (+ optional tweets / GitHub repos)
  │
  ▼  Stage 4: 365-Signal Decision Engine (decision_system/screen_leads.py + bucket_signals.py)
     Runs umbrella-gated Choice questions on respan/span-02; buckets into Strong / Signal / Deprioritised / Eliminated
  │
  ▼  Stage 5: Deep 8-Dimension Evidence Review (decision_system/review/)
     Builds dated evidence ledger, de-prestiges institutions, enforces anti-halo & privacy checks via validate_review.py
```

### Stage by stage breakdown

1. **Stage 1: Full-graph resumable pull (`scripts/run_pull.sh`, `scripts/pull_following.py`, `scripts/monitor.sh`).** Built-in `twitter following` stops at 500 accounts with no cursor parameter. `pull_following.py` paginates X's `Following` GraphQL endpoint directly, saves an atomic `<out>.jsonl.state` cursor after every page, deduplicates by numeric user `id`, and runs under `run_pull.sh` so rate limits (`HTTP 429`) back off and resume without restarting from zero.
2. **Stage 2: Collision-guarded coarse filter (`scripts/filter_accounts.py`).** Scans tens of thousands of raw profiles against a JSON spec (`examples/`). Separates `location` from `bio` matches (`strong` vs. `weak`), demotes split locations (such as `SF / BLR`), clears known city-name collisions (`none_of`), and prints the blank-location percentage on every run.
3. **Stage 3: Profile packager (`scripts/prepare_profiles.py`).** Converts filtered CSV rows and raw JSONL metadata into compact `<handle>.json` files and `manifest.csv`. Off by default for network calls, with opt-in flags (`--fetch-tweets N`, `--fetch-github`) to pull recent X posts and linked GitHub repositories when enriching top leads.
4. **Stage 4: 365-signal decision engine (`decision_system/`).** Evaluates each packaged profile against a configurable question set (`decision_system/questions/sets/*.json`) via OpenRouter's structured Decisions endpoint (`openrouter_decisions.py`, default model `respan/span-02`). `bucket_signals.py` classifies leads into `Strong signal`, `Signal`, `No signal`, `Deprioritised`, or `Eliminated`.
5. **Stage 5: Deep 8-dimension evidence review (`decision_system/review/`).** An AI agent skill (`ef-candidate-review`) and deterministic validator (`validate_review.py`) that converts shortlisted profiles into structured, date-bounded evidence ledgers across 8 rubric dimensions while guarding against pedigree halos and protected-trait proxies.

---

## 4. Inside the 365-signal decision setup

Asking a general LLM "would EF invest in this person?" produces confident prose shaped by buzzwords and prestigious logos. Our decision system splits evaluation into **365 granular, falsifiable signals** across **30 families**, organized into seven functional groups:

| Functional group | Families included | Count | What it checks |
|---|---|---:|---|
| Operational gates and readiness | `H`, `C`, `RD`, `CV`, `INF` | 20 | Funding caps, active accelerators, enrollment status, program fit |
| Global overrides and competitions | `O`, `CP`, `EA` | 40 | Olympiads, ICPC finals, A* first-author papers, early-start spikes |
| Pedigree, education and campus anchors | `P`, `ED`, `IK`, `IB`, `PG` | 91 | Institutions, selective fellowships, campus-specific signals |
| Technical frontier, research, OSS and kernels | `RS`, `FT`, `OS`, `KN` | 58 | Benchmarks, merged PRs in 5k+ star repos, CUDA/GPU work |
| Self-directed building and velocity | `OJ`, `HK`, `VE`, `UC`, `DT` | 56 | Outside-the-job builds, curiosity projects, progression, distance travelled |
| Career, founder history and commerciality | `CA`, `CM`, `FD`, `ME` | 48 | Early startup roles, closed sales, exits, customer-facing edge |
| Followership, audience and anti-signals | `LD`, `TR`, `AU`, `AN` | 52 | Leadership, backing by strong peers, public reach, red flags |
| **Total signal bank** | **30 families** | **365** | **6 `hard`, 24 `conditional`, 24 `override`, 297 `preference`, 14 `info`** |

### Why this architecture avoids common screening failures

- **Five explicit signal roles (`kind`):** `hard` gates eliminate clear out-of-scope profiles in round 1 before spending further tokens. `conditional` signals deprioritise weak fits unless an `override` fires. `override` signals capture rare, high-conviction spikes (such as an international Olympiad medal, A* publication, or funded exit). `preference` signals accumulate positive builder evidence. `info` questions establish context without distorting buckets.
- **Isolated single-question calls with calibrated `Unknown`:** `screen_leads.py` sends each question in its own API call with explicit `Yes`, `No`, and `Unknown` criteria. Missing evidence resolves to `Unknown` rather than guessing `No`, and no previous answer leaks into the next question.
- **Umbrella gating via `ask_if`:** Running all 335 non-campus questions on every lead would waste budget on sparse profiles. Umbrella questions such as `OJ0` (built anything outside work/study?), `HK0` (self-directed curiosity project?), `TR0` (evidence of selective people backing or following them?), `OS1` (merged PR in a 5k+ star repo?), and `O6` (funded venture?) act as cheap routers. In the `x-scout` set (78 signals total), **38 sub-questions sit behind `ask_if` gates** and fire only when their parent umbrella clears the `--high` confidence threshold (default `0.8`).
- **Custom sets through a local UI (`question_ui.py`):** Any EF team can launch `python3 decision_system/question_ui.py` (`http://127.0.0.1:8765`) to inspect, edit, or compose question sets (`x-scout`, `default`, `proof-of-work`, `ceo`, `cto`, `cuda-kernel`, `oss-scout`, `anti-signals`, `full`). The server validates `ask_if` prerequisites and blocks circular dependencies before writing JSON.
- **Stage 5 anti-halo and de-prestiging enforcement:** Signal counts alone still get fooled by correlated ladders (one app hitting 1k, 10k, and 100k user thresholds looks like three independent wins) and brand-name universities. Stage 5 replaces raw signal counts with `achievement_id` deduplication, forces a "state what the call would be with the elite institution removed" test, and uses `validate_review.py` to reject self-report-only `priority_review` ratings, single-observation halos spanning more than 3 dimensions, and post-cutoff time leakage.

---

## 5. What a real run looks like: anonymized funnel and field lessons

Below is the exact funnel measured on a full pull of `@pmarca` (Marc Andreessen) scoped for India-based AI builders, with all personal identities removed:

```text
34,614  stated public following count on @pmarca
  │
  ▼  Stage 1 pull (99.5% captured; 166 churned during pagination)
34,448  raw JSONL accounts captured
  │
  ▼  Stage 2 coarse geo filter + manual collision audit
   248  India-located accounts (after stripping Delhi NY/OH, Kochi Japan, etc.)
  │
  ▼  Stage 2 domain + builder scoring (groups scored separately)
    46  accounts with an AI builder or researcher signal
  │
  ▼  Stage 5 audit (primary geo check, live URL check, employer vs. personal output)
    28  audited builders (24 primary-location local + 4 split-geo kept separate)
```

### Four lessons from running this in production

1. **The tail holds lower builder density.** Moving from 24,832 to 34,448 captured accounts (the final 9,616 accounts at the older tail of the list) added 103 geography matches and almost no active AI builders. Most late-tail accounts were commentators, journalists, diaspora executives, and legacy tech figures. Do not block a scouting sprint waiting for 100% scrape completion.
2. **Follower count correlates negatively with EF arbitrage.** High-follower accounts (15k to 300k+) in a VC's following list are usually settled lab leads, educators, or multi-time founders running funded companies. In the reference run, an account with **135 followers** shipping four self-directed AI prototypes in a single month was a sharper EF target than accomplished executives with 16k+ followers. Sort by signal quality and slope, never by follower count alone.
3. **Blank locations are the biggest blind spot (~31%).** Across large X pulls, roughly a third of accounts leave the `location` field empty. Any strict geography filter skips them silently unless you also check `bio` (`weak` matches) or search by local lab/university terms. Always log the blank-location fraction printed by `filter_accounts.py`.
4. **Score domain and role separately in Stage 2.** Requiring both an AI term and a builder term inside a 160-character bio misses top researchers who list only their lab or problem space. Require the core axis (`domain` or `early_career`) and keep `role` optional (`require: false`), then let Stage 4's 365 signals evaluate depth on the richer profile JSON.

---

## 6. Step-by-step how-to notes (runbook for EF teams)

### Picking high-signal seed nodes

The quality of the output reflects whose attention graph you borrow:

- **Strong seeds:** active domain angels, frontier lab researchers (who follow cracked junior collaborators early), prolific open-source maintainers, and founders one stage ahead of EF who follow obscure builders working on hard problems. Keep target `following` counts between **500 and 35,000** for fast turnaround.
- **Weak seeds:** mega-celebrity politicians, generic news curators, follow-for-follow growth accounts, and people who follow >100k accounts indiscriminately.

### Option A: Use an AI coding agent (Claude Code, Codex, Antigravity, or pi)

1. Clone and install both skills (`x_node_search` and `ef-candidate-review`) into your local agent:
   ```bash
   git clone https://github.com/lockedin25/x-node-search.git
   cd x-node-search
   ./install.sh
   twitter status   # verify authenticated: true
   ```
2. Prompt your agent with a clear hub and archetype, for example:
   - *"Use x_node_search on `@<seed_handle>` to find early-career ML systems and robotics builders primarily based in London, Paris, Berlin, or Zurich. Then package top matches and run Stage 5 ef-candidate-review."*
   - *"Use x_node_search on `@<seed_handle>` to surface global PhD students, research fellows, and founding engineers working on inference or kernels, excluding VPs and professors."*

### Option B: Run the full 5-stage pipeline from the terminal

```bash
# 0. Verify the offline pipeline end-to-end on synthetic sample data first (no API keys needed)
python3 scripts/filter_accounts.py \
  examples/sample-accounts.jsonl examples/india-ai-builders.json /tmp/test_leads.csv
python3 scripts/prepare_profiles.py \
  /tmp/test_leads.csv --raw-jsonl examples/sample-accounts.jsonl --out-dir /tmp/test_profiles
python3 decision_system/screen_leads.py \
  /tmp/test_profiles/manifest.csv --data-dir /tmp/test_profiles --set x-scout --dry-run

# 1. Confirm seed handle & following count, then pull under the resumable supervisor
twitter user <seed_handle>
mkdir -p runs/<seed_handle>
nohup ./scripts/run_pull.sh <seed_handle> runs/<seed_handle>/following.jsonl \
  2.5 40 <following_count> > /dev/null 2>&1 &
./scripts/monitor.sh runs/<seed_handle>/following.jsonl <following_count>

# 2. Coarse filter (broad review CSV + strict local-only CSV)
python3 scripts/filter_accounts.py \
  runs/<seed_handle>/following.jsonl examples/europe-ai-builders.json runs/<seed_handle>/filtered_broad.csv
python3 scripts/filter_accounts.py \
  runs/<seed_handle>/following.jsonl examples/europe-ai-builders.json runs/<seed_handle>/filtered_strict.csv --strict-only

# 3. Package compact profile JSONs (add --fetch-tweets 20 --fetch-github to enrich top leads)
python3 scripts/prepare_profiles.py \
  runs/<seed_handle>/filtered_strict.csv \
  --raw-jsonl runs/<seed_handle>/following.jsonl \
  --out-dir runs/<seed_handle>/profiles

# 4. Run the 365-signal decision system (requires OPENROUTER_API_KEY) and bucket leads
export OPENROUTER_API_KEY="<your_openrouter_key>"
python3 decision_system/screen_leads.py \
  runs/<seed_handle>/profiles/manifest.csv \
  --data-dir runs/<seed_handle>/profiles \
  --set x-scout \
  --out runs/<seed_handle>/results

python3 decision_system/bucket_signals.py \
  runs/<seed_handle>/results \
  --data-dir runs/<seed_handle>/profiles \
  --set x-scout --no-summary

# 5. Deep Stage 5 evidence-ledger review & structural validation
python3 decision_system/review/scripts/lookup_signals.py --family OJ HK FT
python3 decision_system/review/scripts/validate_review.py runs/<seed_handle>/review_report.json
```

### Rate limits and timing

- X's `Following` endpoint returns roughly **50 accounts per page**.
- A **2.5s** base delay (with `0.7x` to `1.5x` jitter) sustains roughly **360 pages per 15-minute window**.
- Expect **20 to 30+ minutes** for ~35,000 accounts, including automatic `60s` to `300s` backoff sleeps on `HTTP 429`. If anything stops, re-running `run_pull.sh` picks up from `following.jsonl.state`.

---

## 7. Guardrails, privacy, and calibration

1. **Zero PII and zero private notes in open source:** `.gitignore` blocks `runs/`, `results/`, `profiles/`, `judgments.csv`, `*.csv`, `*.jsonl` (except the synthetic `examples/sample-accounts.jsonl`), `.state` files, and `.env` files. Never commit scraped X exports, candidate reviews, or cookie credentials.
2. **Use a dedicated X account for scraping:** Heavy GraphQL pagination against cookie sessions triggers rate limits and carries account-restriction risk under X Terms of Service. Run Stage 1 pulls from a secondary scouting account.
3. **Strict exclusion of age proxies and sensitive attributes:** Although legacy items (`H2`, `C2`, `C3`, `EA1` through `EA7`, `P29`, `P35`, `PG8`, `DT3`, `UC4`, `IK2`, `IK3`) remain archived inside `bank.json` for schema stability, `decision_system/review/scripts/lookup_signals.py` automatically marks all **17** of them `archival_only` and withholds their text. Neither `x-scout.json` nor Stage 5 reviews ever score age, graduation-year age proxies, gender, nationality, caste, religion, disability, or family background. Operational cohort constraints (such as relocation or active degree availability) must be checked directly against the current cohort brief.
4. **Humans decide:** These scripts prioritize attention and surface evidence. Offers, rejections, admissions, and outreach remain strictly human decisions.
