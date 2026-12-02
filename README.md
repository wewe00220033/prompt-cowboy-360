# Prompt Cowboy Research

مجموعة بحث ومهارة (Skill) واحدة، مصممة لتكون قابلة للرفع على GitHub.

## المحتوى
- `data/catalog.json`: قاعدة بيانات واحدة لكل الأدوات والمشاريع (من غير أسعار). أي إضافة تتم هنا فقط.
- `data/sources/`: المصادر الأصلية (التقرير، ونتائج فحص الروابط، وقائمة الروابط).
- `skills/prompt-cowboy/`: الـ Skill نفسها.
  - `SKILL.md`: سير العمل (فهم، فحص المشروع، أسئلة بخيارات، تأكيد، تنفيذ).
  - `settings.json`: إعدادات قابلة للتعديل (عدد الأسئلة، كلمات التأكيد).
  - `references/question-bank.md`: بنك الأسئلة مع الخيار الموصى به.
- `LICENSE`: ترخيص MIT.

## قواعد التصميم
- مصدر واحد للحقيقة: لا تكرار للبيانات.
- الإعدادات في ملف منفصل، ولا قيم ثابتة داخل التعليمات.
- التعديل يتم بإضافة سطر أو تغيير قيمة، من غير إعادة كتابة.

## التشغيل
انسخ مجلد `skills/prompt-cowboy` إلى مجلد Skills عند الأداة اللي بتستخدمها (مثل `.claude/skills/` في Claude Code)، أو اقرأ `SKILL.md` مباشرة.

## الرفع على GitHub (بعد الاكتمال)
1. راجع `catalog.json` وتأكد إن كل `status` صحيح.
2. شغّل `git init` داخل هذا المجلد.
3. `git add .` ثم `git commit -m "Initial release"`.
4. أنشئ مستودعًا جديدًا على GitHub وانسخ رابطه، ثم `git remote add origin <URL>` و`git push -u origin main`.

## سجل التغييرات
- 2026-11-29: إنشاء المجموعة الأولى: قاعدة بيانات الأدوات، والـ Skill، وبنك الأسئلة، والترخيص.

## ملاحظات
- حالة الروابط `unverified` تعني إنها من التقرير ولم تُفحص مباشرة بعد.
- ترخيص MIT مكتوب باسم `zizo0022sasa`، ويمكن تغييره قبل النشر.


---

## 🚀 ترقية المنظومة الشاملة — Prompt Cowboy 360° (`Dual-Mode + Zero-Prices + Multi-Platform`)

مبني على دمج أفضل الميكانيزمات من `Prompt Cowboy` و8 مشاريع مفتوحة المصدر (`severity1/claude-code-prompt-improver`، `mattpocock/skills`، `usetemi/skills`، `obra/superpowers`، `ckelsoe/prompt-architect`، `Heiwa-sec/prompt-smith`، `voyager-crew/voyager`، `mrinalwadhwa/unramble` + `AudioPen`).

### المميزات الأساسية الجديدة
- **الوضع المزدوج (`Dual Mode`):**
  - `editor`: يفحص مشروعك محلياً (`Read-Only`) قبل طرح أي سؤال، فيطلع الاختيارات من ملفات مشروعك الفعلية ويمنع أي تعديل قبل موافقتك بكلمة التأكيد.
  - `generator`: يحوّل الفكرة الخام أو تفريغ الفويس إلى برومبت محمول مكتفي ذاتياً (`Portable Super-Prompt`) + بطاقة سياق لأي ذكاء اصطناعي خارجي.
  - `catalog`: استعلام وبحث داخل `data/catalog.json` (`161` أداة ومستودع GitHub + `17` رابط متوقف/منقول) بدون أي أسعار.
- **فك لخبطة الفويس والكلام العامي:** فرز الكلام المشوش إلى: مؤكد + استنتاج مبدئي للتأكيد + الوضع المختار.
- **الذاكرة والمكتبة المحلية بموافقتك (`Opt-In Self-Evolution`):**
  - `skills/prompt-cowboy/memory/user-profile.json`: تفضيلاتك الهندسية والأسلوبية الأساسية (للقراءة فقط)، وإلى جانبه `skills/prompt-cowboy/memory/learned.json` كذاكرة متعلمة مشتركة متتبعة ومفحوصة ببوابة الصفر-أسرار والإيميلات (مع خيار `memory/user-profile.local.json` المعزول في `.gitignore`).
  - `skills/prompt-cowboy/library/`: فهرس وقوالب جاهزة (`feature-spec-360`، `bug-root-cause`، `portable-super-prompt`) ومجلد `user-templates/` المشترك لقوالبك الشخصية.
- **فحص حتمي ومثبّت لكل المحررات:**
  - `scripts/cowboy.py`: للتحقق الآلي (`verify`) والإحصائيات (`stats`) والبحث (`search`) وعرض القوالب (`library`) والحفظ الذري المقفول (`save`) وفحص الروابط المحمي من `SSRF` (`check-links`).
  - `scripts/install.ps1` و`scripts/install.sh`: تثبيت آمن ومستقل على Antigravity وOpenCode وClaude Code.
  - `prompts/STANDALONE-COWBOY-PROMPT.md`: نسخة جاهزة للنسخ واللصق في شات الويب.
  - `platforms/README.md`: دليل الإعداد لكل منصة.

### أوامر سريعة
```powershell
# فحص سلامة البيانات والأسعار والمسارات
python -X utf8 scripts/cowboy.py verify

# إحصائيات الكتالوج
python -X utf8 scripts/cowboy.py stats

# البحث عن مشاريع مفتوحة المصدر تسأل قبل التنفيذ
python -X utf8 scripts/cowboy.py search clarify --asks yes --oss yes

# التثبيت في Antigravity (Windows)
powershell -ExecutionPolicy Bypass -File scripts/install.ps1

# التثبيت في Antigravity + OpenCode + Claude Code
powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -All
```

---

## سجل الإنجازات
- تأسيس النسخة الأولية للبحث وقاعدة البيانات الأولية وترخيص MIT.
- تنقية المصادر بالكامل من الأسعار وتنظيف `_all_urls.txt` وإضافة ملخص جولة التأسيس والرؤية في `data/sources/bridge-round-summary.md`.
- توسيع `data/catalog.json` إلى 147 أداة ومشروع GitHub فريد مع توثيق التريكات المقتبسة وقسم `dead_or_moved`.
- إعادة بناء `skills/prompt-cowboy/` بالكامل بنظام 7 مراحل مزدوج (`editor` + `generator` + `catalog`) مع إعدادات مرنة، محاور تكيفية، موجّه هياكل البرومبت، مصفوفة التريكات، وذاكرة ومكتبة محلية بموافقة المستخدم.
- إضافة المحرك الحتمي `scripts/cowboy.py` ومثبّتات `install.ps1` و`install.sh` والبرومبت المحمول ودليل المنصات و`.gitignore` و`CONTRIBUTING.md`.
- إضافة روابط المستودع الرسمي والاستنساخ السريع على GitHub وتجهيز ملفات التشغيل للوكلاء الخارجيين.
- ترقية `v1.1.0`: فصل بوابة التنفيذ بين `editor` و`generator`، إغلاق دورة اكتمال الإجابة بالبلدي ودرع الممنوعات المبكر ورادار النقاط العمياء المحدود وسقف الفحص، تفعيل قراءة وربط `learned.json` و`user-templates/` عبر المحررات بـ Junctions آمنة + بوابة الصفر-أسرار والإيميلات، إضافة `normalize_query()` و`check-links` واختبارات `tests/test_cowboy.py` وتحديث الكتالوج الحي.
- ترقية `v1.2.0`: إكمال منظومة الـ `16` محوراً المعتمدين عبر مرحلتي `v1.1` + `v1.2` (`10` محاور استجواب في `question-bank.md` + `6` حراس هندسية مضافة عبر `v1.1/v1.2`) مع إلغاء كاش القرص `context-cache` حفاظاً على القراءة فقط: إضافة حراس النطاق `blast_radius_guard`، وفحص الطزاجة الحي `LastWriteTime`/`mtime`، ومنع الترقيع، وطبقة الترجمة بالبلدي بدون تجويد، وكبسولة التعلم المشروطة.
- ترقية `v1.3.0`: تحصين المثبّتين عبر الأنظمة (`install.sh` `rc=0`، حفظ `user-profile.local.json` والقوالب المتداخلة، حارس `MSYS`، وتنبيه `Copy -> Link`)، إخفاء القيم الممسوكة في `verify` (`Redaction`) وفحص JSON المفكوك وكل `data/sources/` وحارس `SSRF` وتوازي `check-links`، بناء أمر الحفظ الذري `cowboy.py save`، محاذاة القوالب والمراجع مع `<regression_guards>`، محوّلات الأوامر `/cowboy` و`/cowboy-save` المفعّلة افتراضياً بمرونة عبر Antigravity (`workflows/`) وOpenCode وClaude (`commands/` مع خيار `--no-commands`/`-NoCommands`)، ترقية الكتالوج إلى `161` أداة حية + `17` متوقف/منقول، وإضافة `.gitattributes` وCI والاختبارات الـ `12` الكاملة.

## الملفات الجديدة
- `data/sources/bridge-round-summary.md`
- `skills/prompt-cowboy/references/frameworks-router.md`
- `skills/prompt-cowboy/references/trick-matrix.md`
- `skills/prompt-cowboy/memory/user-profile.json`
- `skills/prompt-cowboy/library/index.json`
- `skills/prompt-cowboy/library/templates/feature-spec-360.md`
- `skills/prompt-cowboy/library/templates/bug-root-cause.md`
- `skills/prompt-cowboy/library/templates/portable-super-prompt.md`
- `prompts/STANDALONE-COWBOY-PROMPT.md`
- `platforms/README.md`
- `scripts/cowboy.py`
- `scripts/install.ps1`
- `scripts/install.sh`
- `CONTRIBUTING.md`
- `.gitignore`
- `skills/prompt-cowboy/memory/learned.json`
- `skills/prompt-cowboy/library/user-templates/.gitkeep`
- `tests/test_cowboy.py`
- `docs/PLAN-v1.3-polish.md`
- `commands/cowboy.md`
- `commands/cowboy-save.md`
- `.gitattributes`
- `.github/workflows/verify.yml`

## سجل المشاكل
```text
| #101 | [Database] | تكرار id: get-prompt-ai في catalog.json ونقص 65 مشروع GitHub | تضاعف السجل عند الفهرسة وغياب أهم المستودعات عن البحث | الدمج التراكمي بدون فحص تفرد المعرّف | توحيد get-prompt-ai وتوسيع الكتالوج إلى 147 أداة فريدة مع فحص آلي في cowboy.py | تم الحل |
| #102 | [Config]   | تداخل محفزات SKILL.md مع مهارة 00-lock360-zero-gaps | تفعيل غير مقصود عند كتابة "قفّل 360" أو كلمة "برومبت" لوحدها | استخدام كلمات مفتاحية عامة جداً في frontmatter | تخصيص محفزات مميزة (/cowboy، برومبت كاوبوي، اسألني الأول، فك اللخبطة) | تم الحل |
| #103 | [Config]   | كسر مسار ../../data/catalog.json عند التثبيت المستقل في ~/.gemini/config/skills | فشل العثور على الكتالوج خارج مجلد المستودع | الاعتماد على مسار نسبي واحد داخل الريبو فقط | دعم catalog_candidates في settings.json ونسخ catalog.json مع المهارة عبر المثبّت | تم الحل |
| #104 | [Config]   | تسرب أسعار وروابط تسعير في ملفات المصادر والروابط | ظهور أرقام دولار وروابط صفحات التسعير عكس طلب المستخدم | نقل نص البحث الأولي مباشرة بدون فلترة | تنظيف verification-report.md و_all_urls.txt وإضافة بوابة فحص الصفر-أسعار في verify | تم الحل |
| #105 | [Config]   | مسح الذاكرة المتعلمة عند التحديث وتشتتها بين المحررات وعدم قراءتها في Phase 0 | فقدان learned.json عند إعادة التثبيت وتكون 3 نسخ منفصلة لكل أداة | نسخ كامل واستبدال مع غياب قراءة save_profile في Phase 0 | ربط memory وlibrary وreferences بـ Junctions آمنة + حفظ في وضع Copy + تتبع محمي ببوابة الصفر-أسرار | تم الحل |
| #106 | [Prompt]   | حجب مخرجات generator خلف بوابة تأكيد التنفيذ وغياب حلقة اكتمال الإجابة | انتظار جولة تأكيد غير ضرورية لإخراج نص محمول وعدم إعادة السؤال بصياغة أبسط عند نقص الرد | توحيد بوابة hard_gate_before_action للوضعين وغياب تصنيف اكتمال الإجابة | فصل hard_gate_modes: ["editor"] وتسليم ملخص غير مانع + برومبت محمول في generator وإضافة answer_closure | تم الحل |
| #107 | [Script]   | خروج install.sh بكود 1 وفقدان التخصيص في Copy وخطر النسخ الصامت في Git Bash ووضع 100644 | إرجاع rc=1 بدون --claude وفقدان user-profile.local.json والقوالب الفرعية والتحول الصامت من Copy لـ Link | قوائم && الأخيرة ونسخ -maxdepth 1 وعدم فحص MSYS [-L] وتثبيت 100644 لـ cowboy.py | استبدال && بـ if/fi + نسخ شجرة آمنة متداخلة + حارس MSYS/Windows + تحذير .backups + chmod +x 100755 | تم الحل |
| #108 | [Security] | طباعة السر الخام في verify وتهريب \\u0040 وتجاهل _all_urls.txt وانهيار relative_to وثغرة SSRF | تسرب القيمة السرية في اللوج ونجاح JSON مرمّز ورمي ValueError عند رابط خارجي واتصال داخلي محتمل | طباعة hits خامة ونص خام وقائمة مصادر ثابتة وعدم تغليف relative_to أو فحص الـ IP في check-links | توحيد scan_text_redacted + فحص JSON المفكوك + مسح data/sources/ كاملة + try/except relative_to + حارس SSRF + save الذري | تم الحل |
| #109 | [Database] | تعطل شهادة SSL في awesomegeminiprompts.tech وتكرار روابط محتمل وانحراف القوالب | فشل check-links المستمر على الرابط وغياب القاعدة السادسة و<regression_guards> في القالب المحمول | تغير حالة الشهادة وضعف فحص schema/URLs في verify ونسيان القاعدة السادسة في frameworks-router | نقل awesome-gemini-prompts لـ dead_or_moved + إضافة 8 أدوات موثقة حياً + فرض تفرد URL وحقول frontmatter/catalog ومحاذاة القوالب | تم الحل |
```

## دروس مستفادة
```text
| #101 | [Config]   | حزمة المهارة المثبتة عالمياً يجب أن تكون مكتفية ذاتياً عبر قائمة مسارات بديلة (candidates) ونسخ بياناتها معها في التثبيت | منع كسر المسارات النسبية خارج مجلد الريبو |
| #102 | [Database] | وجود مدقق حتمي سريع (verify) يمنع تكرار المعرّفات وتسرب البيانات الممنوعة قبل النشر على GitHub | ضمان جودة catalog.json وsettings.json آلياً |
| #103 | [Prompt]   | فصل المحادثة (فك اللخبطة + جبهة الأسئلة + بوابة التوقف) عن التنفيذ أو الإخراج يجمع قوة المحرر مع دقة Prompt Cowboy | تحقيق تغطية 360° بدون تعديلات عمياء |
| #104 | [Config]   | ربط المجلدات المشتركة (memory وlibrary وreferences) فقط مع نسخ data وscripts يمنع عبور rglob نحو ملفات المصادر المستبعدة ويحمي من خطورة Remove-Item -Recurse على ReparsePoints | تصميم -Link / -Copy الآمن |
| #105 | [Security] | أي مخزن مشترك مرفوع على GitHub العام يجب أن يُفحص آلياً ببوابة صفر-أسرار وصفر-إيميلات عبر المسارات المحلولة (.resolve()) | حماية ملفات learned.json وuser-templates/ المتتبعة |
| #106 | [Prompt]   | الحفاظ على Phase 2 قراءة فقط بدون أي كاش قرصي (مع بناء خريطة الخطر حياً والتحقق من mtime قبل التعديل) يمنع تصادم المشاريع عبر الروابط المشتركة ويحمي من شغل الوكلاء الآخرين | إكمال منظومة v1.2 |
| #107 | [Security] | بوابات الفحص والأوامر التي تكتب في الذاكرة يجب أن تشترك في محقق واحد يعمّي المخرجات (Redaction) ويفك ترميز JSON ويحظر SSRF والكتابة غير الذرية | تأمين cowboy.py verify وsave وcheck-links في v1.3 |
| #108 | [Script]   | اختبار مصفوفات الأعلام عبر المنصتين (Git Bash وPowerShell) ومحاذاة صيغ القوالب والمراجع داخل tests يمنع تسلل أعطال صامتة بين البيئات | إضافة مصفوفة CI واختبارات الحالات الحدية الـ 12 |
| #109 | [Database] | التوسع الآمن في الكتالوج يعتمد على فحص حي حقيقي وقت الإضافة ونقل الروابط المتعطلة فوراً مع توثيق migrated_from وverified_at بدون أي أسعار | ترقية الكتالوج إلى 161 أداة + 17 متوقف/منقول |
```


## روابط المستودع الرسمي والاستنساخ السريع
- **رابط المستودع:** `https://github.com/wewe00220033/prompt-cowboy-360`
- **أمر الاستنساخ:** `git clone https://github.com/wewe00220033/prompt-cowboy-360.git`
- **رابط مباشر لملف المهارة (`SKILL.md`):** `https://raw.githubusercontent.com/wewe00220033/prompt-cowboy-360/main/skills/prompt-cowboy/SKILL.md`
- **رابط مباشر للبرومبت المحمول (`STANDALONE-COWBOY-PROMPT.md`):** `https://raw.githubusercontent.com/wewe00220033/prompt-cowboy-360/main/prompts/STANDALONE-COWBOY-PROMPT.md`
