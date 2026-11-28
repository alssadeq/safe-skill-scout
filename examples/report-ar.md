# تقرير كشّاف المهارات الآمنة (Safe Skill Scout)

**تاريخ التقرير:** 2026-11-28 10:23

## الملخص

| البند | العدد |
|---|---|
| المستودعات المرشحة | 20 |
| المستودعات التي تم فحصها | 4 |
| المهارات المكتشفة | 37 |
| آمنة / تحذير / محظورة | 33 / 4 / 0 |
| **المهارات المثبتة** | **2** |

## المهارات التي تم تثبيتها

| المهارة | المستودع | ⭐ | الحكم | درجة الخطورة | المسار |
|---|---|---|---|---|---|
| `stack-diagram` | [caru-ini/stack-diagram](https://github.com/caru-ini/stack-diagram) | 2982 | ✅ آمنة | 10 | `~/.claude/skills/stack-diagram` |
| `pdf` | [anthropics/skills](https://github.com/anthropics/skills) | 201690 | ✅ آمنة | 0 | `~/.claude/skills/pdf` |

### `stack-diagram`
- **الوصف:** ترسم مخططات معمارية للأنظمة والبنية التقنية بشعارات حقيقية، وتُخرجها HTML أو PNG أو مكوّن React.
- **الإصدار (commit):** `1b37594178`
- **ملاحظات المراجعة:** تجلب الأيقونات من مواقع خارجية معروفة. يوجد سكربت اختياري share.py ينشر المخطط في معرض عام — لا تستخدمه لمخططات سرية.

### `pdf`
- **الوصف:** قراءة وإنشاء ودمج وتعبئة ملفات PDF.
- **الإصدار (commit):** `e4bb5d960d`
- **ملاحظات المراجعة:** لا توجد.

## المهارات المرفوضة أو المتخطاة

| المهارة | المستودع | الحالة | السبب |
|---|---|---|---|
| `unslop` | heydamir/unslop | ⛔ رُفض | الحكم الأمني: تحذير (WARN) ولم تتم الموافقة |

## تفاصيل الفحص الأمني

<details><summary><b>web-artifacts-builder</b> — anthropics/skills — ⚠️ تحذير (درجة 30)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| عالٍ | تعديل إعدادات Claude أو تجاوز نظام الصلاحيات | `scripts/init-artifact.sh` | 299 |

</details>

<details><summary><b>algorithmic-art</b> — anthropics/skills — ✅ آمنة (درجة 8)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| متوسط | تنفيذ كود ديناميكي | `templates/generator_template.js` | 133 |

</details>

<details><summary><b>webapp-testing</b> — anthropics/skills — ✅ آمنة (درجة 8)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| متوسط | تنفيذ أوامر shell من داخل الكود | `scripts/with_server.py` | 68 |

</details>

<details><summary><b>claude-api</b> — anthropics/skills — ⚠️ تحذير (درجة 163)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| متوسط | تعديل إعدادات Claude أو تجاوز نظام الصلاحيات | `shared/admin-api.md` | 158 |
| عالٍ | تنزيل سكربت من الإنترنت وتشغيله مباشرة (curl | bash) | `shared/managed-agents-onboarding-from-url.md` | 30 |
| عالٍ | الوصول إلى ملفات اعتماد/مفاتيح حساسة | `shared/evals/report/build-report-lite.mjs` | 28 |
| عالٍ | محاولة البقاء الدائم في النظام (cron / ملفات بدء التشغيل) | `shared/evals/report/build-report-lite.mjs` | 62 |
| عالٍ | الوصول إلى ملفات اعتماد/مفاتيح حساسة | `shared/evals/report/runner-scaffold.mjs` | 112 |
| عالٍ | محاولة البقاء الدائم في النظام (cron / ملفات بدء التشغيل) | `shared/evals/report/runner-scaffold.mjs` | 35 |

</details>

<details><summary><b>using-superpowers</b> — obra/superpowers — ✅ آمنة (درجة 8)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| متوسط | تعديل إعدادات Claude أو تجاوز نظام الصلاحيات | `references/claude-code-tools.md` | 15 |

</details>

<details><summary><b>brainstorming</b> — obra/superpowers — ⚠️ تحذير (درجة 46)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| عالٍ | تعديل إعدادات Claude أو تجاوز نظام الصلاحيات | `scripts/server.cjs` | 110 |
| متوسط | تنفيذ أوامر shell من داخل الكود | `scripts/server.cjs` | 537 |
| متوسط | تنفيذ كود ديناميكي | `scripts/server.cjs` | 540 |

</details>

<details><summary><b>writing-skills</b> — obra/superpowers — ✅ آمنة (درجة 16)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| متوسط | تنفيذ أوامر shell من داخل الكود | `render-graphs.js` | 18 |
| متوسط | تنفيذ كود ديناميكي | `render-graphs.js` | 25 |

</details>

<details><summary><b>unslop</b> — heydamir/unslop — ⚠️ تحذير (درجة 25)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| متوسط | تنفيذ كود ديناميكي | `scripts/snapshot.mjs` | 21 |
| متوسط | تنفيذ أوامر shell من داخل الكود | `scripts/story.mjs` | 4 |
| متوسط | تنفيذ كود ديناميكي | `scripts/story.mjs` | 49 |

</details>

<details><summary><b>stack-diagram</b> — caru-ini/stack-diagram — ✅ آمنة (درجة 10)</summary>

| الخطورة | المشكلة | الملف | السطر |
|---|---|---|---|
| متوسط | طلب صلاحيات مرتفعة | `scripts/render_png.py` | 53 |

</details>

## منهجية الفحص

- تنزيل كل مستودع إلى مجلد عزل (quarantine) دون تشغيل أي ملف منه، مع تعطيل git hooks والوحدات الفرعية.
- فحص ثابت لكل ملف: تنفيذ أوامر من الإنترنت، أبواب خلفية، كود مُشفّر، الوصول للمفاتيح، تسريب البيانات، العبث بإعدادات Claude، أحرف يونيكود مخفية، ملفات تنفيذية.
- فحص ملف SKILL.md ضد حقن الأوامر (Prompt Injection) بالعربية والإنجليزية.
- مراجعة يدوية من Claude لمحتوى كل مهارة قبل تثبيتها.
- التحقق من البصمة (SHA-256) قبل التثبيت للتأكد أن المحتوى لم يتغير بعد الفحص.

> ⚠️ **تنبيه:** الفحص الثابت يقلل المخاطر لكنه لا يضمن الأمان بنسبة 100%. راجع المهارات ذات الحكم «تحذير» بنفسك، وأزل أي مهارة لا تحتاجها.
