# Calibration, batches and improvement

## Initial status

This version is a source-grounded rubric and review workflow. It has not demonstrated that it predicts founder success or reproduces the reviewer's decisions. Bank tags and keyword lifts are hypotheses. A historical 6x mention lift in a selected IC corpus is not a likelihood ratio, causal effect, selection probability or valid scoring weight. The available corpus is selected, stage-confounded and contains duplicates and uneven outcomes.

## Three separate tests

1. Taste agreement: can an assessment made without seeing the reviewer's label reproduce their reasoning and review order?
2. Selection agreement: does it align with actual panel decisions? Preserve reviewer disagreement. This is a different target from an individual reviewer's taste.
3. Later outcomes: do the pre-selection observations relate to subsequent execution or company performance? An offer, IC funding and durable company success are separate labels and time horizons.

Never combine these labels. A rejection with no follow-up is not a failed founder. Funding after months of EF support cannot be used as information available at the initial interview.

## Holdout procedure

Use a fresh session with no prior candidate context and the restricted reading route in SKILL.md. Never load named taste examples or private case notes into that reviewing session. If a test identity or decision is recognized, mark it contaminated and remove it from the held-out denominator.

Create candidate packs containing only information available before the target judgment; withhold private notes, embedded assessment summaries, final decisions and post-cutoff updates. Scrub labels in filenames, summary sections, assessment headings and inline evaluator comments too. Mask candidate identifiers if needed to prevent recognition. A curator must check the whole pack, not just remove a Private Notes section. Keep the answer key separate. A source page that paraphrases a hidden rating is label leakage. Distinct people from the same team belong in the same split. Closely duplicated meetings belong in the same split.

Use a balanced range of strong positives, credible but ordinary profiles, negatives, unknowns, CEO/CTO paths, sparse profiles and reviewer disagreements. A modest initial pack of 12 to 20 cases is more honest than a fictitious benchmark. Include chronology and technical domain variety. Track confidence and abstentions.

Ask the reviewing agent to apply the skill without the answer key. Compare rating rationales, top-k review overlap, pairwise ordering agreement (ties explicit), false-positive priorities, and missed upside cases. Report denominator, label provenance, split method and retrieval limitations. Do not claim precision when the comparison label is incomplete. Ask the reviewer to inspect disagreements with both evidence sets visible, without calling either side ground truth by default.

If label data exists, report metrics separately by evidence depth and stage; check for access and prestige effects. Do not collect sensitive attributes to create a fairness dashboard. Test counterfactuals by changing irrelevant sensitive facts in synthetic cases while keeping professional evidence fixed: the judgment must remain unchanged.

## Behavioral challenge pack

The bundled cases in `challenge-cases.json` are synthetic, not real applicants. Each includes a `must` list. Use them to run an agent review, then inspect its outputs against those behaviors. The source checker and JSON validator do not perform this reasoning test. No agreement rate may be claimed from reading the answers.

## Batch invariants

Allocate the same initial evidence budget per candidate and the same targeted follow-up for comparable uncertainty. Deepen sparse high-upside profiles rather than only polishing already visible ones. If a time limit prevents full review, mark the exact unreviewed subset and avoid a “top candidates” claim over the full set. A preliminary queue must say which profiles were covered.

Build individual ledgers first, then rank review priority by independent, attributable upside and actionability. Avoid min-max scores, quota-driven tier inflation, institutional prestige ties and raw signal counts. Keep stable order for ties. Report people whose inclusion depends on one unverified claim in the verification queue. External commitments may affect EF timing without changing founder ability. Never treat interest in another accelerator as dishonesty or lack of founder commitment.

## Feedback contract

Append feedback with candidate_id, review_id, assessor, timestamp, original band, corrected band, exact feedback, reasons, evidence_ids, stage, scope (case / provisional_rule / confirmed_rule), and contradicting_cases. Do not overwrite the original output. Revisions retain previous judgment and explain the new evidence.

Before promoting a proposed taste rule, find independent supporting events and counterevidence; compare out of sample. If all support is one person's repeated story, there is one case. Explicit current reviewer instructions can settle a scoped judgment, but never make an unvalidated predictive claim true. Each future rule needs provenance and a scope that can be revoked.
