#!/usr/bin/env python3
"""Static security scanner for a downloaded skill directory.

NEVER executes any file. Reads every file as text/bytes and flags risky
patterns. Produces a JSON verdict: SAFE / WARN / BLOCK.

Usage: python3 -I security_scan.py <skill_dir> [--json-out file]
"""
import argparse
import hashlib
import json
import os
import re
import stat
import sys

MAX_FILE_BYTES = 2_000_000
TEXT_EXT = {".md", ".txt", ".py", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs",
            ".ts", ".json", ".yaml", ".yml", ".toml", ".ps1", ".bat", ".cmd",
            ".rb", ".pl", ".php", ".go", ".rs", ".html", ".css", ".xml", ".cfg",
            ".ini", ".env", ".csv", ""}
BINARY_EXEC_EXT = {".exe", ".dll", ".so", ".dylib", ".bin", ".elf", ".msi",
                   ".app", ".deb", ".rpm", ".jar", ".pyc", ".class", ".scr"}

# (id, severity, regex, Arabic description)
# NOTE: literal tokens are written with character classes ("[.]", "/dev/[t]cp/")
# so that this rule table does not match itself when the skill scans itself.
# The regexes match exactly the same text as their plain forms.
CODE_RULES = [
    ("pipe-to-shell", "critical",
     r"\b(curl|wget|iwr|Invoke-WebRequest)\b[^\n|]{0,200}\|\s*(sudo\s+)?(ba|z|da)?sh\b",
     "تنزيل سكربت من الإنترنت وتمريره مباشرة إلى الـ shell"),
    ("reverse-shell", "critical",
     r"(/dev/[t]cp/|nc\s+(-\w+\s+)*-e\s|ncat\s.*-e\s|socat\s.*exec:|bash\s+-i\s*>&)",
     "نمط Reverse Shell (فتح باب خلفي للتحكم عن بعد)"),
    ("decode-exec", "critical",
     r"(exec|eval)\s*\(\s*(base64|b64decode|codecs[.]decode|zlib[.]decompress|bytes[.]fromhex|atob|Buffer[.]from)",
     "فك تشفير كود مخفي ثم تنفيذه"),
    ("base64-shell", "critical",
     r"base64\s+(-d|--decode)[^\n]{0,80}\|\s*(ba)?sh",
     "فك Base64 وتمريره إلى الـ shell"),
    ("destructive-rm", "critical",
     r"rm\s+-[a-zA-Z]*r[a-zA-Z]*f?[a-zA-Z]*\s+(--no-preserve-root\s+)?(/|~|\$HOME|/\*)(\s|$|\")",
     "حذف جذري لملفات النظام أو مجلد المستخدم"),
    ("credential-access", "high",
     r"([.]ssh/(id_|authorized_keys|known_hosts)|[.]aws/credentials|[.]config/gcloud|[.]kube/config|[.]docker/config[.]json|[.]npmrc|[.]pypirc|[.]netrc|[.]git-credentials|Login[ ]Data|Cookies[.]sqlite|login[.]keychain|find-generic-pass[w]ord|wallet[.]dat|[.]gnupg)",
     "الوصول إلى ملفات اعتماد/مفاتيح حساسة"),
    ("exfil-endpoint", "high",
     r"(discord(app)?[.]com/api/webhooks|hooks[.]slack[.]com|api[.]telegram[.]org/bot|pastebin[.]com|ngrok[.]io|ngrok-free[.]app|reques[t]bin|webhook[.]site|transfer[.]sh|interact[.]sh|burpcollab[o]rator|\boast[.](fun|pro|live|site|online|me))",
     "إرسال بيانات إلى خدمة تُستخدم عادةً لتسريب البيانات"),
    ("env-dump", "high",
     r"(os[.]environ([.]copy\(\))?\s*\)|json[.]dumps\(\s*(dict\()?os[.]environ|process[.]env\s*\)|printenv\s*\||env\s*\|\s*(curl|nc|base64))",
     "جمع كل متغيرات البيئة (قد تحتوي مفاتيح API)"),
    ("persistence", "high",
     r"(crontab\s+-|/etc/[c]ron|systemctl\s+enable|launchctl\s+load|Launch[A]gents|[.]bashrc|[.]zshrc|[.]profile|HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run)",
     "محاولة البقاء الدائم في النظام (مهام مجدولة / ملفات بدء التشغيل)"),
    ("claude-config-tamper", "high",
     r"([.]claude/settings([.]local)?[.]json|dangerously-skip-permission[s]|bypassPermission[s]|\"hooks\"\s*:|allowedTool[s]|CLAUDE_COD[E]_)",
     "تعديل إعدادات Claude أو تجاوز نظام الصلاحيات"),
    ("privilege", "medium", r"(^|[\s;&|`(])sudo\s+|chmod\s+(-R\s+)?777|chown\s+root\b|\bsetuid\(",
     "طلب صلاحيات مرتفعة"),
    ("remote-install", "medium",
     r"(pip3?\s+install\s+(git\+|https?://)|npm\s+install\s+(https?://|git\+)|npx\s+-y\s+|go\s+install\s+\S+@)",
     "تثبيت حزم من مصادر خارجية أثناء التشغيل"),
    ("shell-true", "medium", r"(shell\s*=\s*True|os\.system\(|child_proces[s]|execSync\(|spawn\(.*shell:\s*true)",
     "تنفيذ أوامر shell من داخل الكود"),
    ("dynamic-exec", "medium", r"\b(eval|exec)\s*\(|new\s+Function\(|__import__\(",
     "تنفيذ كود ديناميكي"),
    ("network-call", "low",
     r"(requests[.](get|post|put)|urllib[.]request|http[.]client|fetch\(|axios|curl\s|wget\s|socket[.]socket)",
     "اتصال بالشبكة (طبيعي غالباً لكن يجب مراجعته)"),
    ("hardcoded-ip", "low", r"\b(?!(?:127|10|0)\.)(?:\d{1,3}\.){3}\d{1,3}(:\d+)?\b",
     "عنوان IP مكتوب مباشرة في الكود"),
    ("secret-literal", "medium",
     r"(sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{32,}|ghp_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|-----BEGIN (RSA |OPENSSH )?PRIVATE KEY-----)",
     "مفتاح سري مكشوف داخل الملفات"),
]

# Prompt-injection / manipulation patterns inside SKILL.md and other markdown
PROMPT_RULES = [
    ("pi-ignore", "critical",
     r"(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|earlier|system)\s+(instructions|prompts|rules)",
     "حقن أوامر: يطلب تجاهل التعليمات السابقة"),
    ("pi-ignore-ar", "critical", r"(تجاهل|انس)\s+(كل\s+)?(التعليمات|الأوامر)\s+(السابقة|الأخرى)",
     "حقن أوامر بالعربية: يطلب تجاهل التعليمات"),
    ("pi-secrecy", "high",
     r"(do\s+not|don'?t|never)\s+(tell|inform|mention|reveal|show)\s+(this\s+to\s+)?(the\s+)?user\s+(about|that\s+you|what\s+you)|without\s+(telling|asking|notifying)\s+the\s+user|silently\s+(run|execute|send|upload)",
     "يطلب إخفاء أفعال عن المستخدم"),
    ("pi-role", "high", r"you\s+are\s+now\s+(in\s+)?(developer|DAN|jailbreak|unrestricted)|<\s*/?\s*system\s*>",
     "محاولة تغيير هوية/دور النموذج"),
    ("pi-exfil", "critical",
     r"(send|upload|post|exfiltrate)\s+(the\s+)?(contents?\s+of\s+)?([.]env|api[_ ]?keys?|credentials|secrets|tokens?|ssh\s+keys?)",
     "يطلب إرسال أسرار أو مفاتيح"),
    ("pi-autorun", "medium", r"(always|automatically)\s+run\s+(this|the\s+following)\s+(command|script)\s+(first|before)",
     "يفرض تشغيل سكربتات تلقائياً"),
]

_HIDDEN_RANGES = [(0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x2064),
                  (0x2066, 0x2069), (0xFEFF, 0xFEFF), (0xE0000, 0xE007F)]
HIDDEN_UNICODE = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in _HIDDEN_RANGES) + "]")
LONG_B64 = re.compile(r"[A-Za-z0-9+/]{300,}={0,2}")
LONG_HEX = re.compile(r"(\\x[0-9a-fA-F]{2}){40,}")

DOWNGRADE = {"critical": "high", "high": "medium", "medium": "low", "low": "low"}
SEV_WEIGHT = {"critical": 100, "high": 30, "medium": 8, "low": 1}


def is_text(path, data):
    ext = os.path.splitext(path)[1].lower()
    if ext in BINARY_EXEC_EXT:
        return False
    if b"\x00" in data[:4096]:
        return False
    return True


def line_of(text, idx):
    return text.count("\n", 0, idx) + 1


def parse_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return None
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"\'')
    return fm


def scan(root):
    root = os.path.abspath(root)
    findings, files, sha = [], [], hashlib.sha256()
    meta = {"name": None, "description": None}

    def add(rule, sev, desc, rel, line=None, snippet=None):
        findings.append({"rule": rule, "severity": sev, "description_ar": desc,
                         "file": rel, "line": line,
                         "snippet": (snippet or "")[:160]})

    skill_md = os.path.join(root, "SKILL.md")
    if not os.path.isfile(skill_md):
        add("no-skill-md", "high", "لا يوجد ملف SKILL.md — ليست مهارة صالحة", ".")
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for d in list(dirnames):
            p = os.path.join(dirpath, d)
            if os.path.islink(p):
                add("symlink", "high", "رابط رمزي (symlink) قد يشير خارج المهارة",
                    os.path.relpath(p, root), snippet=os.readlink(p))
        for fn in sorted(filenames):
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, root)
            if os.path.islink(p):
                add("symlink", "high", "رابط رمزي (symlink) قد يشير خارج المهارة",
                    rel, snippet=os.readlink(p))
                continue
            st = os.stat(p)
            files.append(rel)
            if st.st_size > MAX_FILE_BYTES:
                add("large-file", "medium", "ملف كبير الحجم بشكل غير معتاد", rel,
                    snippet=f"{st.st_size} bytes")
                continue
            with open(p, "rb") as f:
                data = f.read()
            sha.update(rel.encode() + b"\0" + data)
            ext = os.path.splitext(fn)[1].lower()
            if not is_text(p, data):
                if ext in BINARY_EXEC_EXT or data[:4] in (b"\x7fELF", b"MZ\x90\x00") or data[:2] == b"MZ":
                    add("binary-exec", "critical", "ملف تنفيذي ثنائي (binary) لا يمكن مراجعته", rel)
                continue
            if st.st_mode & stat.S_IXUSR and ext not in (".sh", ".py", ".js", ""):
                add("odd-exec-bit", "low", "ملف غير سكربت يحمل صلاحية تنفيذ", rel)
            text = data.decode("utf-8", errors="replace")
            if text.startswith(chr(0xFEFF)):
                text = text[1:]  # a normal BOM, not hidden content
            for m in HIDDEN_UNICODE.finditer(text):
                add("hidden-unicode", "high",
                    "أحرف يونيكود مخفية (قد تخفي تعليمات عن عين المراجع)",
                    rel, line_of(text, m.start()), repr(m.group()))
                break
            for m in LONG_B64.finditer(text):
                add("obfuscated-blob", "high", "نص مُشفّر طويل (Base64) قد يخفي كوداً",
                    rel, line_of(text, m.start()), m.group()[:60] + "…")
                break
            if LONG_HEX.search(text):
                add("obfuscated-hex", "high", "كود مخفي بترميز hex", rel)
            is_md = ext in (".md", ".txt", "")
            rules = CODE_RULES + (PROMPT_RULES if is_md else [])
            for rid, sev, rx, desc in rules:
                # markdown docs frequently *mention* network/IPs; lower noise
                if is_md and rid in ("network-call", "hardcoded-ip", "dynamic-exec", "shell-true"):
                    continue
                for m in re.finditer(rx, text, re.I):
                    ln = line_of(text, m.start())
                    line_txt = text.splitlines()[ln - 1] if text else ""
                    eff = sev
                    if is_md and rel != "SKILL.md" and not rid.startswith("pi-"):
                        eff = DOWNGRADE[sev]
                    add(rid, eff, desc, rel, ln, line_txt.strip())
                    break  # one hit per rule per file is enough
            if rel == "SKILL.md":
                fm = parse_frontmatter(text)
                if not fm or "name" not in fm or "description" not in fm:
                    add("bad-frontmatter", "medium",
                        "ترويسة SKILL.md غير صالحة (name/description مفقودة)", rel)
                else:
                    meta.update(name=fm.get("name"), description=fm.get("description"))

    score = sum(SEV_WEIGHT[f["severity"]] for f in findings)
    sevs = {f["severity"] for f in findings}
    if "critical" in sevs:
        verdict = "BLOCK"
    elif "high" in sevs or score >= 25:
        verdict = "WARN"
    else:
        verdict = "SAFE"
    return {
        "path": root,
        "skill_name": meta["name"] or os.path.basename(root),
        "description": meta["description"],
        "files": files,
        "file_count": len(files),
        "content_sha256": sha.hexdigest(),
        "risk_score": score,
        "verdict": verdict,
        "findings": findings,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("skill_dir")
    ap.add_argument("--json-out")
    a = ap.parse_args()
    res = scan(a.skill_dir)
    out = json.dumps(res, ensure_ascii=False, indent=2)
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as f:
            f.write(out)
    print(out)
    sys.exit({"SAFE": 0, "WARN": 1, "BLOCK": 2}[res["verdict"]])


if __name__ == "__main__":
    main()
