# فاز 6D-7 — ابزارهای پذیرش نهایی فیلتر محصولات

**وضعیت:** کاندید پذیرش؛ در انتظار اجرای تست‌ها و شواهد عملی. **پذیرش نهایی و Merge مجاز نیست.**

## مصوبه اصلی

طبق درخواست جدید، تمام سیاست‌های قبلی بدون تغییر می‌مانند: نقش‌ها و دسترسی‌ها، عملیات ویرایش گروهی، همگام‌سازی سپیدار، اطلاعات رزرو، ستون‌های مالی، حالت‌های قدیمی لیست کالا، محاسبات وزن و موجودی، صفحات سفارش/فاکتور/پیش‌فاکتور و جداسازی توسعه Receipt/ReceiptDetail. هیچ نقش جدیدی اعطا یا مسدود نمی‌شود؛ API یا فرمول تجاری تغییر نمی‌کند. ریسک‌های امنیتی قبلی **باز می‌مانند** و نباید به‌طور خودکار قابل چشم‌پوشی تلقی شوند.

## اقلام پیاده‌سازی

- `inquiry/test_unified_sku_6d7_contract.py`: شش تست مسیر واقعی HTTP، دسترسی بدون ورود، CSRF برای Preview/Facet، مقایسه جدول/Preview/Facet، عدم Refresh موجودی هنگام Cache Miss، حفظ نقش‌های Technical Admin و Superuser و بررسی فقط‌خواندنی مسیرهای Mutation قدیمی.
- `tools/check_unified_sku_6d7_gate.py`: بررسی آفلاین یکپارچگی گزارش Django و مرورگر، بررسی Snapshot کاربری و Revision، حفظ ۱۲ قابلیت، ۱۰ ردیف تأیید عملی، پنج ممیزی امنیتی، جداسازی DB و سه گزارش عملکرد شامل Redis واقعی.
- `tools/create_unified_sku_6d7_record.py`: ساخت فرم JSON با وضعیت‌های PENDING/OPEN بدون جعل تأیید.
- `tools/test_unified_sku_6d7_gate.py` و `tools/test_unified_sku_6d7_record.py`: تست‌های استاندارد کتابخانه Python؛ اجرای Django یا Redis لازم نیست.

## اجرای تست‌ها

ابتدا برنچ را به‌روزرسانی و از ایزوله بودن دیتابیس تست مطمئن شوید. تست‌ها را به‌صورت متوالی اجرا کنید.

```powershell
git checkout feature/unified-filter-system
git pull --ff-only origin feature/unified-filter-system
python manage.py test inquiry.test_unified_sku_6d7_contract
python tools/run_unified_filter_6r_regression.py --suite django --report 6d7-django.json
python tools/run_unified_filter_6r_regression.py --suite browser --browser-executable "C:\Program Files\Google\Chrome\Application\chrome.exe" --report 6d7-browser.json
python -m unittest tools.test_unified_filter_acceptance tools.test_unified_sku_6d7_gate tools.test_unified_sku_6d7_record -v
```

انتظار: ۶ تست HTTP جدید؛ ۳۲۴ تست کامل Django؛ ۱۰۷ سناریوی مرورگر و Facet Controller، ۸۰ مورد ماتریس بصری؛ ۱۶ تست ابزارهای قبلی + ۱۶ تست ابزارهای جدید. اعداد انتظارند، نه گزارش اجرا.

## بنچمارک صرفاً روی دیتابیس ایزوله توسعه/تست

```powershell
python manage.py shell -c "from tools.benchmark_unified_sku_stock import diagnose; diagnose()"
python manage.py shell -c "import json; from pathlib import Path; from tools.benchmark_unified_sku_6d6 import run_replay; r=run_replay('mrs.safarzade',samples=10,length=25,plans=False,memory=False); Path('6d7-replay25.json').write_text(json.dumps(r),encoding='utf-8')"
python manage.py shell -c "import json; from pathlib import Path; from tools.benchmark_unified_sku_6d6 import run_replay; r=run_replay('mrs.safarzade',samples=10,length=100,stock={'stock_free':'negative','stock_warehouse':'wh_2'},plans=False,memory=False); Path('6d7-replay100.json').write_text(json.dumps(r),encoding='utf-8')"
python manage.py shell -c "import json; from pathlib import Path; from tools.benchmark_unified_sku_6d6 import run; r=run('mrs.safarzade',samples=10,length=25,plans=False,memory=False); Path('6d7-real-redis.json').write_text(json.dumps(r),encoding='utf-8')"
```

اگر Cache واقعی موجود نیست، اجرای Redis باید **BLOCKED** بماند؛ آن را با داده‌های Summary پر نکنید و نتایج Replay را جایگزین آن نکنید. محیطی که فقط با نام `MAIN DB: main` شناخته می‌شود، تا زمان تأیید ایزوله بودن مجاز برای بنچمارک نیست. ابزار عملکرد فقط request مستقیم/رندر JSON و HTML را می‌سنجد؛ HTTP middleware، شبکه، مرورگر، بار هم‌زمان و تازگی سپیدار جداگانه باید بررسی شوند.

## تولید فرم پذیرش (همه موارد در ابتدا رد یا در انتظار)

```powershell
python -m tools.create_unified_sku_6d7_record --candidate YOUR_NEW_40_CHAR_SHA --baseline 45143a6683cda09108962377b10aa1c4f150d2f4 --output 6d7-acceptance.json
```

فرم باید با شواهد واقعی پر شود: inventory همه 6D و قابلیت‌های قبلی، آزمون نقش‌های موجود بدون اعطای مجوز جدید، فیلترهای ذخیره‌شده/Facet، زمان‌بندی و رکوردهای Cache/Stock، رفتار ۱۰ حالت HTTP و بار، بررسی معنایی Weight/Package، حفظ P-27–29 روی main و بررسی امنیت هر پنج ریسک قدیمی. مورد امنیتی باز را نمی‌توان با N/A یا «قبلاً همین‌طور بود» پذیرفت. تأیید نهایی باید مربوط به همین SHA جدید باشد.

## اجرای گیت شواهد

```powershell
python -m tools.check_unified_sku_6d7_gate --record 6d7-acceptance.json --django-report 6d7-django.json --browser-report 6d7-browser.json --replay-25 6d7-replay25.json --replay-100 6d7-replay100.json --real-redis 6d7-real-redis.json
```

خروجی باید تا رفع تمام موانع `BLOCKED` باشد. حتی `PASS` گیت صرفاً سازگاری شواهد و تأیید ارائه‌شده را بررسی می‌کند، نه صحت مستقل اطلاعات عملیاتی یا مجوز Merge. فرایندهای تغییر نقش، تغییر عملیات قدیمی، داده‌های اصلی و Merge به main خارج از این مرحله هستند.
