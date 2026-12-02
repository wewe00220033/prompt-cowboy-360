# دليل التثبيت والتشغيل على جميع المنصات والوكلاء

هذا المستودع مصمم ليشتغل في المحررات الحية (التي ترى ملفات مشروعك) وكذلك في واجهات الشات على الويب.

## 1. الاستنساخ والتثبيت الآلي عبر السكربت (Windows / macOS / Linux)

```bash
git clone https://github.com/wewe00220033/prompt-cowboy-360.git
cd prompt-cowboy-360
```

### Windows (PowerShell)
- تثبيت متصل بالريبو في Antigravity (الافتراضي `-Link` — أو صراحةً `-Antigravity`، ويثبّت تلقائياً اختصارات السلاش `/cowboy` و`/cowboy-save`):
  `powershell -ExecutionPolicy Bypass -File scripts/install.ps1`
- تثبيت متصل بالريبو في Antigravity + OpenCode + Claude Code معاً مع اختصارات السلاش في الثلاثة:
  `powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -All`
- لتثبيت المهارة بدون ملفات أوامر السلاش (`-NoCommands`) أو لتخصيص مسار الأوامر (`-AntigravityWorkflowsRoot`, `-OpenCodeCommandsRoot`, `-ClaudeCommandsRoot`):
  `powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -All -NoCommands`
- تثبيت نسخة مستقلة بالكامل مع حفظ الذاكرة (`learned.json` و`user-profile.local.json`) والقوالب المتداخلة عند التحديث (`-Copy`):
  `powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -Copy -All`
- إلغاء التثبيت بأمان (يفك الروابط فقط دون لمس ملفات الريبو ويحتفظ بنسخة احتياطية للملفات المستقلة):
  `powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -Uninstall -All`

### macOS / Linux (Bash)
- تثبيت متصل بالريبو في Antigravity (الافتراضي `--link` على Linux/macOS مع اختصارات السلاش تلقائياً؛ أما على Windows فيُمنع النسخ الصامت في Git Bash ويُستخدم `install.ps1` أو `--copy`):
  `bash scripts/install.sh`
- تثبيت متصل بالريبو في Antigravity + OpenCode + Claude Code معاً (ومع `--no-commands` لتعطيل اختصارات السلاش عند الحاجة):
  `bash scripts/install.sh --all`
- تثبيت نسخة مستقلة بالكامل مع حفظ الذاكرة والقوالب المتداخلة عند التحديث (`--copy`):
  `bash scripts/install.sh --copy --all`
- إلغاء التثبيت:
  `bash scripts/install.sh --uninstall --all`

> - **الوضع الافتراضي (`-Link` / `--link`):** ينسخ `SKILL.md` و`settings.json` و`data/catalog.json` و`scripts/cowboy.py` داخل مسار المهارة، ويربط المجلدات المشتركة `memory/` و`library/` و`references/` بروابط حية (`Junction` في Windows و`Symlink` في Linux/macOS) إلى المستودع بحيث تشارك المحررات الثلاثة نفس الذاكرة والقوالب والمراجع وتُرفع التحديثات بسهولة على GitHub. وإذا انتقلت من `Copy` إلى `Link` وفي التثبيت السابق بيانات محلية، ينبّهك المثبّت لمسار النسخة الاحتياطية في `.backups/` (لأن الحد المحفوظ نسختان فقط).
> - **وضع الاستقلال (`-Copy` / `--copy`):** ينسخ المهارة كاملة نسخةً مستقلة من أي مجلد مشروع مع نقل وحفظ `memory/learned.json` و`memory/user-profile.local.json` وكل شجرة قوالب `library/user-templates/` تلقائياً عند كل تحديث.
> - **أوامر السلاش السريعة (`/cowboy` و`/cowboy-save` — مفعّلة افتراضياً ومرنة):** تُنسخ `commands/cowboy.md` و`commands/cowboy-save.md` تلقائياً إلى `~/.gemini/config/workflows/` (في Antigravity بجانب `/prompt-cowboy` في App/CLI) وإلى `~/.config/opencode/commands/` (في OpenCode) وإلى `~/.claude/commands/` (في Claude Code)، مع دعم التخصيص عبر المتغيرات البيئية أو المعاملات وخيار `-NoCommands`/`--no-commands` للتعطيل.

---

## 2. مسارات المهارات المعتمدة في كل أداة
- **Antigravity:** `~/.gemini/config/skills/prompt-cowboy`
- **OpenCode:** `~/.config/opencode/skills/prompt-cowboy` (أو `$XDG_CONFIG_HOME/opencode/skills/prompt-cowboy`)
- **Claude Code (عالمي):** `~/.claude/skills/prompt-cowboy`
- **داخل مشروع واحد (Cursor / Windsurf / Claude / Antigravity):** انسخ المهارة إلى `.agents/skills/prompt-cowboy` أو `.claude/skills/prompt-cowboy`.

---

## 3. التشغيل في واجهات الويب (ChatGPT / Claude Web / Gemini / DeepSeek)
افتح الملف [STANDALONE-COWBOY-PROMPT.md](../prompts/STANDALONE-COWBOY-PROMPT.md) وانسخ البرومبت الجاهز في تعليمات المشروع (`Project Instructions` / `Gem` / `Custom GPT`)، أو وجّه أي وكيل لقراءة الرابط الخام مباشرة:
- `https://raw.githubusercontent.com/wewe00220033/prompt-cowboy-360/main/prompts/STANDALONE-COWBOY-PROMPT.md`
