# گزارش تحویل Step 2 — Elliott Wave Knowledge Engineer Agent

- **Branch:** `agent/step-2-knowledge-engineer`
- **Scope:** ساخت لایه Rule Engine یکپارچه، قراردادهای داده، evaluatorهای محدود، تست و CI
- **وضعیت پیاده‌سازی:** COMPLETE در دامنه Step 2
- **وضعیت علمی رجیستری:** PARTIAL — عمداً حفظ شده؛ هیچ قاعده‌ای به VERIFIED ارتقا نیافته است.
- **تاریخ:** 2026-12-22

## 1. خروجی‌های تحویل‌شده

1. موتور deterministic و نسخه‌دار `tools/elliott_rule_engine.py` ساخته شد.
2. هر ۲۱ Rule رجیستری به یک dispatch path متصل شد.
3. evaluator محدود مورب کلاسیک ساخته و به رجیستری وصل شد.
4. Schema مستقل درخواست و پاسخ تعریف شد.
5. CLI و نمونه JSON اجرایی اضافه شد.
6. تست‌های یکپارچه Engine و تست‌های مستقل Diagonal اضافه شدند.
7. CI برای اعتبارسنجی request/response، اجرای نمونه، رجیستری، لینک‌ها و تمام تست‌ها گسترش یافت.
8. قرارداد فصل 73، README، راهنمای اجرا، ماتریس منابع و شرح Agent تک‌وظیفه‌ای به‌روزرسانی شدند.

## 2. پوشش Rule Engine

| گروه | تعداد Rule | روش |
|---|---:|---|
| Standard Impulse | 7 | استخراج نتیجه predicateهای هندسی از evaluator موجود |
| Zigzag / Flat | 2 | غربال هندسه A/B/C و برچسب subdivision ورودی |
| Diagonal | 1 | evaluator جدید برای جایگاه، overlap، wave 3 و گونه‌های subdivision مستند EWI |
| NEoWave | 11 | dispatch به QOW-specific evaluators و diagnostics |
| **جمع** | **21** | **تمام Ruleها مسیر dispatch دارند** |

رجیستری اکنون برای هر ۲۱ قاعده `LIMITED_SCREEN_IMPLEMENTED` دارد. این عبارت به معنی موتور کامل همه ساختارها، درجات، استثناها یا تشخیص خودکار زیرموج‌ها نیست.

## 3. قواعد طراحی و محافظت

- اجرای Classical و NEoWave با فیلد `school` از هم جداست؛ درخواست cross-school به `NOT_APPLICABLE` می‌رسد.
- وضعیت‌های مجاز خروجی فقط PASS، FAIL، UNKNOWN و NOT_APPLICABLE هستند.
- داده ناکافی، منبع مبهم یا ساختار ناقص به UNKNOWN می‌رسد.
- تشخیص‌های NEoWave با وضعیت داخلی SCREENED به‌اشتباه PASS نمی‌شوند؛ جزئیات آن‌ها در `diagnostic` باقی می‌ماند و verdict قاعده UNKNOWN است.
- وضعیت `verification_status=PARTIAL` و منبع/نسخه قاعده در خروجی حفظ می‌شود.
- ورودی و رجیستری SHA-256 می‌گیرند تا اجرای تکراری روی داده و رجیستری یکسان قابل مقایسه باشد.
- هیچ احتمال، درصد اطمینان، سیگنال یا دستور معامله تولید نمی‌شود.

## 4. فایل‌های کلیدی

- `tools/elliott_rule_engine.py` — موتور و CLI
- `tools/classical_diagonal_screen.py` — غربال‌گر Diagonal
- `rules/elliott_engine_request.schema.json` — قرارداد ورودی
- `rules/elliott_engine_result.schema.json` — قرارداد خروجی
- `tools/validate_engine_contracts.py` — اعتبارسنجی Schema و اجرای نمونه
- `examples/engine_request_neowave_qow12.json` — نمونه قابل اجرا
- `tests/test_elliott_rule_engine.py` — تست یکپارچه dispatch، جداسازی مکتب، hash و UNKNOWN
- `tests/test_classical_diagonal_screen.py` — تست‌های Leading/Ending Diagonal
- `agent/STEP_2_KNOWLEDGE_ENGINEER.md` — شرح Agent و مرز وظایف
- `engine/README.md` — راهنمای اجرا و محدودیت‌ها

## 5. CI و آزمون

آخرین CI تأییدشده پیش از ثبت این گزارش: **run 309 — SUCCESS**، commit `a6903bc82a8a9409ac5499f4bd452e9b31d1b4dc`.

- JSON Schema رجیستری: PASS
- اعتبارسنجی metadata و ۲۱ Rule: PASS
- Schema درخواست/پاسخ Engine و اجرای نمونه: PASS
- لینک‌های داخلی Markdown: PASS
- Python unit tests: **145 passed**

نمونه ورودی پس از این CI به حالت QOW12 غیرردشده تغییر کرده است؛ CI نهایی این نسخه نمونه در اجرای بعدی باید تأیید شود.

## 6. محدودیت‌های صریح

- این موتور نمودار یا داده زنده دریافت نمی‌کند؛ pivot discovery و subwave labeling بیرون از دامنه آن هستند.
- Impulse، Zigzag/Flat و Diagonal فقط predicateهای مشخص‌شده را غربال می‌کنند؛ PASS مساوی اثبات شمارش کامل نیست.
- برای QOW3/QOW5 و بعضی QOWهای تشخیصی، به علت نبود تلورانس عددی عمومی، خروجی diagnostic و verdict=UNKNOWN حفظ می‌شود.
- کلاسیک Triangle utility موجود است، اما در رجیستری ۲۱ قاعده‌ای Rule ID متناظر ندارد؛ بنابراین به‌عنوان قاعده جدید جعل نشده است.
- هر ۲۱ قاعده هنوز `verification_status=PARTIAL` دارند. Step 2 این وضعیت علمی را تغییر نداده است.
- اعتبارسنجی تجربی، آزمون خارج از نمونه و کالیبراسیون احتمال در Step 2 انجام نشده است.

## 7. حکم تحویل

**Step 2 از نظر ساخت Rule Engine، قراردادهای داده، dispatch، تست و CI تکمیل شده است.** لایه آماده است تا Agentهای بعدی آن را برای تحلیل شمارش‌های ساختاریِ از پیش برچسب‌خورده مصرف کنند. این خروجی هنوز یک Live Market Master Analyst یا Chart Recognition Agent نیست.
