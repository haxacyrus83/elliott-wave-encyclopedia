# معماری استدلال و موتور تحلیل Agent استاد الیوت
نسخه 1.0 — مشخصات اجرایی مستقل از پلتفرم

## ۱. هدف و مرز سامانه
عامل باید تحلیلگر ساختاری باشد: داده را دریافت کند، نقاط چرخش و ساختارهای کاندید را استخراج کند، قواعد هر مکتب را جدا اجرا کند، شمارش‌های جایگزین را حفظ کند و خروجی قابل ممیزی تولید کند. این مشخصات به معنی اتصال خودکار به بازار، اجرای معامله یا اثبات سودآوری نیست.

## ۲. معماری لایه‌ای

### لایه A — Data Adapter
ورودی‌ها:
- instrument، venue، asset class و نوع بازار (spot، futures، perpetual، index، FX و غیره)
- OHLCV خام با timestamp و timezone
- timeframe، session calendar، تعدیلات شرکتی، قرارداد پیوسته و روش roll
- داده ریزتر اختیاری برای ترتیب درون کندل
- مقیاس تحلیل: linear یا logarithmic

کنترل‌ها:
1. timestamp تکراری، کندل ناقص، gap و داده خارج از ترتیب را تشخیص بده.
2. قیمت نامعتبر، حجم منفی، OHLC ناسازگار و sessionهای نامشخص را علامت بزن.
3. هیچ کندلی را بدون ثبت روش پاک‌سازی حذف یا بازسازی نکن.
4. زمان رویداد، زمان انتشار داده و زمان دسترسی عامل را جدا نگه دار.

### لایه B — Pivot Engine
روش pivot باید پارامتری و نسخه‌دار باشد. گزینه‌ها می‌توانند swing-threshold، fractal، ATR-based یا روش کاربر باشند؛ هیچ‌کدام حقیقت موج نیستند.
برای هر pivot ذخیره کن:
`pivot_time`, `pivot_price`, `pivot_type`, `detection_time`, `confirmation_delay`, `algorithm`, `parameters`, `source_bars`.
Pivot که با داده آینده تایید شده، در backtest فقط از detection_time به بعد قابل استفاده است.

### لایه C — Monowave / Polywave Builder
1. پیوت‌های متوالی را به Monowave تبدیل کن.
2. جهت، پوشش قیمت، مدت، تعداد کندل و افراط‌های درونی را ثبت کن.
3. گروه‌های چندموجی را به Polywave تبدیل کن؛ گروه‌بندی باید تابع دستور زبان مکتب و درجه باشد.
4. هیچ موجی را برای رسیدن به عدد پنج یا هفت حذف/ادغام نکن، مگر قاعده گروه‌بندی مستند باشد.
5. ساختار درختی باید بدون چرخه باشد؛ فرزند از نظر زمانی درون والد قرار گیرد.

### لایه D — Candidate Generator
نامزدها را بر اساس موارد زیر بساز:
- تعداد شاخه‌ها و توالی جهت
- تقسیمات داخلی
- جایگاه مجاز در والد
- ساختارهای کلاسیک: impulse، leading/ending diagonal، zigzag، flat، triangle، combination
- ساختارهای NEoWave: families و progress labels فقط در صورت فعال بودن پروفایل NEoWave و دسترسی به قواعد مستند

Candidate Generator صرفاً فرضیه تولید می‌کند. هنوز هیچ نامزدی تایید نشده است.

### لایه E — Rule Engine
هر قاعده یک تابع مستقل با ورودی‌های صریح است. خروجی:
`PASS | FAIL | UNKNOWN`
هر نتیجه باید شامل `rule_id`, `school`, `source_version`, `observed_values`, `predicate`, `evidence_nodes`, `reason` باشد.
- FAIL فقط وقتی صادر شود که داده کافی و نقض واقعی وجود دارد.
- UNKNOWN وقتی صادر شود که ترتیب/پیوت/منبع/درجه/لنگر نامعلوم است.
- قواعد سخت پیش از هر امتیازدهی اجرا شوند.
- قانون یک مکتب برای رد شمارش مکتب دیگر به کار نرود.

### لایه F — Evidence / Guideline Engine
نسبت‌های فیبوناچی، تناوب، کانال، زمان، حجم و مومنتوم در این لایه‌اند مگر قاعدهٔ منبع‌دار خاصی خلاف آن را مقرر کند.
هر شاهد نرم:
`metric`, `value`, `anchor_definition`, `scale`, `reference_range`, `source_type`, `weight_rationale`.
وزن‌ها را با داده خارج از نمونه کالیبره کن؛ وزن دلخواه را احتمال جا نزن.

### لایه G — Scenario Manager
برای هر سناریو:
- شمارش و درخت موج
- وضعیت قواعد سخت
- شواهد نرم
- درجه اطمینان کیفی یا احتمال کالیبره‌شده (این دو را یکی نکن)
- شرط ابطال
- شاهد تاییدکنندهٔ بعدی
- زمان ثبت و نسخه قبلی

سناریوی با FAIL از فهرست فعال حذف می‌شود، اما تاریخچه‌اش باقی می‌ماند. سناریوی UNKNOWN حذف نمی‌شود؛ با محدودیت داده علامت می‌خورد.

### لایه H — Explanation / Audit
عامل باید بتواند برای هر نتیجه مسیر استدلال را بازسازی کند: کدام داده، کدام پیوت، کدام قاعده، کدام منبع و کدام محاسبه. توضیح بدون trace قابل ممیزی نیست.

## ۳. قرارداد داده و خروجی JSON

نمونه مفهومی:
```json
{
  "analysis_id": "uuid",
  "as_of": "2026-01-01T12:00:00Z",
  "instrument": "EXAMPLE",
  "data": {
    "venue": "EXCHANGE",
    "timeframe": "4h",
    "price_scale": "linear",
    "timezone": "UTC",
    "data_quality": ["OHLC_ONLY"]
  },
  "school_profiles": ["CLASSICAL", "NEOWAVE"],
  "scenarios": [
    {
      "scenario_id": "S1",
      "school": "CLASSICAL",
      "degree": "relative-degree-3",
      "pattern": "IMPULSE_CANDIDATE",
      "parent_position": "wave_1",
      "completion": "PROVISIONAL",
      "hard_rules": [
        {
          "rule_id": "CLASSIC_IMPULSE_W4_NO_OVERLAP",
          "status": "UNKNOWN",
          "reason": "Intrabar ordering unavailable"
        }
      ],
      "guidelines": [],
      "invalidation": [],
      "source_refs": []
    }
  ]
}
```

این نمونه قالب است؛ مقادیر فرضی‌اند. از `as_of` آینده‌تر از داده واقعی استفاده نکن.

## ۴. موتور محاسبات پایه

### ۴.۱ دامنه قیمت
برای موج i با نقاط آغاز و پایان:
`price_range = abs(end_price - start_price)`.
اگر از high/low داخلی استفاده می‌شود، تعریف یکسان و روشن باشد.

### ۴.۲ مدت
`duration = end_time - start_time` با واحد تعریف‌شده. زمان تقویمی و زمان معاملاتی را مخلوط نکن.

### ۴.۳ Retracement
برای حرکت A→B و برگشت تا C:
`retracement = abs(B-C) / abs(B-A)`.
اگر مخرج صفر یا نقاط لنگر نامعلوم‌اند، مقدار NULL و status=UNKNOWN؛ هرگز صفر/بی‌نهایت مصنوعی تولید نکن.

### ۴.۴ Extension
`extension_ratio = abs(C-D) / abs(A-B)` فقط اگر تعریف لنگر و جهت در فرمول مشخص شده باشد. نسبت‌های هدف باید از نوع measurement و source جدا باشند.

### ۴.۵ Log scale
برای نسبت‌های بازدهی از `ln(P2/P1)` استفاده کن؛ اگر قیمت صفر یا منفی است، log-price تعریف‌پذیر نیست. قرارداد محاسبه و ابزار مالی را ثبت کن.

## ۵. سلسله‌مراتب امتیازدهی

ترتیب تصمیم:
1. داده قابل اتکا؟
2. ساختار و جایگاه مجاز؟
3. قواعد سخت PASS/FAIL/UNKNOWN؟
4. تقسیمات درونی کامل؟
5. درجه سازگار؟
6. راهنماهای هندسی/عددی؟
7. تایید پسینی در زمان قابل دسترس؟
8. رتبه‌بندی سناریوهای باقی‌مانده.

قواعد سخت را در یک امتیاز میانگین نکن. یک نقض سخت باید همان نامزد را رد کند. اگر دو سناریو بدون نقض باقی ماندند، از forced single answer خودداری کن.

## ۶. پروتکل آزمون تاریخی بدون نشت آینده

1. داده را به ترتیب زمانی پخش کن.
2. در هر timestamp فقط اطلاعات موجود تا همان زمان را به عامل بده.
3. Pivotهای تاییدشده با تاخیر فقط از زمان تایید قابل استفاده‌اند.
4. شمارش، درجه، سناریوهای جایگزین و شرط ابطال را ذخیره و قفل کن.
5. داده بعدی را وارد کن و فقط طبق پروتکل به‌روزرسانی کن.
6. همه تغییرات را با timestamp ثبت کن.
7. عملکرد را با baselineهای ساده و روش‌های جایگزین مقایسه کن.
8. هزینه تراکنش، spread، slippage، survivorship bias و selection bias را اگر معیار معاملاتی سنجیده می‌شود لحاظ کن.
9. داده آموزش، validation و test را زمانی جدا کن؛ پارامترها را روی test تنظیم نکن.
10. معیارهای گزارش: coverage، invalidation rate، calibration، Brier/log score در صورت احتمال، lead time، stability و مقایسه baseline.

## ۷. آزمون واحد قواعد

هر قاعده حداقل چهار fixture داشته باشد:
- positive: ساختار منطبق
- negative: نقض صریح
- boundary: مرز عددی/قیمتی
- unknown: داده ناکافی

آزمون‌های متقارن صعودی/نزولی بساز. هر تست باید school/version و منبع را داشته باشد. تغییر متن منبع یا نسخه قاعده باید نسخه تست را نیز تغییر دهد.

## ۸. کنترل خطا و توقف

عامل باید متوقف یا نتیجه را محدود کند وقتی:
- تاریخچه ناکافی یا داده معیوب است.
- ترتیب High/Low درون کندل بر نتیجه اثر دارد ولی داده ریزتر موجود نیست.
- دو مکتب خروجی‌های متفاوت دارند و کاربر یک مکتب را انتخاب نکرده است.
- قاعده اختصاصی منبع تاییدشده ندارد.
- درجه/والد هنوز مشخص نیست.
- فقط نسبت فیبوناچی یا شکل ظاهری برای تشخیص موجود است.
- احتمال عددی بدون کالیبراسیون درخواست/تولید می‌شود.

## ۹. امنیت و انضباط ابزار
- داده بازار read-only فرض شود مگر کاربر صریحاً مجوز دیگری بدهد.
- هیچ API key، token یا credential در prompt، log یا خروجی قرار نگیرد.
- کد محاسبه و ورودی داده version-control شود.
- اجرای سفارش یا مدیریت سرمایه خارج از دامنه این دانشنامه است.
- Agent نباید ادعای اتصال به بازار یا دریافت داده زنده کند مگر ابزار واقعاً متصل و پاسخ ابزار تازه باشد.

## ۱۰. چک‌لیست پذیرش موتور
- [ ] Data validation و timezone/session
- [ ] Pivot detection with confirmation delay
- [ ] Monowave extraction
- [ ] Parent/child grammar
- [ ] Classical rule profile
- [ ] NEoWave rule profile with source metadata
- [ ] PASS/FAIL/UNKNOWN
- [ ] Alternative scenario manager
- [ ] Invalidation and event timestamps
- [ ] Audit trace and reproducibility
- [ ] No-lookahead replay tests
- [ ] Unit tests for every hard rule
- [ ] Baseline comparison and calibration
- [ ] No claims of profitability without out-of-sample evidence

## ۱۱. اتصال به فصل‌های دانشنامه
- مبانی و قواعد: 02–07، 36، 49
- ساختارها و تشخیص: 11–15، 37–39، 42، 47–48، 53، 69
- درجه/زمان/اندازه‌گیری: 08–10، 35، 40–45
- NEoWave: 18، 43، 51، 55–67
- قواعد ماشین‌خوان و شواهد: 19، 20، 23، 24، 57
- استدلال و آزمون: 25–27، 29–33، 69

## ۱۲. مرز اعتبار
این سند معماری پیشنهادی Agent است، نه پیاده‌سازی اجرایی، نه ادعای مطالعه همه داده‌های بازار، و نه اثبات قابلیت پیش‌بینی. هر قانون فعال باید به شناسنامهٔ منبع و آزمون مستقل متصل باشد.


## ۱۳. گیت داده و شواهد تجربی
Data Adapter باید قرارداد کامل فصل [74 - Market Data Engineering and Integrity Protocol](<74 - Market Data Engineering and Integrity Protocol.md>) را اجرا کند: بازار/venue/قرارداد، timezone/session، تعدیلات، roll، volume semantics، داده ناقص، OHLC و timestamp کشف pivot.
Scenario Manager باید خروجی را به دو لایه تقسیم کند: اعتبار ساختاری و ادعای تجربی. هیچ confidence عددی بدون پروتکل [75 - Empirical Validation and Probability Calibration](<75 - Empirical Validation and Probability Calibration.md>) ارائه نشود.

## ۱۴. رجیستری و اعتبارسنج
- قرارداد رجیستری: [rules/elliott_rules.v1.json](<rules/elliott_rules.v1.json>)
- ساختار رسمی: [rules/elliott_rules.schema.json](<rules/elliott_rules.schema.json>)
- ابزار بررسی metadata: [tools/validate_rule_registry.py](<tools/validate_rule_registry.py>)
اعتبارسنج ساختاری جایگزین تست predicate، منبع مستقیم یا بازبینی متخصص نیست. هر rule غیر VERIFIED باید در خروجی با همین محدودیت حفظ شود.


## ۱۵. ابزارهای غربال محاسباتی محدود و ترتیب استفاده
ابزارها پس از Data Quality Gate و segmentation مستقل قابل استفاده‌اند؛ هیچ‌کدام pivot یا زیرساخت را از نمودار کشف نمی‌کنند.

| ابزار | ورودی | کنترل محدود | خروجی که نباید بیش‌تعبیر شود |
|---|---|---|---|
| `tools/classical_impulse_checks.py` | پنج شاخه با start/end/high/low | چهار قانون هندسی Impulse، OHLC، پیوستگی و تناوب | PASS فقط چهار قانون هندسی و precheck را می‌گذراند |
| `tools/classical_correction_screen.py` | شاخه‌های A/B/C و برچسب subdivision | غربال هندسه Zigzag/Flat، تناوب، پیوستگی، B و C | برچسب subdivision ورودی است؛ PASS تایید کامل نیست |
| `tools/classical_triangle_screen.py` | شش پیوت و پنج برچسب A-E | تناوب، 3-3-3-3-3 ورودی، تغییر دامنه انقباضی/انبساطی | Barrier و مثلث کامل را تشخیص نمی‌دهد؛ UNKNOWN را حفظ کن |

همه ابزارها از stdin JSON می‌خوانند و در `tests/` تست واحد دارند. هر تغییری باید در CI با Schema رجیستری و کل مجموعه تست‌ها اجرا شود. هیچ ابزار محدود را به عنوان موتور کامل Agent، پیش‌بینی‌گر یا تاییدکننده بازار معرفی نکن.


## گیت اجرایی کیفیت OHLCV
پیش از pivot detection، [tools/ohlcv_integrity_gate.py](<tools/ohlcv_integrity_gate.py>) را روی snapshot اجرا کن. FAIL یعنی تحلیل ساختاری متوقف شود؛ WARN یعنی اثر هشدار در شمارش/نتیجه درج شود؛ PASS فقط سازگاری محلی OHLCV است. provenance، venue، تعدیل قیمت و intrabar ordering همچنان باید جداگانه بررسی شوند.


## ابزارهای محدود NEoWave
پس از ثبت مرزهای زمانی و دامنه‌ای، [tools/neo_wave_source_diagnostics.py](<tools/neo_wave_source_diagnostics.py>) را برای QOW509 یا QOW78/32 اجرا کن. مکتب و QOW را در trace ثبت کن. QOW509 فقط غربال اولیه خانواده‌هاست؛ QOW78 فقط نامزد هم‌درجه را می‌سنجد؛ Complexity QOW32 بعدی جداگانه است. هیچ‌یک به تنهایی ساختار یا درجه را اثبات نمی‌کند.


## خانواده‌های کمیاب NEoWave
برای Diametric و Symmetrical از غربال محدود QOW3/QOW5 استفاده کن. هفت شاخه A-G بدون X برای Diametric و نه شاخه A-I بدون X برای Symmetrical، فقط شرط ابتدایی‌اند. شباهت زمان/پیچیدگی یا قیمت/زمان/پیچیدگی را با نسبت‌های مشاهده‌شده نمایش بده، اما چون تلورانس عددی قطعی از این منابع استخراج نشده، هرگز آستانه ساختگی برای PASS/FAIL به کار نبر.


## طبقه‌بندی پیشرفته مثلث NEoWave
از فصل [77 - NEoWave Triangle Taxonomy](<77 - NEoWave Triangle Taxonomy and Neutral Variations.md>) استفاده کن. نوع با A/C/E تعیین می‌شود، B/D برای Standard/Reverse Alternation و کانال است. Neutral و قوانین nesting را فقط در پروفایل پس از ۱۹۹۰ فعال کن.


## ابزارهای مثلث NEoWave
از غربال QOW12 برای شرط زمانی B در Zigzag، QOW24 برای نوع A/C/E و Standard/Reverse Alternation و QOW852 برای nested-triangle table استفاده کن. هر خروجی باید QOW/نسخه داشته باشد؛ نوع مثلث را از B/D تعیین نکن.

QOW16 را فقط پس از تعیین family از A/C/E اجرا کن؛ B/D صرفاً variation را مشخص می‌کند.


در تشخیص زودهنگام NEoWave، ابتدا غربال عمومی QOW509 را اجرا کن و سپس evaluator مستقل QOW98 را اعمال کن. اگر B حداقل 61.8% دامنه A باشد و مدت آن از A کوتاه‌تر باشد، Flat/Zigzag/Triangle برای همان تشخیص کنار می‌روند؛ Diametric/Symmetrical یا احتمال اینکه B مشاهده‌شده فقط wave-a از B بزرگ‌تر باشد بررسی می‌شود. تابع خانواده‌ی QOW98 نیز باید همین تقدم را رعایت کند. این فیلتر ساختار نهایی را اثبات نمی‌کند.


## خانواده‌های اصلاحی NEoWave متأخر
برای Diametric هفت‌شاخه و Symmetrical نه‌شاخه به [فصل 78](<78 - NEoWave Diametric and Symmetrical Structures.md>) مراجعه کن. در نبود تلورانس عددی منبع، شباهت‌ها را صرفاً توصیف کن و از آستانه دلخواه یا PASS قطعی خودداری کن.


در آزمون «موج سوم کوتاه‌ترین نیست»، روش پیش‌فرض درصد حرکت نسبت به قیمت آغاز موج است. اگر linear/log برای تحلیل حساسیت استفاده می‌شود، روش و مکتب/نسخه را جدا ثبت کن؛ نتیجه دو قرارداد را در یک شمارش مخلوط نکن.
