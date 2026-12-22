# Hybrid Colab Bootstrap — No API Key Required

## هدف
این مسیر، Research & Training Lab را روی Google Colab اجرا می‌کند و از GitHub به‌عنوان منبع نسخه‌دار دانشنامه و کد استفاده می‌کند. Google Drive برای ذخیره داده‌ها و خروجی‌هاست. GitHub Actions تست‌های مخزن را اجرا می‌کند.

## سرویس‌های متصل در این مرحله
- GitHub repository: `haxacyrus83/elliott-wave-encyclopedia`
- Google Colab: از طریق Notebook داخل مخزن، با ورود دستی به حساب Google
- Google Drive: Mount اختیاری داخل Colab
- GitHub Actions: CI موجود مخزن

## محدودیت اتصال
در این گفتگو GitHub متصل است؛ Google Drive و Colab به‌عنوان Connector قابل فراخوانی در دسترس نیستند. بنابراین می‌توانم Notebook و کد را در GitHub آماده کنم، اما نمی‌توانم به حساب Google تو وارد شوم، Drive را Mount کنم یا Runtime Colab را از طرف تو اجرا کنم. Notebook را باید یک‌بار در Colab باز و اجرا کنی.

## اجرای Notebook
1. برای بررسی داده و ساخت pivotهای کاندید، فایل `notebooks/01_elliott_wave_research_training_lab.ipynb` را باز کن.
2. برای دستیار پرسش‌وپاسخ محلی بدون API، فایل `notebooks/02_elliott_local_rag_agent_no_api.ipynb` را باز کن. این Notebook مدل وزن‌باز `Qwen/Qwen3-1.7B` را در Runtime Colab بارگیری می‌کند؛ برای اجرای مناسب، GPU را از Runtime → Change runtime type انتخاب کن. دریافت مدل ممکن است چند گیگابایت دانلود داشته باشد و از سهمیه محاسباتی Colab استفاده می‌کند.
3. در Colab گزینه Open in Colab را انتخاب کن؛ اگر مستقیم باز نشد، در Colab از File → Open notebook → GitHub استفاده کن و مخزن را انتخاب کن.
4. سلول‌ها را از بالا به پایین اجرا کن.
5. در سلول Drive، اگر می‌خواهی خروجی‌ها در Drive بمانند، `MOUNT_DRIVE = True` کن و مجوز Google را تایید کن.
6. CSV دارای ستون‌های timestamp, open, high, low, close را بارگذاری کن. Timestamp باید timezone-aware باشد.
7. نتیجه گیت کیفیت داده و نقاط چرخش کاندید را بررسی کن.

## آنچه بدون API انجام می‌شود
- اجرای تست‌های واحد موجود.
- اعتبارسنجی OHLCV.
- تولید pivotهای کاندید با ZigZag ساده و آستانه قابل تنظیم.
- ساخت بسته پژوهشی JSON و ذخیره اختیاری در Drive.
- اجرای یک دستیار RAG محلی با مدل وزن‌باز کوچک و بازیابی متن از دانشنامه؛ بدون Gemini API.

## آنچه هنوز انجام نمی‌شود
- فراخوانی Gemini API.
- آموزش/فاین‌تیون مدل زبانی.
- تحلیل خودکار کامل Elliott/NEoWave یا تایید نهایی شمارش.
- سرویس دائمی و همیشه‌روشن Cloud Agent.
- تضمین کیفیت در سطح متخصص از مدل کوچک محلی؛ خروجی باید با قواعد قطعی و ارزیابی انسانی سنجیده شود.

## نکته Google AI Plus
Google AI Plus در آلمان شامل Colab است و طبق راهنمای رسمی فعلی 50 Colab Compute Units (CCUs) برای اعضای Plus درج شده است؛ مقدار و نوع GPU/TPU در دسترس ممکن است بر اساس موجودی و محدودیت‌های Colab تغییر کند. فضای ذخیره‌سازی 400GB برای Drive است، نه حافظه GPU. اشتراک Plus به‌خودی‌خود Gemini API key یا اعتبار API نمی‌دهد. API در صورت نیاز مرحله بعدی، با free tier واجدشرایط یا پرداخت جداگانه مدیریت می‌شود؛ در این مسیر فعلاً هیچ billing فعال نکن.

## اصل ایمنی
هیچ API key، password، cookie یا token را در Notebook، GitHub، CSV یا خروجی‌ها قرار نده.
