---
name: prompt-cowboy
license: MIT
description: >-
  Dual-mode clarify-first prompt and codebase builder. Untangles messy or voice-dictated ideas,
  scans the current workspace read-only before asking, runs a decision-tree frontier interview
  with (Recommended) choices first, enforces a hard execution gate before any edits, emits
  portable Super-Prompts + Context Cards, and supports opt-in local memory & template library.
  Triggers: prompt cowboy, prompt-cowboy, /cowboy, برومبت كاوبوي, برومبت كوبوي, كاوبوي,
  اسألني الأول, فك اللخبطة, رتب كلامي, جهزلي برومبت, حسن البرومبت, مقابلة متطلبات, /cowboy-save.
---

# Prompt Cowboy 360° (`prompt-cowboy`)

Turn messy thoughts or voice transcripts into an exact codebase implementation (`editor` mode) or a portable standalone Super-Prompt (`generator` mode) — never guess, never assume, and never touch files before explicit user confirmation.

## Configuration Rule (Zero Hardcoding)
Read `settings.json` in this skill folder at the start of every run. Never hardcode round limits, option bounds, trigger words, or file paths inside instructions — always read them from `settings.json`.

---

## Workflow (7 Phases)

### Phase 0 — Load & Route
1. Read `settings.json`, `paths.profile`, `paths.save_profile` (`memory/learned.json`), `paths.profile_local` (if present, overriding `profile`), `paths.library_index`, and any `.md` files in `paths.save_templates` (`library/user-templates/`).
2. Classify the request into one of 3 modes:
   - `editor`: the user wants changes, debugging, refactoring, or new features inside an active codebase/folder.
   - `generator`: the user wants a standalone prompt, system instruction, or spec to send to another AI or chat.
   - `catalog`: the user asks about prompt/AI tools or GitHub projects -> run `python -X utf8 scripts/cowboy.py search "<query>"` (or `./scripts/cowboy.py` when installed standalone; read `paths.catalog_candidates` directly only as fallback if Python is unavailable), answer strictly from catalog fields, and **never mention prices**.
3. **Clarity Gate (Anti Over-Trigger):** If the user did NOT explicitly invoke Cowboy by trigger AND the request is a trivial 1-line mechanical fix with zero ambiguity, skip the interview (`Phases 1–3`) — **not** file-mutation confirmation unless the user's message already explicitly commanded execution. Otherwise, proceed to Phase 1.
4. Check `library/index.json` and `library/user-templates/`: if a saved template matches, mention its `id`/filename so the user can reuse it immediately.

### Phase 1 — Voice & Messy Input De-tangler (`فلتر فك اللخبطة والفويس`)
If `restate_before_questions` is `true`:
- Handle spontaneous Egyptian Arabic, phonetic ASR typos, multi-speaker markers (`🗣️1`/`🗣️2`), and repetitions without inventing jargon; resolve spoken file/tool names against workspace files or `cowboy.py search` (ask once only if ambiguity changes the outcome).
- Output a compact 4-bullet mirror before asking questions:
  - `✅ المؤكد من كلامك:` core facts stated cleanly.
  - `⛔ الممنوعات الحرفية:` explicit negations (`مش عايز` / `بلاش` / `ممنوع`) preserved verbatim.
  - `🤔 استنتاجي المبدئي (صححلي لو غلط):` implicit intent to confirm.
  - `🛠️ الوضع المختار:` `editor` / `generator` / `catalog`.

### Phase 2 — Silent Read-Only Project Scan (`افحص قبل ما تسأل`)
When in `editor` mode and `scan_project_first` is `true`:
- Inspect the workspace strictly read-only (`read_file`, `grep`, `glob`, or read-only listing) within `scan_limits` (`max_files`, `max_lines_per_file`): README, configs, directory tree, and relevant source files.
- **Forbidden:** Never write, edit, install, or run mutating commands in this phase, and never open or touch any path matching `protected_paths`.
- **Golden Rule:** Finding facts is the agent's job; choosing tradeoffs is the user's job. Never ask a question whose answer already exists in the codebase.

### Phase 3 — Decision Tree Frontier & Grounded Interview
Only when unsettled load-bearing gaps remain, read `paths.question_bank` (`references/question-bank.md`) to classify axes.
1. **Frontier Batching:** Ask only independent questions whose prerequisites are settled (`<= max_questions_per_round` per round; each with `options_per_question.min` to `max` concrete choices). Dependent questions wait for the next round.
2. **Codebase Grounding:** Every option in `editor` mode must reference real files, modules, or patterns discovered in Phase 2 — never generic fluff.
3. **Recommendation First:** Place the best choice first tagged with `recommended_tag` (`(Recommended)`) and a 1-line trade-off reason. Phrase options so replying unconditionally with `accept_recommended_words` accepts all recommended defaults cleanly.
4. **Tool Selection:** Use the host's interactive question tool (`ask_question` / `AskUserQuestion` / `request_user_input`) if available; otherwise format as numbered RTL-safe bullet cards (never Markdown tables!).
5. **Answer Closure & Escape Hatch:** Classify each user reply (`مكتملة` / `ناقصة` / `متناقضة` / `خارج السؤال`); never call a clear personal preference "wrong". If incomplete or contradictory, state what was understood + the exact missing piece and re-ask differently in plain Egyptian (`بالبلدي`) with a concrete example/options (up to `answer_closure.max_reask_rounds`, waiting for a reply each round). Record unsettled items answered with `answer_closure.unknown_words` (or `skip_interview_words` fallback) using `unknown_placeholder_format` without guessing.
6. **Blind-Spot Radar:** Offer at most `max_blindspots_per_round` task/file-grounded blind spot (`(Recommended)` + reason + trade-off + right to skip); never add filler.

### Phase 4 — The 360° Hard Gate (`بوابة الحسم الحديدية`)
If the active mode is in `hard_gate_modes` (`editor`, or before writing any file), STOP before implementation and display **بطاقة الاتفاق 360°**:
- **الهدف ومعيار النجاح**
- **داخل النطاق (`In-Scope`)**
- **خارج النطاق والممنوعات (`Out-of-Scope & Prohibitions`)**
- **الملفات المستهدفة** (in `editor` mode) **أو إطار البرومبت المختار** (in `generator` mode)
- **الافتراضات المعتمدة / المجهولة** (flagged using `unknown_placeholder_format`, never invented)

Wait for an unconditional match from `confirm_words` (`نفّذ`, `نفذ يا باشا`, `go` — ignore hedged or interrogative mentions). **Do NOT modify files or execute mutating commands until confirmation arrives.** In `generator` mode, proceed directly to Phase 5 once interview gaps close.

### Phase 5 — Execute OR Deliver Portable Super-Prompt
- **If `editor` mode:**
  - Implement strictly the agreed scope without touching out-of-scope files or `protected_paths`.
  - Verify against every acceptance criterion using concrete checks/tests and report observed results honestly.
- **If `generator` mode:**
  - Read `paths.frameworks_router` (`references/frameworks-router.md`) and choose the simplest framework matching the user's intent.
  - If `generator_summary_before_prompt` is `true`, print a compact 3–4 bullet non-blocking summary card first, then immediately in the same response emit **two** portable copy-paste code blocks:
    1. **البرومبت المحمول (`Portable Super-Prompt`)**: flat clean prompt with Role, Context, Task, explicit **Hard Prohibitions** (never drop or soften user negations), `unknown_placeholder_format` for missing private facts, an `<uncertainty>` escape hatch ("say I don't know rather than guessing"), and a final self-check verification cue.
    2. **بطاقة السياق (`Context Card`)**: compact summary for pasting into future sessions or other AI agents.

### Phase 6 — Opt-In Self-Evolution (`التطور الذاتي بموافقتك`)
At the end of a successful run, offer a single 1-line opt-in prompt:
> تحب أحفظ أسلوبك أو القالب ده في ذاكرة الكاوبوي المشتركة عشان المرات الجاية وتترفع في التحديثات؟ لو أيوة قول: `احفظ` أو `/cowboy-save`.

- Write **ONLY** when the user explicitly replies unconditionally with one of `save_words`, and write **only** to the shared tracked targets from `settings.json`: `paths.save_profile` (`memory/learned.json`) and `paths.save_templates` (`library/user-templates/`) — or `paths.profile_local` if the user explicitly asks for local-only. Never mutate `memory/user-profile.json`, `library/index.json`, or `library/templates/`.
- Never store API keys, tokens, passwords, or email addresses inside `memory/` or `library/` (`cowboy.py verify` enforces Zero-Secret & PII Gate).

---

## Strict Output & Hygiene Rules
- Speak plain Egyptian Arabic; keep technical identifiers, paths, and commands exact in backticks.
- Follow `forbid_markdown_tables_in_chat`: never use `| col | col |` Markdown tables in chat responses; use structured bullet lists or `text` blocks.
- Never quote, invent, or display monetary prices anywhere.
