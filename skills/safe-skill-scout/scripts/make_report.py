#!/usr/bin/env python3
"""Build the Arabic Markdown report from scan + install results.

Usage: python3 -I make_report.py --scan scan.json --installs installs.json \
          [--candidates cand.json] [--reviews reviews.json] --out report.md

reviews.json (optional) holds Claude's manual review notes:
  {"owner/name::skills/foo": {"summary_ar": "...", "concerns_ar": "..."}}
"""
import argparse
import datetime as dt
import json
import os

V_AR = {"SAFE": "✅ آمنة", "WARN": "⚠️ تحذير", "BLOCK": "⛔ محظورة"}
S_AR = {"critical": "حرج", "high": "عالٍ", "medium": "متوسط", "low": "منخفض"}
ST_AR = {"installed": "✅ تم التثبيت", "refused": "⛔ رُفض", "skipped": "⏭️ تم التخطي"}


def load(p, default):
    if p and os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", required=True)
    ap.add_argument("--installs")
    ap.add_argument("--candidates")
    ap.add_argument("--reviews")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    scan = load(a.scan, [])
    installs = load(a.installs, [])
    cand = load(a.candidates, {})
    reviews = load(a.reviews, {})
    stars_by = {r["full_name"].lower(): r["stars"] for r in cand.get("top", []) + cand.get("new", [])}
    inst_by = {(i["repo"].lower(), i["skill_path"]): i for i in installs}

    all_sk = [(e, s) for e in scan for s in e["skills"]]
    n_ok = sum(i["status"] == "installed" for i in installs)
    cnt = {k: sum(s["verdict"] == k for _, s in all_sk) for k in V_AR}

    L = []
    L.append("# تقرير كشّاف المهارات الآمنة (Safe Skill Scout)\n")
    L.append(f"**تاريخ التقرير:** {dt.datetime.now():%Y-%m-%d %H:%M}\n")
    L.append("## الملخص\n")
    L.append("| البند | العدد |\n|---|---|")
    L.append(f"| المستودعات المرشحة | {len(cand.get('top', [])) + len(cand.get('new', [])) or len(scan)} |")
    L.append(f"| المستودعات التي تم فحصها | {len(scan)} |")
    L.append(f"| المهارات المكتشفة | {len(all_sk)} |")
    L.append(f"| آمنة / تحذير / محظورة | {cnt['SAFE']} / {cnt['WARN']} / {cnt['BLOCK']} |")
    L.append(f"| **المهارات المثبتة** | **{n_ok}** |\n")

    inst = [i for i in installs if i["status"] == "installed"]
    L.append("## المهارات التي تم تثبيتها\n")
    if inst:
        L.append("| المهارة | المستودع | ⭐ | الحكم | درجة الخطورة | المسار |\n|---|---|---|---|---|---|")
        for i in inst:
            e = next((x for x in scan if x["repo"].lower() == i["repo"].lower()), {})
            stars = e.get("repo_meta", {}).get("stars") or stars_by.get(i["repo"].lower(), "—")
            L.append(f"| `{i['skill']}` | [{i['repo']}](https://github.com/{i['repo']}) | {stars} | "
                     f"{V_AR[i['verdict']]} | {i['risk_score']} | `{i['target']}` |")
        L.append("")
        for i in inst:
            e = next((x for x in scan if x["repo"].lower() == i["repo"].lower()), {})
            s = next((x for x in e.get("skills", []) if x["repo_path"] == i["skill_path"]), {})
            rv = reviews.get(f"{i['repo']}::{i['skill_path']}", {})
            L.append(f"### `{i['skill']}`")
            L.append(f"- **الوصف:** {rv.get('summary_ar') or s.get('description') or '—'}")
            L.append(f"- **الإصدار (commit):** `{(i.get('commit') or '')[:10]}`")
            if rv.get("concerns_ar"):
                L.append(f"- **ملاحظات المراجعة:** {rv['concerns_ar']}")
            L.append("")
    else:
        L.append("لم يتم تثبيت أي مهارة في هذه الجولة.\n")

    L.append("## المهارات المرفوضة أو المتخطاة\n")
    other = [i for i in installs if i["status"] != "installed"]
    blocked_not_tried = [(e, s) for e, s in all_sk if s["verdict"] == "BLOCK"
                         and (e["repo"].lower(), s["repo_path"]) not in inst_by]
    if other or blocked_not_tried:
        L.append("| المهارة | المستودع | الحالة | السبب |\n|---|---|---|---|")
        for i in other:
            L.append(f"| `{i['skill']}` | {i['repo']} | {ST_AR[i['status']]} | {i['reason_ar']} |")
        for e, s in blocked_not_tried:
            top = sorted(s["findings"], key=lambda f: -["low", "medium", "high", "critical"].index(f["severity"]))[:1]
            why = top[0]["description_ar"] if top else ""
            L.append(f"| `{s['skill_name']}` | {e['repo']} | ⛔ محظورة | {why} |")
        L.append("")
    else:
        L.append("لا يوجد.\n")

    L.append("## تفاصيل الفحص الأمني\n")
    any_f = False
    for e, s in all_sk:
        fs = [f for f in s["findings"] if f["severity"] != "low"]
        if not fs:
            continue
        any_f = True
        L.append(f"<details><summary><b>{s['skill_name']}</b> — {e['repo']} — {V_AR[s['verdict']]} (درجة {s['risk_score']})</summary>\n")
        L.append("| الخطورة | المشكلة | الملف | السطر |\n|---|---|---|---|")
        for f in fs:
            L.append(f"| {S_AR[f['severity']]} | {f['description_ar']} | `{f['file']}` | {f['line'] or '—'} |")
        L.append("\n</details>\n")
    if not any_f:
        L.append("لم تُرصد مشكلات بمستوى متوسط أو أعلى.\n")

    errs = [e for e in scan if e.get("error")]
    if errs:
        L.append("## مستودعات تعذّر فحصها\n")
        for e in errs:
            L.append(f"- {e['repo']}: {e['error']}")
        L.append("")

    L.append("## منهجية الفحص\n")
    L.append("- تنزيل كل مستودع إلى مجلد عزل (quarantine) دون تشغيل أي ملف منه، مع تعطيل git hooks والوحدات الفرعية.")
    L.append("- فحص ثابت لكل ملف: تنفيذ أوامر من الإنترنت، أبواب خلفية، كود مُشفّر، الوصول للمفاتيح، تسريب البيانات، العبث بإعدادات Claude، أحرف يونيكود مخفية، ملفات تنفيذية.")
    L.append("- فحص ملف SKILL.md ضد حقن الأوامر (Prompt Injection) بالعربية والإنجليزية.")
    L.append("- مراجعة يدوية من Claude لمحتوى كل مهارة قبل تثبيتها.")
    L.append("- التحقق من البصمة (SHA-256) قبل التثبيت للتأكد أن المحتوى لم يتغير بعد الفحص.\n")
    L.append("> ⚠️ **تنبيه:** الفحص الثابت يقلل المخاطر لكنه لا يضمن الأمان بنسبة 100%. "
             "راجع المهارات ذات الحكم «تحذير» بنفسك، وأزل أي مهارة لا تحتاجها.\n")

    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
