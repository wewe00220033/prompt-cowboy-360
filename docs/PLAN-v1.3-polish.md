# 🗺️ خطة الترقية الجراحية — `Prompt Cowboy 360° v1.3.0` (`v1.3-polish`)

وثيقة التخطيط المرجعية لإطلاق `v1.3.0` لمستودع `prompt-cowboy-360`، مبنية على الفحص المباشر للملفات على `main` عند الكوميت الأساس `efc2195ca737cfa8c06ec11e79ef7ab805bb6bda` (`v1.2.0` — `26` ملفاً متتبعاً قبل إضافة هذا الملف) وعلى عصارة التدقيق المستقل لـ **7 وكلاء مراجعين**.

> [!TIP]
> ✅ **تم التنفيذ والاعتماد في `v1.3.0`** — نُفذت جميع التاسكات (`T1 → T8`) على فرع `evolve/2026-12-01-v1.3-polish` مع تمرير كل بوابات `verify` واختبارات `unittest` (`12/12 OK`) دون لمس الملفات المحمية أو حذف سجل `README.md` التاريخي.

---

## 1) الثوابت والضوابط غير القابلة للكسر (`Non-Negotiable Invariants`)

- **سقف ملف المهارة النقي:** بقاء `skills/prompt-cowboy/SKILL.md` تحت سقف `<= 100` سطر إجمالاً (حاليّاً `92` سطراً / `76` غير فارغ) وبنفس حقول `agentskills` القياسية الثلاثة فقط (`name` و`license` و`description`)، مع عدم إضافة أي حقول امتدادية خاصة بمضيف واحد مثل `argument-hint` أو `disable-model-invocation`.
- **بوابات الحماية الإجبارية:**
  - `Zero-Price Policy`: ممنوع إدخال أو ذكر أي أسعار في الكتالوج أو المهارة أو التقارير.
  - `Zero-Secret & PII Gate`: ممنوع حفظ أي مفاتيح أو توكنات أو إيميلات في `memory/` أو `library/` أو المخرجات (`Redaction` إجباري في اللوج).
  - `Phase 2 Read-Only`: عدم إنشاء أي ملف كاش قرصي أثناء فحص المشاريع.
- **قاعدة `RTL-Safe`:** ممنوع استخدام جداول الماركداون العادية (`| col | col |`) في التعليمات أو التقارير؛ يُستخدم فقط البلوك النصي الثابت (`text`) أو القوائم النقطية المنظمة.
- **حماية الملفات التاريخية والمحظورة:**
  - عدم فتح أو لمس `.agents/memory/CHANGELOG_DECISIONS.md` أو `.agents/memory/00-EXAMPLES.md` أو `desktop.ini`.
  - الالتزام بعدم حذف أي سطر تاريخي من `README.md` (خصوصاً السطور `1-39` و`80` و`109`)؛ التعديل في `README.md` يقتصر على تصحيح الأوصاف الحية (`40`, `46`) وتوضيح `85` والإضافات الجديدة في **آخر** كل قسم دون تواريخ.

---

## 2) خلاصة تقييم الوكلاء المراجعين السبعة (`Audit Synthesis`)

```text
الترتيب | اسم الوكيل      | الدرجة  | الصيدات | الأمانة | الشمول | التفصيل | أبرز المساهمة الفريدة في هذه الخطة
#1      | مارينا رووووم   | 96 /100 | 33 / 35 | 25 / 25 | 20 / 20| 18 / 20 | صلاحية 100644 لـ cowboy.py + حقن أعطال verify + تلف SSL في awesomegeminiprompts + موت cc-sdd.com و ruler.dev + README:40
#2      | كوييين          | 95 /100 | 32 / 35 | 24 / 25 | 19 / 20| 20 / 20 | traceback دالة relative_to + فجوة PRICE_PATTERN/SECRET_PATTERN + مسح بيانات --copy بعد إعادة تثبيتين + القاعدة السادسة بـ frameworks-router + humanlayer
#3      | مارينا بريف اسد | 94 /100 | 31 / 35 | 25 / 25 | 19 / 20| 19 / 20 | وثائق Antigravity الرسمية لترحيل workflows->Skills + ربط حقول search مع verify + فحص MSYS [-L] + تصميم save الذري
#4      | شلبي            | 84 /100 | 26 / 35 | 25 / 25 | 18 / 20| 15 / 20 | ثغرة SSRF في cmd_check_links + تسلسل Redaction verify قبل save + تخطي pwsh في test_cowboy.py:156
#5      | استره براوزر    | 82 /100 | 34 / 35 | 25 / 25 | 12 / 20| 11 / 20 | إخفاء السر في مخرجات verify + ثغرة \u0040 في JSON + فقدان profile.local والقوالب الفرعية في -Copy + trap لـ mktemp
#6      | فلاش ميني ماكس  | 81 /100 | 28 / 35 | 25 / 25 | 15 / 20| 13 / 20 | تجاهل data/sources/_all_urls.txt في collect_price_scan_targets + fsync قبل os.replace + langchain-ai/deepagents
#7      | مارينا كرينيوم  | 67 /100 | 18 / 35 | 20 / 25 | 16 / 20| 13 / 20 | التقاط انتقال fastmcp إلى PrefectHQ وتأكيد rc=1
```

---

## 3) التاسكات الجراحية الثمانية بالترتيب التنفيذي (`T1 → T8`)

### 🔹 `T1` — تحصين المثبّتين عبر الأنظمة وبتّ التنفيذ (`[P0]`)
- **النطاق:** `scripts/install.sh` + `scripts/install.ps1` + صلاحية `scripts/cowboy.py` في Git.
- **التغييرات المحددة:**
  1. **إصلاح كود خروج Bash (`scripts/install.sh:229-231`):** استبدال قوائم `&&` الثلاث ببنى `if [ "$DO_..." -eq 1 ]; then run_for ...; fi` حتى تُعيد الأوضاع الافتراضية و`--antigravity` و`--opencode` و`--copy` و`--uninstall` كود `0` عند النجاح.
  2. **فحص المصدر وتنظيف المؤقت (`scripts/install.sh:7,154-200`):** التحقق مبكراً من `[ -f "$SKILL_SRC/SKILL.md" ]` مثل `install.ps1:28-30`، وإضافة `trap` لتنظيف `preserve_root="$(mktemp -d)"` تلقائياً عند أي انقطاع.
  3. **حفظ بيانات التخصيص والقوالب المتداخلة في وضع `Copy` (`scripts/install.sh:148-163,190-200` و`scripts/install.ps1:131-152,185-200`):**
     - حفظ `memory/user-profile.local.json` مع التحقق من `[ ! -L "$dst/memory/learned.json" ]` و`[ ! -L "$dst/memory/user-profile.local.json" ]` (ومقابلها `Test-IsReparsePoint` في PowerShell).
     - حفظ كل شجرة `library/user-templates/**` المتداخلة عبر `copy_real_tree_safe` / `Copy-RealTreeSafe` مع استبعاد `.gitkeep` واستبعاد أي ملف أو مجلد `symlink` / `ReparsePoint` فردي (`install.ps1:147` كان يقتصر على `-File` من غير تصفية `ReparsePoint`).
  4. **تحذير التحول `Copy -> Link` (`scripts/install.sh` و`scripts/install.ps1`):** لأن تقليم النسخ الاحتياطية يبقي نسختين فقط (`Keep = 2`)، أي انتقال إلى `Link` يركن بيانات `--copy` داخل `.backups/` وقد تُحذف نهائياً بعد إعادة تثبيتين؛ لذا عند اكتشاف بيانات محلية (`user-profile.local.json` أو قوالب مستخدم أو تعديل في `learned.json`) أثناء التحول إلى `Link` يطبع المثبّت تحذيراً صريحاً بمسار النسخة الاحتياطية في `.backups/`.
  5. **تكافؤ الخيارات وحارس نظام التشغيل وGit Bash MSYS:**
     - في `scripts/install.sh:175-177`: كشف بيئة `MINGW*/MSYS*/CYGWIN*` وفحص `[ -L "$dst/$base" ]` مباشرة بعد `ln -s` لتنبيه المستخدم (أو الإيقاف الواضح) إذا قام Git Bash بالنسخ الصامت بدل الرابط الرمزي وتوجيهه إلى `install.ps1`.
     - في `scripts/install.ps1:3-12,221-233`: إضافة مفتاح `[switch]$Antigravity` الصريح لتكافؤ `--antigravity` في Bash، وإضافة حارس نظام تشغيل واضح عند تشغيل `-Link` خارج Windows.
  6. **بتّ التنفيذ لـ `cowboy.py`:** ضبط `git update-index --chmod=+x scripts/cowboy.py` (`100644 -> 100755`) وإضافة `chmod +x "$dst/scripts/cowboy.py"` داخل `install.sh`.

### 🔹 `T2` — تحصين المحرك الأمني و`verify` و`SSRF` (`[P0/P1]` — إجبارياً قبل `save`)
- **النطاق:** `scripts/cowboy.py`.
- **التغييرات المحددة:**
  1. **دالة فحص وإخفاء أمنية موحدة (`Redaction` + فك JSON — `314-338`):**
     - استخراج محرك فحص مشترك يُرجع `(file_label, line_no, category)` فقط **دون طباعة نص السر أو الإيميل أو العبارة المضبوطة في مخرجات الفحص أو سجلات CI**.
     - فحص كل ملفات `.json` بعد تمريرها على `json.loads()` لاستخراج القيم النصية المفكوكة ومنع التهريب عبر ترميزات مثل `\u0040`.
  2. **إغلاق فجوة `data/sources/` (`135-181`):** استبدال القائمة الثابتة في `collect_price_scan_targets` (`153-160`) بمسح ديناميكي عبر `_walk_resolved_files(root / "data" / "sources")` (و`root / "docs"` إن وُجدت) مع استبعاد `gist_resolved` (`prompt-cowboy--5.md`), ليشمل الفحص السعري والأمني ملف `data/sources/_all_urls.txt` وأي ملف مستقبلي.
  3. **احتواء استثناء `.relative_to()` (`353,359,365`):** تغليف حساب المسار النسبي داخل `try / except ValueError` لتسجيل رسالة `[FAIL]` منسقة عند ارتباط `memory` أو `save_profile` أو `save_templates` أو `profile_local` خارج `root_resolved` بدل رمي traceback.
  4. **تطوير الأنماط (`27-46`):**
     - إضافة مفاتيح `AKIA[0-9A-Z]{16}` و`xox[baprs]-[A-Za-z0-9-]+` في `SECRET_PATTERN`.
     - ضبط النمط `\b\d+,\d{2}\b` (`سطر 34` في `PRICE_PATTERN`) باشتراط سياق عملة لمنع الإنذارات الكاذبة على الأرقام العادية أو التواريخ الرقمية بفاصلة، وإضافة رصد `EGP` و`جنيه` المرتبط برقم.
  5. **صرامة `verify` (`215-305`) و`library` (`456`):**
     - فرض الحقول الستة المسموحة فقط في YAML frontmatter لـ `SKILL.md` (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`)، وسقف `description <= 1024` حرفاً، وسقف الملف `<= 100` سطر داخل `cowboy.py verify` نفسه.
     - التحقق من عدم فراغ الحقول النصية الأساسية في `catalog.json` (`name`, `url`, `kind`, `status`, `note` في `tools`، و`id`, `url`, `reason` في `dead_or_moved`) وصحة `status`.
     - التحقق من صلاحية JSON لـ `memory/user-profile.local.json` إذا كان موجوداً، ومن انتهاء `memory/learned.json` بسطر `\n`.
     - ترقية `cmd_library` (`456`) من `glob("*.md")` إلى `rglob("*.md")` لعرض القوالب الفرعية المتداخلة.
  6. **حارس `SSRF` + توازي `check-links` (`466-505`):**
     - قصر الروابط على `http`/`https`، وفحص عنوان الـ IP المحلول قبل الاتصال وعند كل `redirect` عبر `urllib.request.HTTPRedirectHandler` مخصص و`ipaddress` لرفض عناوين `loopback` والشبكات الخاصة و`link-local` و`reserved` و`multicast` (بما فيها عناوين `metadata`).
     - إضافة خيار `--workers` (الافتراضي `8`) عبر `concurrent.futures.ThreadPoolExecutor` مع الحفاظ على ترتيب النتائج في الملخص.

### 🔹 `T3` — بناء أمر الحفظ الذري `cowboy.py save` ورفع الإصدار (`[P1]`)
- **النطاق:** `scripts/cowboy.py` + `skills/prompt-cowboy/settings.json` + `skills/prompt-cowboy/memory/learned.json`.
- **التغييرات المحددة:**
  1. إضافة الأمر الفرعي `cowboy.py save` بوضعين واضحين:
     - `--axis "<text>"`: لإضافة قاعدة/تفضيل جديد إلى `learned.json` (القائمة `learned_axes`) بدون تكرار.
     - `--template <source_file.md> --name <slug>`: لحفظ قالب مستخدم نظيف داخل `library/user-templates/<slug>.md` (دون الكتابة فوق `.gitkeep`).
     - خيار `--local` لتحديث `user-profile.local.json` عند طلب المستخدم صراحةً أن يكون التخصيص محلياً فقط.
  2. رفض أي symlink في الهدف، ورفض الكتابة على ملفات الحقيقة المحمية (`user-profile.json` و`library/index.json` و`library/templates/`)، وتمرير النص كاملاً على محرك الفحص الأمني المُعمّى من `T2` أولاً.
  3. الكتابة الذرية الآمنة: ملف مؤقت في نفس المجلد + قفل تزامن خفيف + `os.fsync()` + `os.replace()` + ضمان `\n` ختامي.
  4. إضافة `\n` في نهاية `skills/prompt-cowboy/memory/learned.json`، وتحديث `"version": "1.3.0"` في `skills/prompt-cowboy/settings.json:2`.

### 🔹 `T4` — محاذاة القوالب والمراجع و`SKILL.md` (`[P1]`)
- **النطاق:** القوالب الثلاثة + المراجع الثلاثة + `SKILL.md` (مع بقاء `SKILL.md <= 96` سطراً).
- **التغييرات المحددة:**
  1. إضافة `<regression_guards>` بعد `</constraints>` في `skills/prompt-cowboy/library/templates/portable-super-prompt.md` وإضافة القاعدة السادسة المقابلة في `skills/prompt-cowboy/references/frameworks-router.md:18`.
  2. إضافة خريطة `target_files` / `risk_files` / `untouched_working_guards` في `skills/prompt-cowboy/library/templates/feature-spec-360.md:12-15`، وإضافة بند تجميد الأجزاء الشغالة غير المرتبطة بالعطل في `skills/prompt-cowboy/library/templates/bug-root-cause.md:8-10`.
  3. توثيق أوامر Antigravity الرسمية المدمجة (`/plan` و`/grill-me` و`/prompt-cowboy`) في `skills/prompt-cowboy/references/trick-matrix.md`.
  4. تحديث 3 مواضع دقيقة في `SKILL.md`:
     - السطر `29`: توضيح الاعتماد القياسي على `python -X utf8 scripts/cowboy.py` مع دعم التشغيل المباشر `./scripts/cowboy.py`.
     - السطر `53`: توضيح أن `prefer_clean_root_cause_no_patchwork` يُقرأ من `paths.profile` (`user-profile.json`).
     - السطر `84`: توجيه الحفظ عبر `cowboy.py save` بدلاً من التحرير اليدوي المباشر لملفات JSON.

### 🔹 `T5` — محوّلات أوامر السلاش الاختيارية (`[P2]`)
- **النطاق:** `commands/cowboy.md` + `commands/cowboy-save.md` + خيار `--commands` / `-Commands` في المثبّتين.
- **التغييرات المحددة:**
  - ملفان رفيعان يمرران `$ARGUMENTS` إلى مهارة `prompt-cowboy` بدون نسخ منطق المهارة؛ يُنسخان **فقط** عند تمرير `--commands` / `-Commands` إلى `~/.config/opencode/commands/` و`~/.claude/commands/` (أما Antigravity فيكشف المهارة أصلاً كأمر `/prompt-cowboy` حسب وثائقه الرسمية دون حاجة لملف إضافي أو استخدام مسارات `workflows` القديمة).

### 🔹 `T6` — ترقية `data/catalog.json` بالمرشحين الموثقين حياً (`[P1/P2]`)
- **النطاق:** `data/catalog.json`.
- **التغييرات المحددة:**
  1. نقل `awesome-gemini-prompts` (`https://awesomegeminiprompts.tech` — شهادة SSL ذاتية التوقيع تسببت في فشل الاتصال) من `tools` إلى `dead_or_moved` مع السبب الصريح (`16 -> 17`).
  2. إضافة **9 إدخالات موثقة حياً** بتاريخ التحقق `verified_at: "2026-12-01"` وبحقول صادقة وخالية تماماً من الأسعار:
     - `agentskills/agentskills` (`https://agentskills.io` — معيار مفتوح `kind=oss-spec`)
     - `yamadashy/repomix` (`https://repomix.com`)
     - `coderamp-labs/gitingest` (`https://gitingest.com`، `migrated_from: "cyclotruc/gitingest"`)
     - `PrefectHQ/fastmcp` (`https://gofastmcp.com`، `migrated_from: "jlowin/fastmcp"`)
     - `humanlayer/humanlayer` (`https://github.com/humanlayer/humanlayer`)
     - `langchain-ai/deepagents` (`https://github.com/langchain-ai/deepagents`)
     - `gotalab/cc-sdd` (`https://github.com/gotalab/cc-sdd` فقط؛ لأن نطاق الويب ميت DNS)
     - `intellectronica/ruler` (`https://github.com/intellectronica/ruler` فقط؛ لأن نطاق الويب فاشل TLS)
     - `promptcairn.com` (`https://promptcairn.com` — مصنّف بأمانة كمشروع ويب ناشئ `asks=yes`, `oss=no`)
     - الإجمالي الجديد: **`161` أداة حية + `17` في `dead_or_moved`** (مع التحقق الآلي من أن `humanlayer/humanlayer` كان مسجلاً بالفعل فحماه فحص تفرد الروابط من التكرار).

### 🔹 `T7` — نظافة Git وCI وتوسيع اختبارات الحماية (`[P1]`)
- **النطاق:** `.gitattributes` + `.github/workflows/verify.yml` + `tests/test_cowboy.py`.
- **التغييرات المحددة:**
  1. إنشاء `.gitattributes`: ضبط `eol=lf` لـ `*.sh` و`*.py` و`*.json` و`*.md` و`*.yml`، و`eol=crlf` لـ `*.ps1`.
  2. إنشاء `.github/workflows/verify.yml`: مصفوفة `ubuntu-latest` + `windows-latest` تشغّل `cowboy.py verify` و`unittest` ودخان المثبّتين (مع إبقاء `check-links` الحي خارج بوابة CI الإلزامية).
  3. توسيع `tests/test_cowboy.py`:
     - دعم `pwsh` كبديل عن `powershell` في `tests/test_cowboy.py:156` حتى يعمل الاختبار على Linux/CI المزود بـ `pwsh`.
     - اختبارات حتمية جديدة تغطي: مصفوفة خروج `install.sh` (`--antigravity`, `--opencode`, `--claude`, `--all`, `--copy`, `--uninstall`) على مسار فارغ؛ حفظ `user-profile.local.json` والقوالب المتداخلة وعزل الـ symlinks في `-Copy`/`--copy`؛ تحذير الانتقال `Copy -> Link`؛ عدم طباعة القيم السرية أو الإيميلات عند الفشل (`Redaction`)؛ كشف `\u0040` داخل JSON؛ مسح `data/sources/_all_urls.txt`؛ احتواء `ValueError` في `.relative_to()`؛ رفض حقول frontmatter الغريبة وتلف `profile_local` والحقول الناقصة في `catalog.json`؛ فحص `<regression_guards>` في `portable-super-prompt.md` (`line 302`)؛ اختبار `cowboy.py save` الذري؛ واختبار حارس `SSRF` بـ mock.

### 🔹 `T8` — التوثيق الحي، التحقق الكامل، الدمج، والتثبيت (`[P1]`)
- **النطاق:** `CONTRIBUTING.md` + `platforms/README.md` + `README.md`.
- **التغييرات المحددة:**
  1. في `CONTRIBUTING.md:12-14`: إضافة أمر `python -X utf8 -m unittest discover -s tests -v` وتوضيح نطاق فحص الصفر-أسرار والصفر-أسعار.
  2. في `platforms/README.md`: توثيق `-Antigravity` و`-Commands` / `--commands` وتحذير Git Bash على Windows وتنبيه `Copy -> Link`.
  3. في `README.md`: تصحيح السطرين الحيين `40` (`mrinalwadhwa/unramble`) و`46` (`161` أداة + `17` متوقف/منقول)، وتوضيح أن `16 محوراً` في السطر `85` تساوي `10` محاور في `question-bank.md` + `6` حراس في `v1.1/v1.2` بالإضافة دون حذف أي نص تاريخي (`1-39, 80, 109`)، وإضافة سجل إنجاز وملفات ومشاكل ودروس `v1.3.0` في **آخر** كل قسم بدون تواريخ.
  4. **الختام والتسليم:** تشغيل `verify` + جميع اختبارات `unittest` (صفر أخطاء) + تحديث التثبيت الحي `install.ps1 -Link -All` + دمج `fast-forward` في `main` + `git push origin main`.

---

## 4) قرارات المالك المعلّقة قبل بدء تنفيذ `T1`

كل قرار هنا جاهز بترشيح `(Recommended)` كأول خيار:

1. **التحول من `-Copy` إلى `-Link`:** `(Recommended)` تحذير صريح بمسار `.backups/` فقط (لمنع تسرب ملفات تجارب محلية إلى GitHub) | *البديل:* دمج مشروط تلقائي عبر بوابة الأسرار والإيميلات.
2. **ترقية الكتالوج (`T6`):** `(Recommended)` نقل `awesome-gemini-prompts` لـ `dead_or_moved` وإضافة الإضافات الثماني الجديدة الموثقة حياً (`161 + 17`) | *البديل:* تأجيل الكتالوج والاكتفاء بإصلاحات الكود.
3. **محوّلات السلاش (`T5`):** `(Recommended)` شحن `commands/` اختيارياً عند تمرير `-Commands` / `--commands` | *البديل:* الاكتفاء بتشغيل `/prompt-cowboy` الأصلي للمهارة.
4. **بوابة الأسعار (`PRICE_PATTERN` في `T2`):** `(Recommended)` اشتراط سياق عملة لنمط الأرقام ذات الفاصلة وتغطية `EGP`/`جنيه` المرتبطة برقم | *البديل:* تعديل الفاصلة فقط بدون إضافة أنماط محلية جديدة.
5. **الدمج والرفع والتثبيت الحي (`T8`):** `(Recommended)` بعد نجاح كل الاختبارات على الفرع: دمج في `main` + `git push` + `install.ps1 -Link -All` | *البديل:* الوقوف على الفرع للمراجعة اليدوية قبل الرفع.

---

## 5) بوابة القبول النهائية للترقية (`Definition of Done — v1.3.0`)

- `python -X utf8 scripts/cowboy.py verify` يُعيد `EXIT 0` (`Zero-Price-Gate=CLEAN`, `Zero-Secret-Gate=CLEAN`).
- `python -X utf8 -m unittest discover -s tests -v` ينجح بالكامل على Windows (بما فيها اختبارات `install.ps1` و`T1–T7`) وعلى Ubuntu/Windows في CI.
- مصفوفة أكواد الخروج لـ `scripts/install.sh` تُعيد `rc=0` في جميع حالات التثبيت والإزالة الناجحة.
- `SKILL.md` يظل `<= 100` سطر وبنفس مفاتيح `agentskills` الثلاثة القياسية، والملفات المحمية (`CHANGELOG_DECISIONS.md` و`00-EXAMPLES.md`) غير ممسوسة إطلاقاً.
