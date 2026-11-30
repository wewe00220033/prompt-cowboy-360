# دليل التثبيت والتشغيل على جميع المنصات والوكلاء

هذا المستودع مصمم ليشتغل في المحررات الحية (التي ترى ملفات مشروعك) وكذلك في واجهات الشات على الويب.

## 1. الاستنساخ والتثبيت الآلي عبر السكربت (Windows / macOS / Linux)

```bash
git clone https://github.com/wewe00220033/prompt-cowboy-360.git
cd prompt-cowboy-360
```

### Windows (PowerShell)
- تثبيت في Antigravity فقط (الافتراضي):
  `powershell -ExecutionPolicy Bypass -File scripts/install.ps1`
- تثبيت في Antigravity + OpenCode + Claude Code معاً:
  `powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -All`
- إلغاء التثبيت بأمان (مع الاحتفاظ بنسخة احتياطية):
  `powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -Uninstall -All`

### macOS / Linux (Bash)
- تثبيت في Antigravity فقط (الافتراضي):
  `bash scripts/install.sh`
- تثبيت في Antigravity + OpenCode + Claude Code معاً:
  `bash scripts/install.sh --all`
- إلغاء التثبيت:
  `bash scripts/install.sh --uninstall --all`

> ينسخ المثبّت مجلد `skills/prompt-cowboy/` ومعه `data/catalog.json` و`scripts/cowboy.py` داخل مسار المهارة، فتعمل الـ Skill مستقلة تماماً 100% من أي مجلد مشروع.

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
