#!/usr/bin/env python3
"""Clone candidate repos into a quarantine folder, discover skills, scan each.

Nothing from the cloned repo is ever executed: git runs with hooks disabled,
no submodules, no LFS smudge, shallow depth 1.

Usage:
  python3 -I fetch_and_scan.py --candidates cand.json --quarantine DIR --out scan.json
  python3 -I fetch_and_scan.py --repo owner/name --quarantine DIR --out scan.json
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from security_scan import scan  # noqa: E402

MAX_SKILLS_PER_REPO = 40


def safe_clone(full_name, dest):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    cmd = ["git", "-c", "core.hooksPath=/dev/null", "-c", "protocol.file.allow=never",
           "-c", "core.symlinks=false", "clone", "--depth", "1", "--no-recurse-submodules",
           "--quiet", f"https://github.com/{full_name}.git", dest]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:300])
    sha = subprocess.run(["git", "-C", dest, "rev-parse", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
    return sha


def find_skill_dirs(repo_dir):
    out = []
    for dirpath, dirnames, filenames in os.walk(repo_dir):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules")]
        if "SKILL.md" in filenames:
            out.append(dirpath)
            dirnames[:] = []  # a skill's subfolders belong to it
    return out[:MAX_SKILLS_PER_REPO]


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--candidates", help="output of search_skills.py")
    g.add_argument("--repo", action="append", help="owner/name (repeatable)")
    ap.add_argument("--pick", nargs="*", help="only these owner/name from candidates")
    ap.add_argument("--quarantine", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    repos = []
    if a.candidates:
        with open(a.candidates, encoding="utf-8") as f:
            c = json.load(f)
        repos = c.get("top", []) + c.get("new", [])
        if a.pick:
            wanted = {p.lower() for p in a.pick}
            repos = [r for r in repos if r["full_name"].lower() in wanted]
    else:
        repos = [{"full_name": r} for r in a.repo]

    os.makedirs(a.quarantine, exist_ok=True)
    results = []
    for r in repos:
        name = r["full_name"]
        dest = os.path.join(a.quarantine, name.replace("/", "__"))
        entry = {"repo": name, "repo_meta": r, "skills": [], "error": None}
        try:
            if os.path.isdir(dest):
                entry["commit"] = subprocess.run(["git", "-C", dest, "rev-parse", "HEAD"],
                                                 capture_output=True, text=True).stdout.strip()
            else:
                entry["commit"] = safe_clone(name, dest)
            dirs = find_skill_dirs(dest)
            if not dirs:
                entry["error"] = "no SKILL.md found"
            for d in dirs:
                res = scan(d)
                res["repo_path"] = os.path.relpath(d, dest)
                entry["skills"].append(res)
        except Exception as e:
            entry["error"] = str(e)
        n = len(entry["skills"])
        v = {k: sum(s["verdict"] == k for s in entry["skills"]) for k in ("SAFE", "WARN", "BLOCK")}
        print(f"{name}: {n} skills {v} {entry['error'] or ''}", file=sys.stderr)
        results.append(entry)

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
