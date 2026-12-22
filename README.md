# دانشنامه جامع امواج الیوت و NEoWave
مرجع فارسی آموزشی، پژوهشی و فنی برای ساخت و ارزیابی Agent متخصص تحلیل ساختاری موج.

## نقطه شروع
- **[فصل ۰۱: مبانی، دامنه و روش مطالعه](<01 - Foundations, Scope and Study Method.md>)** — نقطه شروع سیلابس و قرارداد روش‌شناختی.
- **[دانشنامه پیوسته فارسی](<Elliott Wave Encyclopedia FA.md>)** — مبانی، ساختارهای کلاسیک، اندازه‌گیری، روش شمارش، استدلال و پیوست یکپارچه NEoWave.
- **[فهرست کامل ۷۸ فصل شماره‌گذاری‌شده و سیلابس دانشگاهی](<00 - Master Index.md>)** — مسیر مطالعه و پیش‌نیازها.
- **[چارچوب صلاحیت و استاندارد دانشگاهی Agent](<57 - Academic Quality and Agent Competency Framework.md>)**
- **[پرامپت سیستم Agent استاد الیوت](<76 - Master Elliott Agent System Prompt FA.md>)**

## هسته نظری
- [Impulse و قواعد سخت](<04 - Impulse Wave Mastery.md>)؛ [Diagonal](<05 - Diagonal Wave Mastery.md>)؛ [Extension و Truncation](<42 - Extensions, Truncations and Failure Patterns.md>)
- [Zigzag، Flat و Correction](<06 - Corrective Wave Mastery.md>)؛ [Complex Corrections](<07 - Complex Corrections.md>)؛ [Triangle کلاسیک](<38 - Triangle Structures.md>)
- [درجه و ساختار چندلایه](<09 - Wave Degrees and Fractals.md>)؛ [Fibonacci](<40 - Fibonacci Measurement Framework.md>)؛ [Channeling](<41 - Elliott Channeling Methods.md>)؛ [زمان موج](<44 - Wave Time and Duration.md>)
- [تشخیص افتراقی](<12 - Differential Pattern Diagnosis.md>)؛ [شمارش جایگزین و ابطال](<48 - Alternative Counts and Invalidation.md>)؛ [سلسله‌مراتب قواعد](<49 - Rule Hierarchy and Evidence.md>)

## NEoWave — منبع و نسخه مستقل
- [یادداشت‌های منبع‌محور NEoWave](<51 - NEoWave Advanced Source Notes.md>)
- [Terminal و Extension](<55 - NEoWave Terminal and Extension.md>)؛ [Confirmation Logic](<56 - NEoWave Confirmation Logic.md>)
- [ممیزی فصل ۳: Retracement و Position Indicators](<58 - NEoWave Chapter 3 Retracement Audit.md>) و [فصل ۷: Compaction](<59 - NEoWave Chapter 7 Compaction and Complexity Audit.md>)
- [فصل ۱۰: Power Ratings](<60 - NEoWave Chapter 10 Power Ratings Audit.md>)؛ [فصل ۶: Post-Constructive Confirmation](<61 - NEoWave Chapter 6 Post-Constructive Confirmation Audit.md>)
- [فصل ۸: Complex Waves و X-wave](<63 - NEoWave Chapter 8 Complex Waves Audit.md>)؛ [فصل ۹: Extensions](<64 - NEoWave Chapter 9 Basic Extensions and Exception Logic.md>)
- [فصل ۱۱: Progress Labels](<65 - NEoWave Chapter 11 Advanced Progress Labels Audit.md>)؛ [فصل ۱۲: Missing Waves و Reverse Logic](<66 - NEoWave Chapter 12 Logic, Missing Waves and Pattern Mimicry.md>)
- [Similarity، Supplemental Price/Time و حدود X-wave](<67 - NEoWave Similarity, Supplemental Price-Time and X-Wave Limits.md>)
- **[طبقه‌بندی NEoWave Triangle، Neutral و Reverse Alternation](<77 - NEoWave Triangle Taxonomy and Neutral Variations.md>)**

## معماری و پذیرش Agent
- [پروتکل نهایی ممیزی و پذیرش](<68 - Final Encyclopedia Validation and Agent Acceptance Protocol.md>)
- [دستور زبان ساختاری و ماتریس تشخیص](<69 - Integrated Pattern Grammar and Diagnostic Matrix.md>)
- [معماری استدلال Agent](<70 - Master Elliott Agent Reasoning Architecture.md>)
- [بانک آزمون تخصصی](<71 - Master Agent Benchmark and Test Bank.md>)
- [پرونده‌های حل‌شده](<72 - Advanced Worked Casebook.md>)
- [قرارداد داده و رجیستری ماشین‌خوان](<73 - Machine-Readable Rule Registry and Agent Data Contract.md>)
- [مهندسی داده و Data Quality Gate](<74 - Market Data Engineering and Integrity Protocol.md>)
- [اعتبارسنجی تجربی و کالیبراسیون احتمال](<75 - Empirical Validation and Probability Calibration.md>)

## Step 2 — Knowledge Engineer و Rule Engine
- [گزارش تحویل Step 2](<engine/STEP_2_REPORT_FA.md>)
- [تعریف Agent تک‌وظیفه‌ای Step 2](<agent/STEP_2_KNOWLEDGE_ENGINEER.md>)
- [موتور یکپارچه و راهنمای اجرا](<engine/README.md>)؛ [کد Rule Engine](<tools/elliott_rule_engine.py>)
- [Evaluator مورب کلاسیک](<tools/classical_diagonal_screen.py>)؛ [تست‌ها](<tests/test_classical_diagonal_screen.py>)
- [قرارداد درخواست](<rules/elliott_engine_request.schema.json>)؛ [قرارداد پاسخ](<rules/elliott_engine_result.schema.json>)
- [نمونه درخواست اجرایی](<examples/engine_request_neowave_qow12.json>)؛ [اعتبارسنج قرارداد](<tools/validate_engine_contracts.py>)
- [تست یکپارچه Rule Engine](<tests/test_elliott_rule_engine.py>)

## ابزارهای محدود و تست‌ها
- [ارزیاب پنج قانون هندسی Impulse](<tools/classical_impulse_checks.py>) — [تست‌ها](<tests/test_classical_impulse_checks.py>)
- [غربال Zigzag و Flat](<tools/classical_correction_screen.py>) — [تست‌ها](<tests/test_classical_correction_screen.py>)
- [غربال هندسه مثلث کلاسیک](<tools/classical_triangle_screen.py>) — [تست‌ها](<tests/test_classical_triangle_screen.py>)
- [گیت یکپارچگی OHLCV](<tools/ohlcv_integrity_gate.py>) — [تست‌ها](<tests/test_ohlcv_integrity_gate.py>)
- [QOW98 similarity-family: Symmetrical/Diametric/Triangle/Zigzag/Flat candidate](<tools/neo_wave_source_diagnostics.py>) — [تست‌ها](<tests/test_neo_wave_source_diagnostics.py>)
- [تشخیص‌های محدود NEoWave: QOW 3/5/12/16/24/32/78/98/509/852](<tools/neo_wave_source_diagnostics.py>) — [تست‌ها](<tests/test_neo_wave_source_diagnostics.py>)
- [اعتبارسنج پیوندهای داخلی Markdown](<tools/validate_internal_links.py>) — [تست‌ها](<tests/test_validate_internal_links.py>)
- [JSON Schema](<rules/elliott_rules.schema.json>)؛ [رجیستری ۲۱ قاعده](<rules/elliott_rules.v1.json>)؛ [اعتبارسنج Schema](<tools/validate_rule_schema.py>)؛ [اعتبارسنج metadata](<tools/validate_rule_registry.py>)
- [ماتریس بازبینی منبع و پوشش evaluatorها](<auditor/SOURCE_VERIFICATION_MATRIX.md>)؛ [گزارش ممیزی Step 1](<auditor/ENCYCLOPEDIA_AUDIT_REPORT_FA.md>)؛ [تست یکپارچگی ممیزی](<tests/test_repository_audit_integrity.py>)

## اعتبارسنجی خودکار
Step 2، CI علاوه بر Schema رجیستری، metadata، لینک‌های داخلی و تست‌های واحد، قراردادهای ورودی/خروجی Rule Engine و اجرای نمونه واقعی را نیز اعتبارسنجی می‌کند. نتیجه CI این شاخه باید پس از پایان اجرای GitHub Actions در همین بخش ثبت شود.

این نتیجه فقط صحت ساختار رجیستری، قراردادها و رفتار تست‌شده evaluatorها را نشان می‌دهد؛ به معنی ممیزی کامل تمام قواعد نظری، تأیید تمام منابع کتابی، تشخیص خودکار نمودار یا اثبات قدرت پیش‌بینی و سودآوری نظریه نیست. وضعیت هر قاعده در رجیستری و فصل 68 حفظ می‌شود. در نبود منبع، داده یا ترتیب زمانی کافی، Agent باید UNKNOWN بدهد.

## منابع
[کتابشناسی و منابع اولیه کلاسیک و NEoWave](<28 - References and Bibliography.md>)؛ [دفتر ثبت منبع و وضعیت ممیزی](<54 - Source Register and Curriculum Addendum.md>).

آثار کتابی دارای حق نشر در مخزن بازنشر نشده‌اند؛ اسناد حاضر خلاصه و بازآرایی آموزشی با ارجاع به منابع هستند.

- **[Diametric و Symmetrical در NEoWave](<78 - NEoWave Diametric and Symmetrical Structures.md>)** — دستور زبان ۷/۹ شاخه، تمایز از Triangle و مرزهای منبع.
