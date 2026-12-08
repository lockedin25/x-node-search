# Filter recipes

Battle-tested patterns for the `filter_accounts.py` spec. Written after a run on
24,832 accounts where naive matching produced confident nonsense.

## The core problem

Every field you can filter on is **self-declared free text**. A location string is not
a place, it is a joke, a slogan, a flag, or a vacation. Treat all of it as evidence to
be graded, never as fact.

Three grades, and the output should carry them:

- **strong** the declared location field matched
- **weak** only the bio matched
- **excluded** matched a place, but a second place was named, or the match was a slogan

## Geography: the false positives that will burn you

Verified collisions from real data:

| Pattern | Collides with | Guard |
|---|---|---|
| `Delhi` | Delhi, New York; Delhi, Ohio; Delhi, Ontario; Delhi, Iowa | `\bdelhi\b.{0,12}\b(new york\|ny\|ohio\|ontario\|iowa\|california\|ca\|texas)\b` |
| `Kochi` | Kōchi, Japan | `\bkochi\b.{0,10}\bjapan\b` |
| `Surat` | Surat Thani, Thailand; Surat, Indonesia | `\bsurat\b.{0,10}\b(thani\|indonesia)\b` |
| `India` | Indiana, Indianapolis, Indian Ocean | `\bindia\b` word boundary handles all of these |
| `IN` | Indiana | never use bare country codes |
| `Goa` | Goa, Portugal | low risk but cheap to guard |
| `Akhand Bharat` | political concept, not a residence | phrase-level exclusion |
| `🇮🇳` alone | someone in NYC listing three flags | demote to weak, never strong |
| `UK & India` | a UK company describing its coverage | demote when another place is named |

The general rule that fixed most of it: **if a location names another place, India (or
whatever target) must be demoted.** Implemented as `other_places` plus
`demote_when_other_present`.

## Country and city vocabularies

Build the `any_of` list in three bands so the tiering survives later edits.

**Unambiguous, safe to call strong**
Country name with word boundaries, flag emoji (only when not accompanied by another
country), and major cities that exist overwhelmingly in one country. For India:
`bengaluru, bangalore, mumbai, bombay, new delhi, noida, gurgaon, gurugram, pune,
hyderabad, chennai, madras, kolkata, calcutta, ahmedabad, jaipur, lucknow, indore,
bhopal, nagpur, nashik, patna, ranchi, bhubaneswar, guwahati, kochi, cochin,
thiruvananthapuram, trivandrum, kozhikode, coimbatore, madurai, trichy, visakhapatnam,
vizag, vijayawada, mysore, mysuru, mangalore, manipal, chandigarh, ludhiana, amritsar,
dehradun, shimla, srinagar, jammu, panaji`.

**Also strong, because they anchor a person institutionally**
Top institutes and employers imply a location even without a city:
`\biit\b, \biisc\b, \biim\b, \bnit\b, \bbits pilani\b, \bisb\b, \biiit\b, \baiims\b`.

**Weak, needs corroboration**
State names alone, airport codes (`BLR, BOM, DEL, MAA, HYD, CCU, AMD, PNQ, COK`),
currency and scale words (`₹`, `crore`, `lakh`), language identities (`Tamil`,
`Malayali`, `Gujarati`). Any of these is a hint, not a location.

## Domain and role vocabularies

**Score groups separately. Do not require both.** This was the single biggest recall
bug in the first pass: requiring an AI word AND a builder word in the same bio dropped
researchers and engineers who describe themselves only by role.

Domain group for AI, weighted 3:

```
\bai\b, \ba\.i\b, artificial intelligence, \bllms?\b, large language model,
generative ai|\bgenai\b, agentic|\bagents?\b, machine learning|\bml\b,
deep learning, \bneural\b, \btransformers?\b, foundation model, \bdiffusion\b,
multimodal, \bgpt\b|chatgpt|\bclaude\b|\bgemini\b|\bllama\b, \binference\b,
fine.?tun, pre.?train, computer vision, \bnlp\b, \bspeech\b|\basr\b|\btts\b,
robotics|autonomous, \bagi\b, \bslm[s]?\b, vector db|embeddings, \brag\b,
pytorch|tensorflow|jax, hugging ?face, \bmlops\b|\bllmops\b, data scien
```

Named employers and labs are strong domain signals because people rarely write the
word but do name where they work:

```
openai, anthropic, deepmind, mistral, cohere, perplexity, groq, scale ai,
hugging face, weights ?& ?biases, sarvam, krutrim, ai4bharat, databricks
```

Role group, weighted 1 to 3 by strength:

```
co.?founder (3), \bfounder\b (3), \bbuilding\b|\bi build\b (3),
\bhacker\b|\bindie\b|\btinkerer\b (3), \bceo\b|\bcto\b|\bcoo\b (2),
\bengineer\b|\bswe\b (2), \bdeveloper\b|\bdev\b (2), \bmaintainer\b (2),
\bmaker\b|\bsolopreneur\b (2), shipped|\bshipping\b (1), startup (1)
```

**Hardware trap:** `gpu`, `cuda`, `nvidia`, `amd` match semiconductor and gaming
hardware accounts that have nothing to do with building AI. Keep them out of the
domain group, or filter those accounts out explicitly.

**Company trap:** brand accounts and anonymous aggregators match every domain term.
Exclude them by hand at the audit stage, they are easier to spot visually than in regex.

## Age, seniority and "under 30"

X has no age field. There is no shortcut. Establish it from:

1. A stated age in the bio (`"22"`, `"age 23"`), which is `STATED`.
2. Graduation or batch year (`CS NIT'24`), which fixes an undergrad start and therefore
   an age band. `INFERRED`.
3. A personal site or CV with an education table and dated roles. `INFERRED`.
4. Nothing found. That is `UNVERIFIED`, and it must be reported as unknown rather than
   guessed.

**The trap:** career shape lies in both directions. A "Chief AI Scientist" is usually
35 to 45; a B.Tech year of 2010 puts someone at roughly 38 even if their bio is
current-sounding. Two Tier-A names in the reference run were cut purely because
graduation years appeared on their university pages.

**Verification sources by yield**

| Source | What it gives |
|---|---|
| Personal site `/about` or CV PDF | education years, dated roles, best single source |
| GitHub profile + pinned repos | project timeline, contribution history |
| Google Scholar / OpenReview | paper years, which bracket degree progress |
| LinkedIn | authoritative but often blocked to fetch; ask the user to check |
| Company about/team page | current role and seniority |

Never present an `INFERRED` age as a fact to a third party. Label it.

## Seniority signals that cut both ways

- `ex-Uber`, `prev Google`, `ex-DeepMind` implies a multi-year career, so likely 28+.
- `open to work`, `looking for internship`, `CS '24` implies early career.
- `Chief ...`, `Head of ...`, `2x founder` implies a decade of compounding.
- High follower count is not seniority. It is often just posting frequency.

## Output fields worth keeping

`match, score, hits, screenName, name, followers, following, tweets, verified,
location, bio, url, id`

`hits` matters most for audit: it shows exactly which regex fired, so a wrong row can
be diagnosed in seconds instead of re-running the filter.

## Iteration checklist

Run, read the top 30, then adjust:

- Too few results: relax `require` to a single group, widen `any_of`, or lower
  `min_score`.
- Too many: set `require: true` on the domain group, add `other_places`, add exclusions.
- Right count, wrong people: the vocabulary is wrong, not the threshold. Add the words
  the target population actually uses.
- Duplicates: dedupe by `id`, not handle, since handles get renamed.
