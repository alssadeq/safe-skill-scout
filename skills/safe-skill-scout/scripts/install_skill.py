#!/usr/bin/env python3
"""Install a scanned skill from quarantine into a skills directory.

Refuses BLOCK verdicts always. Refuses WARN unless --accept-warn.
Re-scans right before copying and verifies the content hash still matches
what was reviewed. Copies regular files only (no symlinks, no .git).

Usage:
  python3 -I install_skill.py --scan scan.json --repo owner/name --skill-path skills/foo \
      [--dest ~/.claude/skills] [--accept-warn] [--force]
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from security_scan import scan  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--skill-path", required=True, help="repo_path from scan.json")
    ap.add_argument("--dest", default=os.path.expanduser("~/.claude/skills"))
    ap.add_argument("--accept-warn", action="store_true")
    ap.add_argument("--force", action="store_true", help="overwrite existing skill")
    ap.add_argument("--log", default=None, help="install log json (append)")
    a = ap.parse_args()

    with open(a.scan, encoding="utf-8") as f:
        data = json.load(f)
    entry = next((e for e in data if e["repo"].lower() == a.repo.lower()), None)
    if not entry:
        sys.exit("repo not in scan results")
    sk = next((s for s in entry["skills"] if s["repo_path"] == a.skill_path), None)
    if not sk:
        sys.exit("skill path not in scan results")

    fresh = scan(sk["path"])
    status, reason = "installed", ""
    if fresh["content_sha256"] != sk["content_sha256"]:
        status, reason = "refused", "المحتوى تغيّر بعد الفحص"
    elif fresh["verdict"] == "BLOCK":
        status, reason = "refused", "الحكم الأمني: حظر (BLOCK)"
    elif fresh["verdict"] == "WARN" and not a.accept_warn:
        status, reason = "refused", "الحكم الأمني: تحذير (WARN) ولم تتم الموافقة"

    name = re.sub(r"[^a-zA-Z0-9._-]", "-", fresh["skill_name"] or os.path.basename(sk["path"]))[:64]
    target = os.path.join(os.path.expanduser(a.dest), name)
    if status == "installed" and os.path.exists(target) and not a.force:
        status, reason = "skipped", "مهارة بنفس الاسم مثبتة مسبقاً"

    if status == "installed":
        tmp = target + ".installing"
        shutil.rmtree(tmp, ignore_errors=True)
        for dirpath, dirnames, filenames in os.walk(sk["path"], followlinks=False):
            dirnames[:] = [d for d in dirnames if d != ".git" and not os.path.islink(os.path.join(dirpath, d))]
            rel = os.path.relpath(dirpath, sk["path"])
            os.makedirs(os.path.join(tmp, rel), exist_ok=True)
            for fn in filenames:
                src = os.path.join(dirpath, fn)
                if os.path.islink(src) or not os.path.isfile(src):
                    continue
                dst = os.path.join(tmp, rel, fn)
                shutil.copyfile(src, dst)  # no permission bits -> nothing becomes executable
        with open(os.path.join(tmp, ".skill-source.json"), "w", encoding="utf-8") as f:
            json.dump({"repo": a.repo, "commit": entry.get("commit"), "path": a.skill_path,
                       "content_sha256": fresh["content_sha256"], "verdict": fresh["verdict"],
                       "installed_at": dt.datetime.now().isoformat(timespec="seconds")},
                      f, ensure_ascii=False, indent=2)
        if os.path.exists(target):
            shutil.rmtree(target)
        os.replace(tmp, target)

    rec = {"repo": a.repo, "skill": name, "skill_path": a.skill_path, "target": target,
           "status": status, "reason_ar": reason, "verdict": fresh["verdict"],
           "risk_score": fresh["risk_score"], "commit": entry.get("commit")}
    if a.log:
        log = []
        if os.path.exists(a.log):
            with open(a.log, encoding="utf-8") as f:
                log = json.load(f)
        log.append(rec)
        with open(a.log, "w", encoding="utf-8") as f:
            json.dump(log, f, ensure_ascii=False, indent=2)
    print(json.dumps(rec, ensure_ascii=False))
    sys.exit(0 if status == "installed" else 3)


if __name__ == "__main__":
    main()
