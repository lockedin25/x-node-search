#!/usr/bin/env python3
"""Resumable pull of any account's public following list.

Uses the twitter-cli internals (cookie auth already configured by `twitter status`).
Checkpoints a cursor after every page so a crash or rate limit resumes rather than
restarting from the top.

Usage:
    python pull_following.py <handle> <out.jsonl> [--delay 2.5] [--max-pages 0]

Output: one JSON object per line with the fields below, plus <out>.state holding
the cursor.
"""
from __future__ import annotations

import argparse
import inspect
import json
import os
import random
import sys
import time

try:
    from twitter_cli.auth import get_cookies
    from twitter_cli.client import FEATURES, TwitterClient, _deep_get
    from twitter_cli.parser import parse_user_result
except ImportError as exc:
    sys.stderr.write(
        "error: twitter-cli is not importable in this Python environment.\n"
        "Install it with `pipx install twitter-cli` or `uv tool install twitter-cli`,\n"
        "or run via scripts/run_pull.sh which auto-detects the twitter-cli virtualenv.\n"
        f"({exc})\n"
    )
    sys.exit(1)

FIELDS = ("id", "screenName", "name", "bio", "location", "url",
          "followers", "following", "tweets", "likes", "verified", "createdAt")


def build_client(delay: float) -> TwitterClient:
    """Construct a TwitterClient using configured cookies across twitter-cli versions."""
    cookies = get_cookies()
    kwargs: dict[str, object] = {}
    if "cookie_string" in inspect.signature(TwitterClient.__init__).parameters:
        kwargs["cookie_string"] = cookies.get("cookie_string")
    return TwitterClient(
        cookies["auth_token"],
        cookies["ct0"],
        {
            "requestDelay": delay,
            "maxRetries": 3,
            "retryBaseDelay": 8.0,
            "maxCount": 500,
        },
        **kwargs,
    )


def load_seen(path: str) -> set[str]:
    """Load already-captured account IDs from an existing JSONL file."""
    seen: set[str] = set()
    if not os.path.exists(path):
        return seen
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                seen.add(json.loads(line)["id"])
            except Exception:
                continue
    return seen


def save_state(state_path: str, cursor: str) -> None:
    """Persist pagination cursor atomically so crashes do not corrupt state."""
    tmp_path = state_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump({"cursor": cursor}, fh)
    os.replace(tmp_path, state_path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("handle")
    ap.add_argument("out")
    ap.add_argument("--delay", type=float, default=float(os.environ.get("PULL_DELAY", "2.5")))
    ap.add_argument("--max-pages", type=int, default=0, help="0 means until the list ends")
    ap.add_argument("--max-rate-limit-sleeps", type=int, default=12)
    args = ap.parse_args()

    handle = args.handle.strip().lstrip("@")
    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    state_path = args.out + ".state"
    client = build_client(args.delay)

    user = client.fetch_user(handle)
    total_following = user.following_count
    print(f"target=@{user.screen_name} id={user.id} following={total_following}", flush=True)

    cursor = None
    if os.path.exists(state_path):
        try:
            with open(state_path, encoding="utf-8") as fh:
                cursor = json.load(fh).get("cursor")
        except Exception:
            cursor = None

    seen = load_seen(args.out)
    print(f"resume: {len(seen)} already captured, cursor={'yes' if cursor else 'no'}", flush=True)

    with open(args.out, "a", encoding="utf-8"):
        pass

    pages = 0
    stalled = 0
    added_total = 0
    t0 = time.time()

    try:
        while True:
            variables = {"userId": user.id, "count": 40, "includePromotedContent": False}
            if cursor:
                variables["cursor"] = cursor

            data = None
            for attempt in range(args.max_rate_limit_sleeps):
                try:
                    data = client._graphql_get("Following", variables, FEATURES)
                    break
                except Exception as exc:  # noqa: BLE001
                    msg = str(exc)
                    if "429" in msg or "rate limit" in msg.lower():
                        backoff = min(60 * (attempt + 1), 300)
                        print(f"429 on page {pages + 1}, sleeping {backoff}s "
                              f"({attempt + 1}/{args.max_rate_limit_sleeps})", flush=True)
                        time.sleep(backoff)
                        continue
                    raise
            if data is None:
                print("giving up on this page after repeated 429s; rerun to resume", flush=True)
                return 2

            instructions = _deep_get(
                data, "data", "user", "result", "timeline", "timeline", "instructions"
            ) or []

            new_users = []
            next_cursor = None
            for instruction in instructions:
                for entry in instruction.get("entries", []):
                    content = entry.get("content", {})
                    etype = content.get("entryType", "")
                    if etype == "TimelineTimelineItem":
                        result = _deep_get(content, "itemContent", "user_results", "result")
                        if result:
                            parsed = parse_user_result(result)
                            if parsed:
                                new_users.append(parsed)
                    elif etype == "TimelineTimelineCursor":
                        if content.get("cursorType") == "Bottom":
                            next_cursor = content.get("value")

            added = 0
            with open(args.out, "a", encoding="utf-8") as fh:
                for u in new_users:
                    if u.id in seen:
                        continue
                    seen.add(u.id)
                    added += 1
                    fh.write(json.dumps({
                        "id": u.id,
                        "screenName": u.screen_name,
                        "name": u.name,
                        "bio": u.bio,
                        "location": u.location,
                        "url": u.url,
                        "followers": u.followers_count,
                        "following": u.following_count,
                        "tweets": u.tweets_count,
                        "likes": u.likes_count,
                        "verified": u.verified,
                        "createdAt": u.created_at,
                    }, ensure_ascii=False) + "\n")
                fh.flush()

            pages += 1
            added_total += added
            if next_cursor:
                save_state(state_path, next_cursor)

            stalled = stalled + 1 if added == 0 else 0

            if pages % 10 == 0:
                elapsed = time.time() - t0
                print(f"pages={pages} users={len(seen)} added={added_total} "
                      f"{elapsed:.0f}s", flush=True)

            if not next_cursor or next_cursor == cursor:
                print("reached end of list", flush=True)
                break
            if stalled >= 5:
                print("5 pages with no new users; list likely churned. stopping.", flush=True)
                break
            if args.max_pages and pages >= args.max_pages:
                print(f"hit --max-pages {args.max_pages}", flush=True)
                break

            cursor = next_cursor
            time.sleep(args.delay * random.uniform(0.7, 1.5))
    except KeyboardInterrupt:
        print(f"\ninterrupted: captured {len(seen)} users; rerun the same command to resume", flush=True)
        return 130

    print(f"DONE users={len(seen)} pages={pages} elapsed={time.time() - t0:.0f}s "
          f"coverage={len(seen)}/{total_following}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
