#!/usr/bin/env python3
"""Snapshot the question bank, map signals to rubric dimensions, and check hash drift."""
import argparse
import collections
import hashlib
import json
import re
from datetime import date
from pathlib import Path

FAMILIES = {
    "ED": ["ertp", "learning"],
    "EA": ["agency", "drive"],
    "CP": ["ertp", "technical"],
    "RS": ["technical", "learning"],
    "FT": ["technical", "ertp"],
    "OS": ["technical", "agency"],
    "OJ": ["agency", "commerciality"],
    "HK": ["technical", "drive"],
    "VE": ["agency", "learning"],
    "FD": ["agency", "commerciality"],
    "CM": ["commerciality"],
    "CA": ["ertp", "technical"],
    "LD": ["followership"],
    "TR": ["followership"],
    "UC": ["agency"],
    "AU": ["clarity"],
    "PG": ["ertp"],
    "ME": ["technical", "commerciality"],
    "DT": [],
    "RD": [],
    "AN": [],
    "IK": ["technical"],
    "KN": ["technical"],
    "IB": ["technical"],
    "INF": [],
    "CV": [],
    "P": [],
    "O": [],
    "H": [],
    "C": [],
}

# Explicit reviewed exclusions avoid substring errors such as health/healthcare or
# age mentioned only in a definition saying not to infer age.
EXCLUDED_IDS = {"H2", "C2", "C3", "P29", "P35", "IK2", "IK3", "PG8", "DT3", "UC4"} | {
    f"EA{i}" for i in range(1, 8)
}
CONTEXT_IDS = {"DT0", "DT1", "DT2", "DT4", "DT5", "DT6", "ME3", "ED9", "P28", "RD2", "LD11"}

PROFESSIONAL_PROMPTS = {
    "RD2": "What professional responsibilities and outcomes provide the right comparison group? Do not prefer a fixed range of years after a degree.",
    "LD11": "What did the person actually lead, who chose to follow, and what changed? Do not use years since graduation as a bonus.",
    "IK1": "If the current brief is an IIT Kanpur campus campaign, verify current enrollment for logistics only. Do not score graduation year or infer age.",
    "IB1": "If the current brief is an IIT Bombay campus campaign, verify current enrollment for logistics only. Do not score graduation year or infer age.",
    "P36": "What availability and participation constraints does the person state for the current cohort? No graduation-year preference or dropout bonus.",
    "P8": "What original technical research did the person personally complete, and what depth does it establish? Do not use a fixed PhD completion year.",
    "P37": "What participation or relocation arrangements are possible under the current cohort brief? Location is logistics, not a founder-quality bonus.",
    "C1": "What actual availability constraints does current study create for the specified cohort? Use direct participation evidence and current policy, not the historical date.",
    "P28": "What dated increases in responsibility or personally owned outcomes demonstrate continued outperformance? Ignore youngest claims and inferred age.",
    "ED9": "What difficult learning or work was completed, with what ownership and evidence? Ignore starting-university age.",
    "DT0": "What did the person independently accomplish, and what resources were actually available for this work? No background or hardship rating.",
    "DT1": "What technical or commercial outcome did the person personally achieve? Evaluate the work rather than institution-to-institution prestige distance.",
    "DT2": "What substantive work did the person teach themselves to build, and how is ownership established?",
    "DT4": "What self-initiated commercial work did the person do? Evaluate ownership and customer learning, not the need to fund education or age at earning.",
    "DT5": "What substantive technical or commercial work did the person personally achieve? Education route is not a bonus or penalty.",
    "DT6": "Assess concrete professional outcomes and resources. Do not derive a background-based distance-travelled score.",
    "ME3": "What operating decisions and outcomes did the person personally own in the business? Family ownership is neither positive nor negative.",
    "AN10": "What owned outcomes are established relative to actual professional responsibility? Experience length and seniority alone are not negatives.",
    "AN9": "What founding intent and timing does the person state? Employment interest affects readiness only, not ability or integrity.",
}

# Routes identify questions to investigate, never dimensions automatically proven.
CORE_ROUTES = {
    "O1": ["ertp"], "O2": ["ertp", "technical"], "O3": ["ertp", "technical"],
    "O4": ["technical"], "O5": ["agency"], "O6": ["agency", "commerciality"],
    "O7": ["ertp"], "O8": ["technical"], "O9": ["technical"], "O10": ["ertp"],
    "P1": ["ertp"], "P1a": ["ertp"], "P2": ["ertp"], "P3": ["ertp"], "P4": ["ertp"],
    "P5": ["ertp"], "P6": ["technical"], "P7": ["technical"], "P8": ["technical"],
    "P9": ["technical"], "P10": ["technical"], "P11": ["agency", "commerciality"],
    "P12": ["technical"], "P13": ["technical"], "P14": ["technical"],
    "P15": ["technical", "followership"], "P16": ["ertp"], "P17": ["technical", "commerciality"],
    "P18": ["agency"], "P19": ["agency"], "P20": ["agency"], "P21": ["ertp"],
    "P22": ["commerciality"], "P23": ["commerciality"], "P24": ["commerciality"],
    "P25": ["ertp"], "P26": ["agency", "learning"], "P27": ["agency"], "P28": ["ertp"],
    "P29": [], "P30": ["followership"], "P31": ["followership"], "P32": ["agency"],
    "P33": ["clarity"], "P34": ["technical", "agency"], "P35": [], "P36": [],
    "P37": [], "P38": ["drive"], "P39": ["learning"],
    "CP9": ["ertp"], "CP10": ["ertp", "drive"], "CP11": ["ertp"], "CP12": ["clarity"],
    "CP14": ["judgment"], "CP20": ["commerciality"], "CP21": ["ertp"], "CP23": ["ertp"],
    "CA1": ["agency"], "CA2": ["technical"], "CA3": ["ertp"], "CA4": ["commerciality"],
    "CA5": ["technical"], "CA6": ["technical"], "CA7": ["agency"],
    "CA8": ["agency", "commerciality"], "CA9": ["ertp"], "CA10": ["technical"],
    "CA11": ["agency"], "CA12": [], "CA13": ["technical", "commerciality"],
    "CA14": ["ertp"], "CA15": ["commerciality"], "CA16": ["technical", "commerciality"],
    "CA17": ["technical"], "CA18": ["commerciality"], "CA19": ["judgment"], "CA20": [],
    "AU1": [], "AU2": [], "AU3": [], "AU4": [], "AU5": [], "AU6": ["clarity", "learning"],
    "AU7": ["clarity"], "AU8": ["technical"], "AU9": ["clarity"], "AU10": [],
    "AU11": ["commerciality"], "AU12": ["technical"], "AU13": [],
    "AU14": ["commerciality"], "AU15": ["drive"],
    "IK1": [], "IK2": [], "IK3": [], "IK12": [], "IB1": [],
    "IK14": ["technical", "clarity"], "IK17": ["drive"], "KN8": ["technical", "commerciality"],
}
CORE_ROUTES = {k: ["clarity" if x == "judgment" else x for x in v] for k, v in CORE_ROUTES.items()}


def build(bank, baseline=None):
    if baseline is None:
        registry = Path(__file__).resolve().parents[1] / "references" / "baseline-question-hashes.json"
        baseline = json.loads(registry.read_text(encoding="utf-8")) if registry.exists() else {}
    ids = [q["id"] for q in bank]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate bank IDs")
    rows = []
    for q in bank:
        family = re.match(r"[A-Za-z]+", q["id"]).group().upper()
        excluded = q["id"] in EXCLUDED_IDS
        if excluded:
            mode = "archival_only"
            note = "Sensitive trait, early-start age proxy, or sensitive-background family; exclude from judgment. Use separate professional evidence if available."
        elif q["id"] in CONTEXT_IDS:
            mode = "manual_interpretation"
            note = "Use concrete work, opportunity and constraints only; do not score age, family status, hardship, wealth or inferred socioeconomic background."
        elif q["kind"] == "hard" or family in {"H", "C", "RD", "CV"} or q["id"] in {"IK1", "IB1", "P36", "P37"}:
            mode = "current_brief_required"
            note = "Historical eligibility or logistics prompt; verify current requirement. Never infer age from education dates."
        elif q["kind"] == "conditional" or family == "AN":
            mode = "manual_interpretation"
            note = "Not an automatic negative. Require affirmative relevant behavior; unknown does not fail."
        elif family in {"P", "O", "INF"}:
            mode = "manual_interpretation"
            note = "Read exact definition and assign relevant dimension; no automatic override."
        else:
            mode = "evidence_prompt"
            note = "Check ownership, scope and independence. No point for a Yes answer."
        digest = hashlib.sha256(json.dumps(q, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        pending = baseline.get(q["id"]) != digest
        if pending:
            mode = "pending_review"
            note = "New or changed definition; withhold from judgments until its exact wording and routing are inspected and its baseline hash is explicitly updated."
        rows.append({
            "id": q["id"],
            "family": family,
            "original_kind": q["kind"],
            "dimensions": [] if excluded or pending else CORE_ROUTES.get(q["id"], FAMILIES.get(family, [])),
            "use": mode,
            "note": note,
            "ask_if_original": q.get("ask_if"),
            "professional_prompt": PROFESSIONAL_PROMPTS.get(q["id"]),
        })
    return rows


def main():
    default_bank = Path(__file__).resolve().parents[2] / "questions" / "bank.json"
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", type=Path, default=default_bank, help="Path to signal bank JSON")
    ap.add_argument("--check", action="store_true", help="Report drift without writing")
    ap.add_argument(
        "--write-reviewed-snapshot",
        action="store_true",
        help="Write only after inspecting changed definitions and updating exclusions/rewrites as needed",
    )
    args = ap.parse_args()

    ref = Path(__file__).resolve().parents[1] / "references"
    snap_path = ref / "signal-bank.snapshot.json"
    bank_source = args.bank if args.bank.exists() else snap_path
    bank_bytes = bank_source.read_bytes()
    snap_bytes = snap_path.read_bytes() if snap_path.exists() else b""
    bank_changed = hashlib.sha256(bank_bytes).hexdigest() != hashlib.sha256(snap_bytes).hexdigest()

    bank = json.loads(bank_bytes.decode("utf-8"))
    mapping = build(bank)

    if args.write_reviewed_snapshot and not args.bank.exists():
        raise SystemExit("Cannot refresh from a missing bank file; omit --write-reviewed-snapshot to inspect offline")
    if args.write_reviewed_snapshot and not args.check:
        snap_path.write_bytes(bank_bytes)
        (ref / "signal-map.json").write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "check_only": not args.write_reviewed_snapshot or args.check,
        "snapshot_date": str(date.today()),
        "bank_count": len(bank),
        "bank_changed_vs_snapshot": bank_changed,
        "routing": dict(collections.Counter(r["use"] for r in mapping)),
    }, indent=2))


if __name__ == "__main__":
    main()
