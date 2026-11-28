#!/usr/bin/env python3
"""Search GitHub for Claude/Agent skill repositories (top-rated and newest).

Uses the public GitHub REST search API. Set GITHUB_TOKEN to raise rate limits.
Output: JSON list of candidate repositories on stdout (or --out file).
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = "https://api.github.com/search/repositories"

# Queries that find skill collections. Each is combined with sort/date filters.
BASE_QUERIES = [
    "topic:claude-skills",
    "topic:agent-skills",
    "topic:claude-code-skills",
    "topic:anthropic-skills",
    '"SKILL.md" claude in:readme',
    '"claude skills" in:name,description',
]


def gh_search(query, sort="stars", per_page=30):
    params = urllib.parse.urlencode(
        {"q": query, "sort": sort, "order": "desc", "per_page": per_page}
    )
    req = urllib.request.Request(f"{API}?{params}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "safe-skill-scout")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r).get("items", [])
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):  # rate limited
                wait = 15 * (attempt + 1)
                print(f"[rate-limit] waiting {wait}s for: {query}", file=sys.stderr)
                time.sleep(wait)
                continue
            print(f"[error {e.code}] {query}", file=sys.stderr)
            return []
        except Exception as e:  # network
            print(f"[error] {query}: {e}", file=sys.stderr)
            time.sleep(3)
    return []


def slim(item, source):
    return {
        "full_name": item["full_name"],
        "url": item["html_url"],
        "clone_url": item["clone_url"],
        "description": (item.get("description") or "")[:300],
        "stars": item.get("stargazers_count", 0),
        "forks": item.get("forks_count", 0),
        "open_issues": item.get("open_issues_count", 0),
        "license": (item.get("license") or {}).get("spdx_id"),
        "created_at": item.get("created_at"),
        "pushed_at": item.get("pushed_at"),
        "archived": item.get("archived", False),
        "default_branch": item.get("default_branch"),
        "topics": item.get("topics", []),
        "found_by": [source],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["top", "new", "both"], default="both")
    ap.add_argument("--days", type=int, default=30, help="window for 'new' repos")
    ap.add_argument("--min-stars", type=int, default=20)
    ap.add_argument("--min-stars-new", type=int, default=5)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--extra-query", action="append", default=[])
    ap.add_argument("--out")
    a = ap.parse_args()

    since = (dt.date.today() - dt.timedelta(days=a.days)).isoformat()
    queries = BASE_QUERIES + a.extra_query
    found = {}

    def add(items, tag):
        for it in items:
            if it.get("archived") or it.get("fork"):
                continue
            key = it["full_name"].lower()
            if key in found:
                if tag not in found[key]["found_by"]:
                    found[key]["found_by"].append(tag)
            else:
                found[key] = slim(it, tag)

    for q in queries:
        if a.mode in ("top", "both"):
            add(gh_search(f"{q} stars:>={a.min_stars}"), "top")
        if a.mode in ("new", "both"):
            add(gh_search(f"{q} created:>={since} stars:>={a.min_stars_new}"), "new")
        time.sleep(2 if os.environ.get("GITHUB_TOKEN") else 6)

    repos = sorted(found.values(), key=lambda r: r["stars"], reverse=True)
    top = [r for r in repos if "top" in r["found_by"]][: a.limit]
    new = [r for r in repos if "new" in r["found_by"] and r not in top][: a.limit]
    result = {
        "searched_at": dt.datetime.now().isoformat(timespec="seconds"),
        "queries": queries,
        "new_since": since,
        "top": top,
        "new": new,
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {len(top)} top + {len(new)} new candidates -> {a.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
