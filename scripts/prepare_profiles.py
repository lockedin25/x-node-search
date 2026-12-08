#!/usr/bin/env python3
"""Stage 3 bridge: convert filter_accounts.py CSV into compact profile JSONs and manifest.csv.

Reads a filtered CSV (from scripts/filter_accounts.py) and optionally merges full fields
from the raw JSONL capture, fetches recent X posts via `twitter`, or fetches GitHub user
summaries via `gh`. Both network enrichments are OFF by default so offline runs require
zero external credentials.

Usage:
    python3 scripts/prepare_profiles.py filtered.csv --out-dir profiles/
    python3 scripts/prepare_profiles.py filtered.csv --raw-jsonl following.jsonl --out-dir profiles/
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

EMPTY = (None, "", [], {})
GITHUB_RE = re.compile(r"https?://(?:www\.)?github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)", re.I)
GITHUB_RESERVED = {
    "about", "apps", "blog", "collections", "contact", "customer-stories",
    "enterprise", "events", "explore", "features", "issues", "login",
    "marketplace", "new", "notifications", "orgs", "pricing", "pulls",
    "search", "security", "settings", "signup", "site", "sponsors",
    "team", "topics", "trending",
}
MANIFEST_FIELDS = ["login", "profile_url", "name", "location", "followers", "match", "score"]


def clean(value: Any) -> Any:
    """Drop empty fields recursively so prompts stay compact."""
    if isinstance(value, dict):
        cleaned = {k: clean(v) for k, v in value.items()}
        return {k: v for k, v in cleaned.items() if v not in EMPTY}
    if isinstance(value, list):
        return [item for item in (clean(v) for v in value) if item not in EMPTY]
    return value


def to_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value)) if value not in (None, "") else default
    except (ValueError, TypeError):
        return default


def to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value) if value not in (None, "") else default
    except (ValueError, TypeError):
        return default


def to_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    s = str(value or "").strip().lower()
    if s in {"true", "1", "yes"}:
        return True
    if s in {"false", "0", "no"}:
        return False
    return None


def load_raw_index(path: Path) -> tuple[dict[str, dict], dict[str, dict]]:
    """Index raw JSONL accounts by id and lowercase screenName."""
    by_id: dict[str, dict] = {}
    by_handle: dict[str, dict] = {}
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            uid = str(obj.get("id") or "").strip()
            handle = str(obj.get("screenName") or "").strip().lower().lstrip("@")
            if uid:
                by_id[uid] = obj
            if handle:
                by_handle[handle] = obj
    return by_id, by_handle


def fetch_tweets(handle: str, max_posts: int) -> list[dict[str, Any]] | None:
    """Fetch recent posts via twitter-cli if available; fail gracefully with a warning."""
    if not shutil.which("twitter"):
        print(f"warning: `twitter` CLI not found; skipping tweets for @{handle}", file=sys.stderr)
        return None
    try:
        proc = subprocess.run(
            ["twitter", "user-posts", handle, "--max", str(max_posts), "--json"],
            capture_output=True,
            text=True,
            timeout=45,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"warning: twitter user-posts failed for @{handle}: {exc}", file=sys.stderr)
        return None
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip()[:160]
        print(f"warning: twitter user-posts exited {proc.returncode} for @{handle}: {msg}", file=sys.stderr)
        return None
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        print(f"warning: invalid JSON from twitter user-posts for @{handle}", file=sys.stderr)
        return None

    items = payload if isinstance(payload, list) else payload.get("data") or payload.get("tweets") or []
    posts: list[dict[str, Any]] = []
    for post in items[:max_posts]:
        if not isinstance(post, dict):
            continue
        author = post.get("author") if isinstance(post.get("author"), dict) else {}
        screen = author.get("screenName") or handle
        pid = post.get("id") or ""
        created = post.get("createdAtISO") or post.get("createdAt") or ""
        quoted = post.get("quotedTweet") if isinstance(post.get("quotedTweet"), dict) else None
        quoting = None
        if quoted:
            q_author = (quoted.get("author") or {}).get("screenName") or ""
            quoting = f"@{q_author}: {quoted.get('text', '')}".strip(": ")
        posts.append(clean({
            "date": str(created)[:10] if created else "",
            "url": f"https://x.com/{screen}/status/{pid}" if pid else "",
            "retweet_of": screen if post.get("isRetweet") else None,
            "text": post.get("text") or "",
            "quoting": quoting,
        }))
    return posts


def extract_github_username(url: str, bio: str) -> str | None:
    for text in (url, bio):
        for match in GITHUB_RE.finditer(text or ""):
            user = match.group(1)
            if user.lower() not in GITHUB_RESERVED:
                return user
    return None


def fetch_github_profile(username: str) -> dict[str, Any] | None:
    """Fetch public GitHub user + top recent repos via `gh api`; fail gracefully."""
    if not shutil.which("gh"):
        print(f"warning: `gh` CLI not found; skipping GitHub fetch for {username}", file=sys.stderr)
        return None
    try:
        u_proc = subprocess.run(
            ["gh", "api", f"users/{username}"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if u_proc.returncode != 0:
            msg = (u_proc.stderr or u_proc.stdout or "").strip()[:160]
            print(f"warning: gh api users/{username} failed: {msg}", file=sys.stderr)
            return None
        user = json.loads(u_proc.stdout)

        r_proc = subprocess.run(
            ["gh", "api", f"users/{username}/repos?sort=updated&per_page=10"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        repos_raw = json.loads(r_proc.stdout) if r_proc.returncode == 0 else []
    except Exception as exc:  # noqa: BLE001
        print(f"warning: GitHub enrichment error for {username}: {exc}", file=sys.stderr)
        return None

    repos = []
    if isinstance(repos_raw, list):
        for repo in repos_raw:
            if not isinstance(repo, dict) or repo.get("fork"):
                continue
            repos.append(clean({
                "name": repo.get("name"),
                "url": repo.get("html_url"),
                "description": repo.get("description"),
                "language": repo.get("language"),
                "stars": repo.get("stargazers_count"),
                "forks": repo.get("forks_count"),
                "updated_at": str(repo.get("updated_at") or "")[:10],
            }))

    return clean({
        "login": user.get("login"),
        "url": user.get("html_url"),
        "name": user.get("name"),
        "bio": user.get("bio"),
        "company": user.get("company"),
        "location": user.get("location"),
        "blog": user.get("blog"),
        "followers": user.get("followers"),
        "public_repos": user.get("public_repos"),
        "created_at": str(user.get("created_at") or "")[:10],
        "repositories": repos,
    })


def serialized_size(record: dict[str, Any]) -> int:
    return len(json.dumps(record, ensure_ascii=False, separators=(",", ":")))


def trim_record(record: dict[str, Any], max_chars: int) -> dict[str, Any]:
    """Trim oldest posts then lowest-star/oldest repos only when above max_chars."""
    omitted: dict[str, int] = {}
    posts = (record.get("x") or {}).get("posts") or []
    repos = (record.get("github") or {}).get("repositories") or []
    while serialized_size(record) > max_chars and (posts or repos):
        if posts:
            posts.pop()
            omitted["x_posts"] = omitted.get("x_posts", 0) + 1
        elif repos:
            repos.pop()
            omitted["github_repositories"] = omitted.get("github_repositories", 0) + 1
    if omitted:
        record["omitted"] = omitted
    return clean(record)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("filtered_csv", type=Path, help="Output CSV from scripts/filter_accounts.py")
    ap.add_argument("--out-dir", type=Path, required=True, help="Directory to write <handle>.json files and manifest.csv")
    ap.add_argument("--raw-jsonl", type=Path, help="Optional raw JSONL capture to restore full unflattened bio, likes, and createdAt")
    ap.add_argument("--fetch-tweets", type=int, default=0, help="Optional: fetch up to N recent X posts per account via `twitter` CLI (default: 0 = off)")
    ap.add_argument("--fetch-github", action="store_true", help="Optional: fetch public GitHub profile/repos when github.com URL is linked via `gh` CLI")
    ap.add_argument("--max-chars", type=int, default=150_000, help="Maximum compact JSON character budget per profile (default: 150000)")
    args = ap.parse_args()

    by_id: dict[str, dict] = {}
    by_handle: dict[str, dict] = {}
    if args.raw_jsonl:
        by_id, by_handle = load_raw_index(args.raw_jsonl)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest_rows: list[dict[str, Any]] = []
    seen_logins: set[str] = set()

    with args.filtered_csv.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            raw_handle = (row.get("screenName") or row.get("login") or "").strip().lstrip("@")
            uid = str(row.get("id") or "").strip()
            login = raw_handle or uid
            if not login:
                continue
            login_key = login.lower()
            if login_key in seen_logins:
                continue
            seen_logins.add(login_key)

            raw = by_id.get(uid) or by_handle.get(raw_handle.lower()) or {}
            name = (raw.get("name") or row.get("name") or "").strip()
            bio = (raw.get("bio") or row.get("bio") or "").strip()
            location = (raw.get("location") if raw.get("location") is not None else row.get("location") or "").strip()
            url = (raw.get("url") or row.get("url") or "").strip()
            followers = to_int(raw.get("followers", row.get("followers")))
            following = to_int(raw.get("following", row.get("following")))
            tweets = to_int(raw.get("tweets", row.get("tweets")))
            likes = raw.get("likes")
            verified = raw.get("verified") if "verified" in raw else to_bool(row.get("verified"))
            created_at = (raw.get("createdAt") or "").strip()

            sources = ["x_profile"]
            x_block: dict[str, Any] = {
                "id": uid or raw.get("id"),
                "handle": raw_handle or login,
                "name": name,
                "bio": bio,
                "location": location,
                "url": url,
                "followers": followers,
                "following": following,
                "tweets": tweets,
                "likes": to_int(likes) if likes not in (None, "") else None,
                "verified": verified,
                "created_at": created_at,
            }

            if args.fetch_tweets > 0 and raw_handle:
                posts = fetch_tweets(raw_handle, args.fetch_tweets)
                if posts is not None:
                    x_block["posts"] = posts
                    sources.append("x_posts")

            profile_url = f"https://x.com/{raw_handle}" if raw_handle else ""
            record: dict[str, Any] = {
                "login": login,
                "profile_url": profile_url,
                "sources": sources,
                "x": x_block,
                "filter_context": {
                    "match": (row.get("match") or "").strip(),
                    "score": to_float(row.get("score")),
                    "hits": (row.get("hits") or "").strip(),
                },
            }

            if args.fetch_github:
                gh_user = extract_github_username(url, bio)
                if gh_user:
                    gh_data = fetch_github_profile(gh_user)
                    if gh_data:
                        record["github"] = gh_data
                        sources.append("github")

            record = trim_record(clean(record), args.max_chars)
            out_file = args.out_dir / f"{login}.json"
            out_file.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            manifest_rows.append({
                "login": login,
                "profile_url": profile_url,
                "name": name,
                "location": location,
                "followers": followers,
                "match": (row.get("match") or "").strip(),
                "score": (row.get("score") or "").strip(),
            })

    manifest_path = args.out_dir / "manifest.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(manifest_rows)

    print(f"prepared {len(manifest_rows)} profiles -> {args.out_dir} (manifest: {manifest_path})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
