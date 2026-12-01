# مصفوفة التريكات الهندسية المدمجة (`Trick Lineage Matrix`)

توثّق هذه المصفوفة كيف تم دمج أفضل الأفكار من أقوى المشاريع والمواقع الحية المفتوحة والمغلقة لبناء `prompt-cowboy` بدون اختراع من الصفر:

- **1. حلقة المنتج الكاملة (`scope -> ask -> show -> go -> save`):**
  - *المصدر:* `Prompt Cowboy` (`promptcowboy.ai/docs`)
  - *التطبيق عندنا:* التحقق من المكتبة أولاً + سؤال النواقص فقط + بوابة التوقف قبل التنفيذ + حفظ القالب والذاكرة بموافقة المستخدم.

- **2. فك لخبطة الكلام العفوي وتفريغ الفويس (`De-tangling`):**
  - *المصدر:* `AudioPen` + `mrinalwadhwa/unramble` + ميتا-برومبت استخراج المقصود
  - *التطبيق عندنا:* Phase 1 تفصل المؤكد عن الاستنتاج وتصحح أخطاء الإملاء السمعي في سطور قصيرة قبل أي سؤال.

- **3. الفحص الصامت للمشروع قبل السؤال (`Research Before Asking`):**
  - *المصدر:* `severity1/claude-code-prompt-improver` + `obra/superpowers`
  - *التطبيق عندنا:* Phase 2 تمسح الكود والملفات `Read-Only` وتبني الاختيارات من المسارات الفعلية ولا تسأل أبداً عن حقيقة موجودة في المشروع.

- **4. جبهة شجرة القرارات (`Decision Tree Frontier`):**
  - *المصدر:* `mattpocock/skills` (`grill-me` / `grilling`)
  - *التطبيق عندنا:* Phase 3 تجمع الأسئلة المستقلة فقط في كل جولة، وتؤجل الأسئلة المعتمدة على إجابة مفتوحة للجولة التالية، وتصيغ الاختيار الموصى به بحيث تقبله كلمة تأكيد واحدة.

- **5. توقّع الإجابة ونموذج تفضيلات المستخدم (`User Decision Model`):**
  - *المصدر:* `usetemi/skills` (`ask-clarifying-questions`)
  - *التطبيق عندنا:* وضع `(Recommended)` أولاً مع سبب المقايضة، وحفظ تفضيلات الحسم المتعلّمة في `memory/learned.json` (ومساحة القوالب `library/user-templates/`) بموافقة المستخدم، مع إبقاء `memory/user-profile.json` لافتراضيات القراءة فقط.

- **6. توجيه أطر البرومبت وصيانة الممنوعات (`Intent-to-Framework + Zero Invention`):**
  - *المصدر:* `ckelsoe/prompt-architect` + `Heiwa-sec/prompt-smith`
  - *التطبيق عندنا:* `frameworks-router.md` مع `[مطلوب تحديده]` + `<uncertainty>` + جملة المراجعة الذاتية + حماية الممنوعات من التخفيف.

- **7. فصل النطاق وحراسة الاختبارات (`Spec-to-Seams`):**
  - *المصدر:* `mattpocock/skills` (`to-spec`) + `github/spec-kit`
  - *التطبيق عندنا:* بطاقة الاتفاق 360° في Phase 4 تُجبر على كتابة `Out-of-Scope` ومعايير القبول قبل كتابة سطر كود واحد.

- **8. المكتبة المحلية المستقلة بدون خادم (`Local Portable Library`):**
  - *المصدر:* `voyager-crew/voyager` + `sevenreasons/promptcat` + `microsoft/prompty`
  - *التطبيق عندنا:* مجلد `library/` محلي مع فهرس JSON خفيف وقوالب Markdown قابلة للنقل والنسخ أو التطوير الذاتي.

- **9. التوافق المدمج مع أوامر المضيفين (`Native Host Adapters`):**
  - *المصدر:* توثيق Antigravity الرسمي (`/plan` و`/grill-me` وتفعيل المهارات تلقائياً كـ `/prompt-cowboy`) ووثائق OpenCode وClaude `commands/`
  - *التطبيق عندنا:* إبقاء `SKILL.md` نقياً بالمعيار الثلاثي، وعزل محوّلات الأوامر الاختيارية (`/cowboy` و`/cowboy-save`) في `commands/` لمنصات OpenCode وClaude دون تكرار التعليمات.

---

### تصنيف قوة الأدلة للمصادر المدمجة
- **مراجع قياسية واسعة الاعتماد (`High-Adoption OSS`):** `mattpocock/skills`، `obra/superpowers`، `github/spec-kit`، `microsoft/prompty`، `severity1/claude-code-prompt-improver` (واستقصاء `promptfoo`).
- **تجارب وأنماط مجتمعية خفيفة (`Community Prototypes`):** `usetemi/skills`، `Heiwa-sec/prompt-smith`، `sevenreasons/promptcat` (أُخذت منها الفكرة الهندسية المحددة فقط مع إخضاعها لاختباراتنا المحلية).
