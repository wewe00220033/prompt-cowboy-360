---
description: Prompt Cowboy 360° — حفظ قاعدة أو قالب مشترك بأمان عبر بوابة الصفر-أسرار (/cowboy-save)
---

Follow Phase 6 of the `prompt-cowboy` skill (`SKILL.md` and `settings.json`) from its active installed folder (`~/.gemini/config/skills/prompt-cowboy/`, `~/.config/opencode/skills/prompt-cowboy/`, `~/.claude/skills/prompt-cowboy/`, or repo `skills/prompt-cowboy/`) and execute its atomic gated CLI (`python -X utf8 scripts/cowboy.py save ...` on Windows, or `python3 -X utf8 scripts/cowboy.py save ...` on macOS/Linux):
- `--axis "<preference>"` to save a reusable rule into `memory/learned.json` (add `--local` only when explicitly private to `memory/user-profile.local.json`).
- `--template <file.md> --name <slug>` to save a user template under `library/user-templates/`.
- Always enforce Zero-Secret/PII and Zero-Price gates; if no argument was passed after `/cowboy-save`, ask clearly what rule or template the user wants to save.

Save target request: $ARGUMENTS
