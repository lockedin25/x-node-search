#!/usr/bin/env python3
"""Config-driven filter over a pulled following list.

Write a JSON filter spec and run this against a pulled JSONL file. Nothing is
hardcoded, so the same engine serves geography, role, domain, seniority or any
combination.

Usage:
    python filter_accounts.py accounts.jsonl filter.json out.csv [--strict-only] [--top 30]

Filter spec (all keys optional except groups):

{
  "name": "india-ai-builders",
  "location": {
    "require": true,
    "search_in": ["location", "bio"],
    "any_of": ["\\bindia\\b", "\\bbengaluru\\b"],
    "none_of": ["\\bnew york\\b"],
    "other_places": ["\\busa\\b", "\\blondon\\b"],
    "demote_when_other_present": true
  },
  "groups": [
    {"name": "domain", "weight": 3, "require": true, "terms": ["\\bai\\b", "\\bllm\\b"]},
    {"name": "role", "weight": 1, "require": false, "terms": ["founder", "building"]}
  ],
  "min_score": 0,
  "min_followers": 0,
  "exclude": {
    "patterns": ["\\bcompany\\b"],
    "handles": ["spamaccount"]
  },
  "sort_by": ["score", "followers"]
}

match field is "strong" when the location matched the declared location field, and
"weak" when it only matched because the bio was searched or another place was also
present. Treat weak rows as leads to qualify, not facts.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys

OUT_FIELDS = ["match", "score", "hits", "screenName", "name", "followers",
              "following", "tweets", "verified", "location", "bio", "url", "id"]


def compile_all(patterns, flags=re.I):
    """Compile a list of regex pattern strings."""
    return [re.compile(p, flags) for p in (patterns or [])]


def first_hit(text, regexes):
    """Return the first matched substring across compiled regexes, or None."""
    for rx in regexes:
        m = rx.search(text)
        if m:
            return m.group(0).strip()
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("accounts")
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument(
        "--strict-only",
        action="store_true",
        help="Keep only 'strong' matches when location filtering is enabled",
    )
    ap.add_argument(
        "--top",
        type=int,
        default=30,
        help="Number of preview rows to print to stdout (default: 30)",
    )
    args = ap.parse_args()

    with open(args.spec, encoding="utf-8") as fh:
        spec = json.load(fh)

    loc = spec.get("location") or {}
    loc_require = bool(loc.get("require", False))
    search_in = loc.get("search_in") or (["location"] if loc_require else [])
    loc_any = compile_all(loc.get("any_of"))
    loc_none = compile_all(loc.get("none_of"))
    loc_other = compile_all(loc.get("other_places"))
    demote = bool(loc.get("demote_when_other_present", True))

    groups = []
    for g in spec.get("groups") or []:
        groups.append({
            "name": g.get("name", "group"),
            "weight": float(g.get("weight", 1)),
            "require": bool(g.get("require", False)),
            "regexes": compile_all(g.get("terms")),
        })

    excl = spec.get("exclude") or {}
    excl_pat = compile_all(excl.get("patterns"))
    excl_handles = {h.strip().lower().lstrip("@") for h in (excl.get("handles") or []) if h}
    min_score = float(spec.get("min_score", 0))
    min_followers = int(spec.get("min_followers", 0))
    sort_by = spec.get("sort_by") or ["score", "followers"]

    rows = []
    scanned = 0
    blank_loc = 0
    with open(args.accounts, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                u = json.loads(line)
            except json.JSONDecodeError:
                continue
            scanned += 1

            location = (u.get("location") or "").strip()
            if not location:
                blank_loc += 1

            handle = u.get("screenName") or ""
            if handle.lower().lstrip("@") in excl_handles:
                continue
            if u.get("followers", 0) < min_followers:
                continue

            bio = (u.get("bio") or "").strip()
            name = (u.get("name") or "").strip()
            url = (u.get("url") or "").strip()
            blob = f"{bio} {name} {url}"

            if excl_pat and any(rx.search(blob) for rx in excl_pat):
                continue

            # ---- location gate ----
            match = ""
            loc_evidence = ""
            if loc_require and loc_any:
                loc_for_match = "" if any(rx.search(location) for rx in loc_none) else location
                if loc_for_match and any(rx.search(loc_for_match) for rx in loc_other) and demote:
                    # names another place, so this location is not primary
                    weak_hit = first_hit(loc_for_match, loc_any)
                    if weak_hit:
                        match, loc_evidence = "weak", weak_hit
                elif loc_for_match:
                    loc_hit = first_hit(loc_for_match, loc_any)
                    if loc_hit:
                        match, loc_evidence = "strong", loc_hit
                if not match and "bio" in search_in:
                    bio_hit = first_hit(bio, loc_any)
                    if bio_hit:
                        match, loc_evidence = "weak", bio_hit
                if not match:
                    continue
                if args.strict_only and match != "strong":
                    continue
            else:
                match = "n/a"

            # ---- scoring ----
            score = 0.0
            hit_parts = []
            if loc_evidence:
                hit_parts.append(f"loc:{loc_evidence}")
            failed_required = None
            for g in groups:
                hits = sorted({m.group(0).strip().lower() for rx in g["regexes"] for m in [rx.search(blob)] if m})
                if hits:
                    score += g["weight"] * len(hits)
                    hit_parts.append(f"{g['name']}:" + ",".join(hits[:4]))
                elif g["require"]:
                    failed_required = g["name"]
                    break
            if failed_required:
                continue
            if score < min_score:
                continue

            rows.append({
                "match": match,
                "score": round(score, 1),
                "hits": "; ".join(hit_parts),
                "screenName": handle,
                "name": name,
                "followers": u.get("followers", 0),
                "following": u.get("following", 0),
                "tweets": u.get("tweets", 0),
                "verified": u.get("verified", ""),
                "location": location,
                "bio": bio.replace("\n", " "),
                "url": url,
                "id": u.get("id", ""),
            })

    # dedupe by id, keep highest score
    best: dict[str, dict] = {}
    for r in rows:
        key = r["id"] or r["screenName"]
        if key not in best or r["score"] > best[key]["score"]:
            best[key] = r
    final = list(best.values())

    def sort_key(r):
        keys = []
        for field in sort_by:
            if field == "score":
                keys.append(-r["score"])
            elif field == "followers":
                keys.append(-r["followers"])
            elif field == "match":
                keys.append(0 if r["match"] == "strong" else 1)
            else:
                keys.append(0)
        return tuple(keys)

    final.sort(key=sort_key)

    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=OUT_FIELDS)
        w.writeheader()
        w.writerows(final)

    strong = sum(1 for r in final if r["match"] == "strong")
    weak = sum(1 for r in final if r["match"] == "weak")
    blank_pct = (blank_loc / scanned * 100.0) if scanned else 0.0
    print(f"scanned {scanned} (blank location: {blank_loc}, {blank_pct:.1f}%) -> "
          f"{len(final)} matches (strong {strong}, weak {weak}) -> {args.out}")

    top_n = max(0, args.top)
    for r in final[:top_n]:
        print(f"  {r['match']:<6} {r['score']:>5} {r['followers']:>9,} "
              f"@{r['screenName']:<20} {(r['location'] or '(blank)')[:26]:<26} "
              f"{r['bio'][:70]}")
    if len(final) > top_n:
        print(f"  ... {len(final) - top_n} more in the csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
