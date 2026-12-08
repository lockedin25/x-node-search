---
name: x_node_search
description: Search the X/Twitter following graph around a famous person. Pulls who a public figure follows, then filters that set down to the people the user actually wants by geography, role, domain, seniority or any combination. Use when the user says "find people followed by X", "who does X follow", "search X node", "sourcing from [person]'s following list", "who does [VC/founder/operator] follow", talent or lead discovery from a public figure's network, or invokes x_node_search.
license: MIT
metadata:
  author: Entrepreneur First / Shubham Korde
  version: 1.0.0
---

# x_node_search

Given a famous person, pull their public X following list and filter it to the relevant
people. The value is not the list, it is the filtering. A raw following list of 30k
accounts is useless; a ranked 25-person shortlist with evidence is a deliverable.

## The shape of the job

1. Resolve the subject to an X handle.
2. **Ask the user what the filters are.** Never skip this. The same following list
   answers completely different questions depending on the filters.
3. Pull the following list, resumably.
4. Write a filter spec from the answers and run it.
5. Audit the output for false positives before showing it.
6. Deliver a ranked list plus files, and state coverage honestly.

## Prerequisites

Check these before doing anything else:

```bash
twitter status            # must return authenticated: true
command -v twitter        # verify twitter-cli is installed on PATH
```

If `twitter status` fails, stop and tell the user the session needs re-authenticating.
Do not attempt to work around auth.

Set once per session (pointing `XNS` to the directory containing this `SKILL.md` file):

```bash
XNS="."   # or your installed skill directory, e.g. ~/.claude/skills/x_node_search
```

`scripts/run_pull.sh` automatically resolves the Python interpreter that has
`twitter-cli` installed from `command -v twitter` (supporting `pipx`, `uv tool`, and
virtualenvs). If you invoke `pull_following.py` directly, extract that interpreter:

```bash
PY="$(head -n 1 "$(command -v twitter)" | sed 's/^#!//')"
```

`scripts/filter_accounts.py` uses the Python standard library only and runs with
standard `python3`.

## Step 1: resolve the subject

```bash
twitter user <handle>
```

Returns the numeric id, `following` count, followers, bio. If the user gave a name
rather than a handle, search for them and confirm which account is meant before
pulling, because a wrong handle wastes an hour of scraping.

Note the `following` count. Everything downstream is expressed as coverage against it.

## Step 2: ask about the filters (mandatory)

Use the question tool. Ask **one batch, at most six questions**, and always include a
recommended default so the user can accept quickly. Do not start pulling before the
user answers, because the pull is the expensive part.

Ask these, adapted to what the user already told you. Skip any question they already
answered in their request.

**1. What counts as relevant?** Role or archetype: founders, engineers, researchers,
investors, operators, writers, designers, or a mix.

**2. Which geography, and how strict?** This is the question people get wrong. Split
it into two:
- Where must they be: city, region, country.
- Must that be their *primary* location, or is someone who moved to SF but keeps an
  India tie still in scope? Default to primary only, and say why: most "based in X"
  lists silently include the diaspora.

**3. Which domain or topic?** AI, biotech, climate, fintech, devtools, and so on. Ask
whether named employers or labs should count as a domain signal even when the bio
never uses the word. That distinction changes recall a lot.

**4. Seniority or age band?** If the user says under 30 or similar, warn immediately:
**X exposes no age or date of birth**. Age has to be verified from personal sites,
CVs and graduation years, and must be labelled `STATED` / `INFERRED` / `UNVERIFIED`.
Never present an inferred age as fact.

**5. Strict or broad?** Strict returns few, high-confidence rows. Broad returns a
larger review pile. Default to strict, and produce the broad set as a secondary file.

**6. How much of the list, and what output?** Coverage versus time, and the output
shape: ranked table in chat, CSV, markdown, or a project folder.

If the user is impatient or says "just do it", pick sensible defaults, state them in
one line, and proceed.

## Step 3: pull the following list

**The CLI alone cannot do this.** `twitter following <handle> --json` returns at most
500 accounts because `maxCount` is capped in the client, and there is no cursor flag,
so repeated calls return the same head of the list. Use the bundled script instead.

```bash
mkdir -p ./runs/<handle>
"$XNS/scripts/run_pull.sh" <handle> ./runs/<handle>/following.jsonl 2.5 40 <following_count>
```

For long pulls, run it in the background under `nohup` so a 429 or terminal close does
not end the job:

```bash
nohup "$XNS/scripts/run_pull.sh" <handle> ./runs/<handle>/following.jsonl \
  2.5 40 <following_count> > /dev/null 2>&1 &
```

You can also invoke `pull_following.py` directly if needed:

```bash
"$PY" "$XNS/scripts/pull_following.py" <handle> ./runs/<handle>/following.jsonl
```

### Rate limits are the whole game

Measured behaviour on the `Following` GraphQL endpoint:

- Roughly **50 accounts per page**.
- A sustained pace of about 0.7s per page reliably earns a **429** after 400 to 450
  pages. That is the trap: it works, then dies near the end.
- **2.5s per page** sustains far longer, roughly 360 pages per 15-minute window.
- An unhandled 429 kills the python client. The script catches and backs off; the
  supervisor restarts it if it still dies.

Tell the user the realistic time up front. 35k accounts at 2.5s per page is about 20
minutes of pure request time, spread wider by rate-limit backoff.

The pull is **resumable**: `following.jsonl.state` holds the cursor and is rewritten
after every page, and duplicates are deduped by `id` on resume. If it dies, rerun the
same command.

### What each record contains

`id, screenName, name, bio, location, url, followers, following, tweets, likes,
verified, createdAt`. That is the entire public profile surface. There is no age, no
employer field, no email, and no follower list of each followee.

## Step 4: write the filter spec and run it

Read `references/filter-recipes.md` before writing the spec. It contains the
false-positive list that will otherwise poison the output.

Write a small JSON spec from the user's answers (see `examples/` for templates):

```json
{
  "location": {
    "require": true,
    "search_in": ["location", "bio"],
    "any_of": ["\\bindia\\b", "\\bbengaluru\\b", "\\bmumbai\\b"],
    "other_places": ["\\busa\\b", "\\blondon\\b", "\\bsingapore\\b"],
    "demote_when_other_present": true
  },
  "groups": [
    {"name": "domain", "weight": 3, "require": true, "terms": ["\\bai\\b", "\\bllm\\b", "\\bml\\b"]},
    {"name": "role", "weight": 1, "require": false, "terms": ["founder", "building", "engineer"]}
  ],
  "min_followers": 0,
  "exclude": {"patterns": ["\\bpc optimization\\b"], "handles": []},
  "sort_by": ["match", "score", "followers"]
}
```

```bash
python3 "$XNS/scripts/filter_accounts.py" \
  ./runs/<handle>/following.jsonl ./runs/<handle>/spec.json ./runs/<handle>/out.csv
```

Pass `--strict-only` to drop `weak` (bio-only or split-location) matches when writing a
strict output CSV.

Then iterate. Expect two or three passes: the first run always over- or under-matches.

**Design rule that matters:** score groups separately and do not require both to hit.
Requiring domain AND role in the same bio dropped real people who describe themselves
only by role. Let the required group be the one the user actually cares about, and
score the rest.

## Step 5: audit before delivering

Never ship the raw filter output. Read every row in the strict set and check:

- **Geo false positives.** Printed city names collide with real places elsewhere.
  Verify the location string literally, not the match.
- **Employer-only matches.** A company name in a bio is not proof the person builds
  that thing.
- **Company or anonymous accounts.** A brand account or a no-identity aggregator can
  outrank real people.
- **Split locations.** `SFO / BLR` is neither. Surface these separately rather than
  silently including or excluding them.
- **People who fail the user's stated criterion.** If the user said primary location,
  anyone with a second country named belongs in an exclusion note, not the main list.

Then spot-check the top rows against their linked URL when one exists. A personal site
resolves most ambiguities in under a minute.

## Step 6: deliver

Lead with the funnel, because it tells the user how much to trust the list:

```
pulled 24,832 of 34,613 (72%)
-> 176 matched geography
-> 42 matched domain
-> 26 curated
```

Then a ranked table grouped by evidence strength:

- **Tier A** verifiable output: named employer, shipped product, papers, open source.
- **Tier B** self-described: the person's own bio claim plus a live URL.
- **Tier C** adjacent: fits the topic but is an educator, commentator or investor.
- **Excluded** and why, especially the near-misses. This is often the most useful part.

Always write the files, and say where. Default to `./runs/<handle>/` with the raw
jsonl, the filter spec, the filtered CSVs and a markdown writeup.

## Optional next stage: 365-signal screening and deep review

Once Stage 2 produces a tight filtered CSV (`out.csv`), you can pass those leads into
the repository's 365-signal decision engine (`decision_system/`) and Stage 5 evidence
review (`decision_system/review/SKILL.md`):

```bash
python3 "$XNS/scripts/prepare_profiles.py" \
  ./runs/<handle>/out.csv --raw-jsonl ./runs/<handle>/following.jsonl --out-dir ./runs/<handle>/profiles
python3 "$XNS/decision_system/screen_leads.py" \
  ./runs/<handle>/profiles/manifest.csv --data-dir ./runs/<handle>/profiles --set x-scout --out ./runs/<handle>/results
python3 "$XNS/decision_system/bucket_signals.py" \
  ./runs/<handle>/results --data-dir ./runs/<handle>/profiles --set x-scout --no-summary
```

For final shortlist evaluation, hand off top leads to the `ef-candidate-review` skill
in `decision_system/review/SKILL.md` and validate structured reports with
`decision_system/review/scripts/validate_review.py`.

## Step 7: state coverage honestly

Close every run with the real limits:

- What fraction of the following list was captured, and what the remainder likely holds.
- How many accounts had no location at all, which is usually about a third. Those
  people are invisible to geography filters, and that is the largest blind spot.
- That location, bio and role are all self-declared.
- That no tweets were read, so "currently building" is assumed, not confirmed.

## Worked example

`pmarca` (Marc Andreessen), India-based AI builders. 24,832 of 34,613 captured, 176
India-located, 42 with an AI signal, 26 curated into four tiers, then a second pass
verified under-30 status from personal sites and CVs and cut ten names on age. Two of
the most accomplished names in tier A were roughly a decade too old for the
under-30 filter, which only showed up by checking graduation years.

Two lessons from that run worth repeating:

- The extra accounts pulled after the first analysis pass added 31 geography matches
  and almost nothing to the domain shortlist. The tail of a following list is older and
  lower-signal. Do not block the deliverable waiting for 100% coverage.
- The strongest names in a general list are often the worst fit for a specific
  question. A 135-follower account was a better fit than a 16k-follower one.

## Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| Only 200 or 500 accounts returned | CLI `maxCount` cap | use `pull_following.py`, not `twitter following` |
| `HTTP 429` traceback | rate limit, unhandled | run under `run_pull.sh`, lower `--delay` to 2.5 and raise it if 429s persist |
| Restart starts from zero | missing `.state` file | do not delete it; it is the resume cursor |
| Empty or tiny result set | `require: true` on too many groups | relax to one required group |
| Everything matches | location `search_in` includes `bio` | restrict to `["location"]` or pass `--strict-only` |
| Wrong person pulled | name instead of handle | confirm the handle from `twitter user` output first |
