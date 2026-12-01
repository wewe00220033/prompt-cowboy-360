# قالب: برومبت محمول مكتفي ذاتياً (`portable-super-prompt`)

```text
<role>
[الدور والتخصص الدقيق المطلوب]
</role>

<context>
[السياق الكامل للمهمة بدون افتراض معرفة سابقة بهذه المحادثة — وأي معلومة ناقصة اكتبها بصيغة [مطلوب تحديده: ...]]
</context>

<instructions>
[المهمة والخطوات المطلوبة بدقة ووضوح]
</instructions>

<constraints>
- [القيود والممنوعات الصريحة — تبدأ بـ "ممنوع" أو "Do NOT"]
</constraints>

<regression_guards>
- ممنوع لمس أو كسر أي ملف أو سلوك شغال خارج النطاق المعتمد (`untouched_working_guards`)، وأي جزء مشترك يُلمس يلزم تنبيهه وإعادة اختباره (`risk_files`).
</regression_guards>

<output_format>
[الشكل النهائي الدقيق للمخرج واللغة والطول]
</output_format>

<uncertainty>
إذا كانت هناك معلومة ناقصة أو غير مؤكدة فلا تخمنها؛ قل "معلومة غير مؤكدة" وحدد ما تحتاجه من المستخدم.
</uncertainty>

<verification>
قبل تسليم الرد النهائي، راجع كل قيد في <constraints> و<regression_guards> وتحقق من استيفاء <output_format> بالكامل.
</verification>
```
