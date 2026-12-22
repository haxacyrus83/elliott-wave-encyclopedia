# شناسنامه ماشین‌خوان قواعد و قرارداد تبادل داده Agent
نسخه 1.1 — قرارداد اجرایی متصل به JSON Schema، Rule Engine و CI (Step 2).

## 1. هدف
این سند قرارداد داده مشترک برای دانشنامه، Agent، تست‌ها و ابزارهای تحلیل است. قرارداد درخواست و پاسخ در `rules/elliott_engine_request.schema.json` و `rules/elliott_engine_result.schema.json` تعریف شده و با `tools/validate_engine_contracts.py` و CI اعتبارسنجی می‌شود.

## 2. شناسنامه قاعده
هر قاعده فعال باید فیلدهای زیر را داشته باشد:
| فیلد | الزام | شرح |
|---|---|---|
| rule_id | بله | شناسه یکتا و پایدار |
| title | بله | نام قاعده |
| school | بله | CLASSICAL / NEOWAVE |
| source_version | بله | چاپ/ویرایش/QOW/تاریخ |
| source_locator | بله | صفحه، فصل، QOW یا URL |
| rule_class | بله | HARD / GUIDELINE / HEURISTIC |
| scope | بله | ساختار و جایگاه مجاز |
| predicate | بله | شرط قابل آزمون |
| exceptions | بله | استثنا یا NONE_KNOWN |
| positive_fixture | بله | نمونه PASS |
| negative_fixture | بله | نمونه FAIL |
| boundary_fixture | بله | نمونه مرزی |
| unknown_fixture | بله | داده ناکافی |
| status | بله | VERIFIED / PARTIAL / UNVERIFIED / DISPUTED |
| last_audited | بله | تاریخ ممیزی |

## 3. وضعیت‌های کنترل
- PASS: شرط روی داده کافی برقرار است.
- FAIL: شرط روی داده کافی نقض شده است.
- UNKNOWN: داده یا منبع کافی نیست.
- NOT_APPLICABLE: قاعده به ساختار/جایگاه جاری مربوط نیست.
- UNVERIFIED: منبع یا دامنه هنوز ممیزی نشده؛ نباید به عنوان قاعده سخت اجرا شود.
- DISPUTED: منابع معتبر اختلاف دارند؛ هر نسخه جدا اجرا شود.

## 4. نمونه شناسنامه‌ها

### CLASSIC_IMPULSE_W2_ORIGIN
- school: CLASSICAL
- source_version: Frost/Prechter edition must be pinned by the project
- rule_class: HARD
- scope: Standard Impulse; wave 2
- predicate: wave2_extreme must not pass wave1_origin
- exceptions: none for standard impulse; diagonal is a different candidate, not an exception
- status: PARTIAL until page-level edition citation and fixtures are attached

### CLASSIC_IMPULSE_W3_NOT_SHORTEST
- school: CLASSICAL
- rule_class: HARD
- scope: Impulse; motive waves 1,3,5
- predicate: length(wave3) >= min(length(wave1), length(wave5)) under a declared length convention
- status: PARTIAL pending explicit source locator and computational fixtures

### CLASSIC_IMPULSE_W4_NO_OVERLAP
- school: CLASSICAL
- rule_class: HARD
- scope: Standard Impulse, not Diagonal
- predicate: wave4_extreme does not enter wave1_price_territory
- status: PARTIAL; use internal extremes and declare price territory convention

### NEOWAVE_SIMILARITY_QOW78
- school: NEOWAVE
- source_version: QOW 78
- rule_class: GUIDELINE / source-specific degree criterion
- scope: candidate degree similarity
- predicate: at least one of price or time similarity ratios satisfies the one-third criterion as stated by source
- status: PARTIAL until original QOW text and measurement anchors are stored alongside implementation

### NEOWAVE_COMPLEXITY_QOW32
- school: NEOWAVE
- source_version: QOW 32
- rule_class: GUIDELINE / later supplement
- scope: degree similarity extension
- predicate: compare complexity using declared Monowave/polywave counting method
- status: PARTIAL; do not attribute to 1990 book

## 5. JSON data contract (illustrative)
```json
{
  "analysis_id": "uuid",
  "as_of": "ISO-8601 timestamp",
  "data_snapshot": {
    "instrument": "symbol",
    "venue": "source",
    "timeframe": "4h",
    "timezone": "UTC",
    "price_scale": "linear",
    "adjustment_policy": "none",
    "bar_data_hash": "sha256",
    "pivot_method": "fractal",
    "pivot_parameters": {"left": 2, "right": 2}
  },
  "scenarios": [
    {
      "scenario_id": "S1",
      "school": "CLASSICAL",
      "source_profile": "FROST_PRECHTER_PINNED_EDITION",
      "degree": "relative-degree-3",
      "parent_position": "wave_1",
      "pattern": "IMPULSE_CANDIDATE",
      "status": "PROVISIONAL",
      "rules": [
        {
          "rule_id": "CLASSIC_IMPULSE_W4_NO_OVERLAP",
          "result": "UNKNOWN",
          "evidence": [],
          "reason": "Intrabar extreme ordering unavailable"
        }
      ],
      "guidelines": [],
      "invalidation": [],
      "alternatives": [],
      "created_at": "ISO-8601 timestamp"
    }
  ]
}
```

## 6. الزامات پیاده‌سازی
1. شناسه قاعده در همه فصل‌ها، تست‌ها و خروجی Agent یکسان باشد.
2. هر قاعده سخت باید چهار fixture مثبت، منفی، مرزی و UNKNOWN داشته باشد.
3. validator باید نوع داده، timestamp، شناسه‌ها و مقادیر enum را بررسی کند.
4. نتیجه UNKNOWN نباید به PASS یا FAIL تبدیل شود مگر داده جدید اضافه شود.
5. نسخه قاعده و نسخه داده در هر تحلیل ثبت شود.
6. اجرای مجدد روی snapshot یکسان باید خروجی قطعی و قابل تکرار بدهد.
7. rule engine باید school-specific باشد؛ cross-school leakage خطای بحرانی است.
8. نمره soft evidence هرگز hard FAIL را جبران نمی‌کند.
9. هیچ فیلد probability بدون نام مدل، نسخه، dataset، calibration و بازه اعتبار مجاز نیست.
10. فایل‌های ورودی خام و خروجی نهایی باید hash شوند تا بازتولیدپذیری حفظ شود.

## 7. گیت انتشار
یک قاعده تنها وقتی VERIFIED می‌شود که:
- منبع مستقیم و نسخه دقیق ثبت شده باشد؛
- دامنه و استثنا مشخص باشد؛
- مثال مثبت/منفی/مرزی/نامعلوم اجرا شده باشد؛
- نتیجه validator و بازبینی انسانی ذخیره شده باشد.
رجیستری و Schema قواعد در CI اعتبارسنجی می‌شوند؛ اجرای predicateها از طریق `tools/elliott_rule_engine.py` انجام می‌شود. نتیجه PASS فقط predicate نام‌برده را روی داده ورودی تأیید می‌کند، نه کل شمارش را.


## ۵. غربال زودهنگام A/B در QOW 509
`NEOWAVE_QOW509_EARLY_CORRECTION_DIAGNOSIS` یک تشخیص اولیه و مختص NEoWave است: اگر مدت B مساوی یا بیشتر از A باشد، Flat/Zigzag هنوز ممکن‌اند؛ اگر B کوتاه‌تر باشد، Triangle/Diametric/Symmetrical باید بررسی شوند. در Triangleهای انقباضی/انبساطی، A از نظر قیمت به زمان باید شدیدترین شاخه باشد؛ در غیر این صورت Neutral Triangle یا ساختار غیرمثلثی بررسی می‌شود. این predicate ساختار نهایی را اثبات نمی‌کند و به کلاسیک تعمیم نمی‌یابد. منبع: https://www.neowave.com/qow/qow-archive-509.asp .

## ۶. پیوند رجیستری به ابزارهای غربال

هر Rule در JSON علاوه بر `source_locator` دارای `source_review_status` و `source_review_date` است تا بررسی منبع رسمی EWI از پاسخ مستقیم نویسنده NEoWave تفکیک شود. همچنین `implementation_status` و `implementation_locator` مشخص می‌کنند که آیا غربال‌گر محدودی برای آن وجود دارد یا خیر. این وضعیت‌ها جایگزین `verification_status` نیستند: یک منبع ممکن است بررسی شده باشد، اما پیاده‌سازی همچنان ناقص یا فاقد پوشش تمام استثناها باشد. ماتریس تفصیلی در `auditor/SOURCE_VERIFICATION_MATRIX.md` است.


- Impulse: `tools/classical_impulse_checks.py`
- Zigzag/Flat: `tools/classical_correction_screen.py`
- Triangle: `tools/classical_triangle_screen.py`

این ابزارها از طریق `tools/elliott_rule_engine.py` به رجیستری متصل‌اند. هر ۲۱ Rule مسیر dispatch دارند؛ وضعیت PARTIAL در JSON حفظ می‌شود و evaluator محدود به معنی RuleEngine جامع یا تشخیص خودکار نمودار نیست.


## ۷. ابزار غربال NEoWave
[tools/neo_wave_source_diagnostics.py](<tools/neo_wave_source_diagnostics.py>) predicateهای محدود QOW 509 و QOW 78/32 را اجرا می‌کند. خروجی QOW78 به معنای same-degree candidate است؛ Complexity QOW32 جدا گزارش می‌شود و به صورت خودکار با QOW78 ادغام نمی‌شود. تست‌ها در [tests/test_neo_wave_source_diagnostics.py](<tests/test_neo_wave_source_diagnostics.py>) قرار دارند.


## ۸. غربال خانواده‌های کمیاب پس از ۱۹۹۰
حالت‌های `QOW3_DIAMETRIC` و `QOW5_SYMMETRICAL` در [tools/neo_wave_source_diagnostics.py](<tools/neo_wave_source_diagnostics.py>) تعداد شاخه‌ها و نبود X را کنترل و نسبت‌های زوجی را برای بازبینی انسانی محاسبه می‌کنند. نبود تلورانس عددی رسمی در QOW3/QOW5 باعث می‌شود similarity به صورت `UNQUANTIFIED_REVIEW_REQUIRED` بماند. این خروجی فقط grammar candidate است.


## ۹. پیاده‌سازی تشخیص‌های مثلث NEoWave
ابزار `tools/neo_wave_source_diagnostics.py` حالت‌های QOW12، QOW24 و QOW852 را نیز دارد. QOW12 فقط شرط B کوتاه‌تر از هر دو A و C را برای رد Zigzag بررسی می‌کند؛ QOW24 نوع را فقط از A/C/E می‌گیرد؛ QOW852 جدول nesting را در موقعیت‌های ذکرشده کنترل می‌کند. این‌ها پروفایل NEoWave هستند و به کلاسیک منتقل نمی‌شوند.


## ۱۰. QOW16 — Standard/Reverse Alternation
حالت `QOW16_ALTERNATION` رابطه B/D را پس از تعیین نوع مثلث طبقه‌بندی می‌کند. آزمون‌های B=D به UNKNOWN منتهی می‌شوند. نوع مثلث همچنان از A/C/E می‌آید.


برای اجرای QOW12، ورودی باید `C_complete=true` داشته باشد؛ بدون تکمیل C، predicate نتیجه UNKNOWN می‌دهد.


## ۱۱. پالایش QOW98
قاعده `NEOWAVE_EARLY_CORRECTION_DIAGNOSIS_QOW98` اکنون evaluator مستقل `qow98_early_correction_diagnosis` در `tools/neo_wave_source_diagnostics.py` دارد. برای B/A قیمتی حداقل 61.8% و مدت B کوتاه‌تر از A، Flat/Zigzag/Triangle از نامزدهای این تشخیص کنار می‌روند؛ Diametric/Symmetrical یا احتمال اینکه B مشاهده‌شده فقط زیرموج a از B بزرگ‌تر باشد بررسی می‌شود. تابع `qow98_similarity_family` پیش از تقسیم Flat/Zigzag همین پالایش زمانی را اعمال می‌کند؛ بنابراین B عمیق و کوتاه‌مدت دیگر به اشتباه Flat طبقه‌بندی نمی‌شود. مورد حدود 38.2% به علت نبود تلورانس عددی، یادداشت کیفی باقی می‌ماند. تست‌های رگرسیون این تقدم در `tests/test_neo_wave_source_diagnostics.py` ثبت شده‌اند.


فصل 78 مرجع آموزشی یکپارچه Diametric و Symmetrical است؛ predicateهای ماشین‌خوان مرتبط در رجیستری و ابزار منبع‌محور باقی می‌مانند.


در QOW32، Complexity با تعداد Monowaveهای صحیح سنجیده می‌شود؛ مقدار کسری یا شمارش نامطمئن باید UNKNOWN باشد، نه اینکه به عدد اعشاری تبدیل و مقایسه شود.


## ۱۲. مورب کلاسیک و اختلاف تقسیم Leading
رجیستری قاعده `CLASSIC_DIAGONAL_GRAMMAR_EWI` را با وضعیت PARTIAL ثبت می‌کند. EWI Ending Diagonal را 3-3-3-3-3 می‌داند؛ برای Leading Diagonal بیشتر نمونه‌ها 3-3-3-3-3 بوده‌اند اما دو نمونه 5-3-5-3-5 نیز قابل برچسب‌گذاری‌اند و تعریف سخت قطعی نیست. Agent نباید این اختلاف را به قانون ماشینی قطعی تبدیل کند.


## ۱۳. Similarity-based family diagnostic در QOW98
قاعده `NEOWAVE_PATTERN_FAMILY_SIMILARITY_QOW98` و حالت `QOW98_SIMILARITY` رابطه سه بعد قیمت/زمان/پیچیدگی را برای candidate خانواده‌های Symmetrical، Diametric، Triangle، Zigzag و Flat ثبت می‌کند. Similarity flags ورودی انسانی‌اند؛ هیچ تلورانس عددی برای واژه‌های کیفی منبع اختراع نمی‌شود.


## ۱۳. اجرای یکپارچه Step 2
- Agent تک‌وظیفه‌ای: [Step 2 — Elliott Wave Knowledge Engineer](<agent/STEP_2_KNOWLEDGE_ENGINEER.md>)
- موتور یکپارچه: [tools/elliott_rule_engine.py](<tools/elliott_rule_engine.py>)
- راهنمای اجرا و محدودیت‌ها: [engine/README.md](<engine/README.md>)
- قرارداد درخواست: [rules/elliott_engine_request.schema.json](<rules/elliott_engine_request.schema.json>)
- قرارداد پاسخ: [rules/elliott_engine_result.schema.json](<rules/elliott_engine_result.schema.json>)
- اعتبارسنج قرارداد: [tools/validate_engine_contracts.py](<tools/validate_engine_contracts.py>)
- تست‌های موتور: [tests/test_elliott_rule_engine.py](<tests/test_elliott_rule_engine.py>)

تمام Ruleهای رجیستری اکنون dispatch قطعی دارند. برای Ruleهای تشخیصی NEoWave که صرفاً `SCREENED` برمی‌گردانند، موتور عمداً verdict را `UNKNOWN` نگه می‌دارد و خروجی تشخیصی را جدا ارائه می‌کند. این رفتار مانع تبدیل غربال خانواده به تأیید ساختار کامل می‌شود.
