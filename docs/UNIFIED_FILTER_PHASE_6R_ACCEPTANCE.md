# Phase 6R-6 — ثبت شواهد و پذیرش نهایی

مرجع 3e845028f552c3c58c904d5310fa9b89cd5a3b5c؛ مبنای اجرای فاز 59b40f02d7cd3ca5e1ccec01899a499872fb2c14. کاربر موفقیت تست‌های 6R-5 را گزارش کرده و ادامه را تأیید کرده است. اجرای جدید و تأیید مستقل مرورگر هنوز ثبت نشده است.

## اجرای متمرکز

از ریشه پروژه، پس از انتخاب دیتابیس تست:

```bash
python tools/run_unified_filter_6r_regression.py --suite django --report 6r-django-local.json
```

235 تست مورد انتظار (230 قبلی + 5 جدید). اجرای جداگانه تست‌های جدید:
```bash
python manage.py test core.test_unified_filter_6r_regression
```

مرورگر ایزوله (در محیطی که Playwright و Chromium نصب‌اند؛ نصب خودکار انجام نمی‌شود):
```bash
python tools/run_unified_filter_6r_regression.py --suite browser --report 6r-browser-local.json
```

یا --suite all. برای Chromium موجود --browser-executable مسیر فایل اجرایی. خروجی JSON شامل SHA، زمان UTC، suite، وضعیت هر fixture و خطاست. فایل گزارش محلی را به مخزن commit نکنید. اگر نصب نیست، browser BLOCKED است، نه PASS. امکان اجرای دستی شش fixture از HTTP محلی وجود دارد. فقط stubهای کنترلر و DOM، بدون دیتابیس/ورود واقعی؛ تست عملی پرتال را جایگزین نمی‌کند.

| مجموعه | شمار مورد انتظار | وضعیت اجرای 6R-6 |
|---|---:|---|
| Django | 235 | PENDING |
| Order browser | 30 | PENDING |
| Bazar/simple browser | 16 | PENDING |
| Factor browser | 9 | PENDING |
| Quotation browser | 5 | PENDING |
| Saved browser | 7 | PENDING |
| Facet controller browser | 1 suite | PENDING |

## پذیرش واقعی — همان SHA نصب‌شده

برای هر ردیف role، SHA، محیط تست، شناسه نمونه‌های مصنوعی/غیرحساس، نتیجه واقعی، PASS/FAIL/BLOCKED و توضیح را ثبت کنید. از تغییر داده عملیاتی یا چاپ/ارسال ناخواسته اجتناب کنید. شمارش به‌تنهایی برابری شناسه‌ها را اثبات نمی‌کند.

| صفحه/نقش | موارد پذیرش | نتیجه |
|---|---|---|
| سفارشات — فروش، بازرگانی، مک، بازار، سایر نقش‌ها و Superuser | O-01–13: q قدیمی، کارشناس/مرحله، پیش‌بینی، پرداخت، ویجت My Orders، summary و Excel کل نتایج، native search، ستون‌ها و عملیات | PENDING |
| سفارشات بازار — sales_admin/sales_user/bazar_user/wh_user/trade_user، چندگروهی و Superuser | Bazar qهای قدیمی با برچسب no-op، شروط واقعی، خرید/رسید/وضعیت، saved/facet و مسیر مستقل انتخاب خرید | PENDING |
| فاکتورها — sales/sales_admin/accounting/wh/office/wh_admin/Superuser و استثنای کاربر 52 | F-01–14 و F-W1–7: فیلترهای نقش، پنج ویجت با refresh و لینک، forceFactorBox طبق مبنا، جمع مبالغ، چاپ گروهی، ستون‌ها و export | PENDING |
| پیش‌فاکتورها — فروش/مدیر فروش/بازرگانی/بدون گروه/Superuser | Q-01–15: q قدیمی، استعلام پاسخ داده، مستهلک نشده، گزارش کار و تقویم/Modal، نمای تأیید، ایجاد و چاپ، ردیف‌ها و export | PENDING |
| همه صفحات | URL قدیمی، draft/apply/discard/clear، reload/refresh و خطا و retry، native global/column search، sort/paging، RTL/LTR، mobile/desktop، light/dark | PENDING |
| Order/Bazar/Factor | saved/default/share/revoke/role change، facets همراه native search و شروط، عدم دسترسی بین صفحات | PENDING |

## مسائل باز و تصمیم‌های مستقل

- Bazar: no-op تاریخی q حفظ شده، نه predicate جدید. تأیید صریح این رفتار لازم است.
- Factor/Quotation: q-only تاریخی ممکن است دامنه وسیع‌تری از marked داشته باشد. مجوز جدید یا حذف تقاطع داده نشده؛ سیاست دسترسی نیازمند بررسی جداگانه است.
- Factor total-price-dt: index ثابت و جمع صفحه جاری از مبنا؛ بررسی نقش و مبلغ واقعی لازم است. کادر forceFactorBox مبنا اسکریپت کامنت‌شده دارد. علت غیبت ویجت‌های گزارش‌شده در محیط واقعی هنوز بازتولید نشده است.
- Quotation not_over: رفع type error تأیید شده، رفتار تاریخی joinهای چندردیفی بازطراحی نشده است.
- Quotation saved/facets/date جدید بعد از 6R-7 در 6C-2؛ نبود آن‌ها نقص این فاز نیست.
- HTTP benchmark رسمی Phase 5 (middleware/session) همچنان معوق؛ نتایج direct dispatch یا fixtures جایگزین نیست.
- عدم ثبت تأیید UI قبلی به معنی شکست قطعی نیست و به معنی PASS هم نیست.

6R-6 پس از نتیجه اجرای Django، fixtures و شواهد UI واقعی و تأیید صریح کاربر بسته می‌شود؛ 6R-7 در این commit شروع نشده است.
