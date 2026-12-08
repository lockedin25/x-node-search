# Evidence and outputs

## Candidate ledger

Every material judgment cites evidence IDs. Each ledger item needs `id`, exact `claim`, `kind` (candidate_report / observed_artifact / observed_behavior / reviewer_judgment / outcome_record), `source`, `locator`, `event_date` (or unknown), `available_date` (when the source information became available), `retrieved_date`, `verification` (reported / directly_observed / corroborated / conflicting), `achievement_id`, and `limits`. Record individual ownership, unit, denominator and period for metrics. Use `outcome_record` only for the later decision/performance labels used in post-hoc calibration; they must not support intrinsic ratings. Evidence of earlier venture outcomes belongs in an appropriate claim/artifact record and retains its dates. For `observed_behavior`, record the task, what happened and who observed it. A directly observed explanation can support clarity without establishing that all narrated achievements occurred. A claim cannot corroborate itself through a copied biography, wiki page or search snippet.

For example, “20M users used the employer's product” does not establish that the candidate built the feature or generated the users. A merged PR establishes a contribution, not production adoption. Repo stars are attention, not retention. A patent filing is not a granted patent. A pilot, LOI, pipeline, revenue, GMV and ARR are different facts. Retain the original units and periods. Check source-date and publication-date differences.

`achievement_id` groups all descriptions of the same underlying event. One product crossing 1K/10K/100K users is one achievement; a medal and the university offer it enabled may also be dependent. A later distinct build can demonstrate repeated excellence. Record both independent and dependent links rather than count signal IDs.

For conflicting claims, preserve both, state whether the difference could be time/definition/identity, and name the deciding check. Recent does not automatically mean more reliable. Do not look up sensitive traits to settle a rating.

## Human-readable report

Lead with name, review band, confidence and the reason to spend time or defer. Then provide:

- Scope, stage, cutoff and identity confidence.
- The strongest attributable spike and why it is unusual relative to the stated peer group.
- A short chronology, with claims distinguished from verified events.
- Dimension table: rating or unknown, evidence IDs, contrary evidence, missing evidence, confidence.
- Role evidence and gaps; founder intent; cohort availability; EF value to this person.
- Separate operational-requirement table with authority and status. No sensitive-trait eligibility filters.
- Bull case, bear case and the strongest alternative explanation.
- Comparable case, exact similarity, important difference and attribution limit.
- Highest-value next question or artifact, and how each answer would change the review band.
- Explicit missing data and source-access limitations.

For a batch add a table with every candidate, band, readiness, strongest evidence, confidence and next action. Put priority reviews, verification leads and cultivation leads in separate queues. Include input count, deduplicated count, reviewed count and unreviewed count. Do not hide profiles that lack public artifacts. Do not invent a rejection list when the output is a review queue.

## Structured report

Produce one JSON object or a JSON list, using this shape. Optional fields can add detail, but preserve the required ones. The validator checks structure and citation references, not whether reasoning is correct.

```json
{
  "candidate_id": "stable-profile-id",
  "name": "Example",
  "review_date": "2026-11-16",
  "information_cutoff": "2026-11-16",
  "stage": "profile",
  "identity_confidence": "high",
  "band": "verify_first",
  "confidence": "low",
  "overall_tier": "unrated",
  "readiness": "unknown",
  "role_fit": "role unresolved",
  "stated_role_preference": "unknown",
  "ef_fit": {"status": "unknown", "rationale": "Program value not established", "evidence_ids": []},
  "peer_group": "Comparable engineers with responsibility for this class of system; rarity unestablished",
  "evidence": [],
  "dimensions": {
    "ertp": {"rating": "unknown", "evidence_ids": [], "confidence": "low", "rationale": "No individual contribution verified"},
    "agency": {"rating": "unknown", "evidence_ids": [], "confidence": "low", "rationale": "Not observed"},
    "drive": {"rating": "unknown", "evidence_ids": [], "confidence": "low", "rationale": "Not observed"},
    "learning": {"rating": "unknown", "evidence_ids": [], "confidence": "low", "rationale": "Not observed"},
    "clarity": {"rating": "unknown", "evidence_ids": [], "confidence": "low", "rationale": "Not observed"},
    "technical": {"rating": "unknown", "evidence_ids": [], "confidence": "low", "rationale": "Not observed"},
    "commerciality": {"rating": "unknown", "evidence_ids": [], "confidence": "low", "rationale": "Not observed"},
    "followership": {"rating": "unknown", "evidence_ids": [], "confidence": "low", "rationale": "Not observed"}
  },
  "requirements": [],
  "bull_case": "Candidate reports a potentially difficult system",
  "bear_case": "Individual contribution is unresolved",
  "alternative_explanation": "The reported outcome may describe a team rather than personal ownership",
  "next_check": {"question": "Show your contribution and the hardest design choice", "if_supported": "Consider priority_review if exceptionalism is established", "if_refuted": "Reassess the technical spike"},
  "limitations": ["Illustrative shape, not a completed assessment"]
}
```

Stages: profile / interview / hack / in_program. Readiness: active / exploring / later / not_interested / unknown. Confidence: low / medium / high. Requirements need name, authority, cohort, status (met / not_met / unknown / conflicting), evidence_ids. Include the exact effective date in authority when available. `overall_tier`: unrated / T1 / T2 / T3 / T4. A tier requires an explicit evidence-backed rationale in an added `tier_rationale` field.

Keep outputs private in a task output folder. No candidate contact details are needed. Human feedback records should use stable IDs and source locators rather than copying unrelated personal material.

`information_cutoff` is required and cannot follow review_date. Evidence used for ratings must have valid event_date and available_date on or before that cutoff. Unknown dates may be retained in the ledger but cannot support numeric ratings without resolving temporal eligibility. retrieved_date is the actual retrieval date and may be later in a retrospective review; it does not make later-created information eligible.

`role_fit` is CEO evidence / CTO evidence / CEO and CTO evidence / role unresolved. `stated_role_preference` is CEO / CTO / flexible / unknown. `ef_fit` needs status (strong / possible / limited / unknown), rationale and evidence_ids. It measures program value and current participation fit, independently of founder ability and desire to found; a mature active founder can have limited current EF value. Do not treat interest in other options as dishonesty.

For a preformed team, add `team_context` with the candidate's role preference, selection rationale for cofounders, personal ownership, observed coordination and unresolved fit questions. Do not inherit a stronger cofounder's rating. Cohort composition should be a separate scheduling note with the current brief as authority.

For a dimension rated 3 or 4, add `primary_evidence_ids` (a nonempty subset of evidence_ids) and `primary_support_rationale` describing what those primary observations establish. Other citations can supply context or contrary claims; they cannot automatically upgrade a reported claim. A priority rating needs at least one such strong dimension with medium/high confidence and eligible observed/corroborated primary support. Primary evidence must substantiate the strength of the spike itself, not merely verify a biography or a related employer. The validator cannot determine semantic relevance when an agent incorrectly labels an irrelevant artifact as primary; that still needs human inspection.

The rubric's repeated ERTP and followership anchors at 3 need at least two distinct achievement episodes, as do repeated-pattern anchors at 4. A single exceptionally difficult technical observation can still support technical priority. As a structural halo check, one identical ledger observation cannot be the sole support for more than three numeric dimensions. Distinct behavioral facets in one project need genuinely distinct observations and locators, not cosmetic duplication of the same success claim.
