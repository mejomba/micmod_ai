# Phase 6C-2 — پیش‌فاکتورها / ماتریس حفظ امکانات و پذیرش

مرجع عملکرد پیش از مهاجرت: 3e845028f552c3c58c904d5310fa9b89cd5a3b5c. مرجع پذیرفته‌شده قبل از 6C-2: f4603cb53f7b3bcdd05976c7df25e2f959f739fd. مرجع بصری Phase 2 Order. ماتریس Q-01–15 در [6R audit](UNIFIED_FILTER_PHASE_6R_PARITY_AUDIT.md) مبنای کامل است؛ هیچ ردیف حذف نشده. پذیرش 6R-6 به گزارش کاربر، 6R-7 تست‌ها OK به گزارش کاربر. در این فاز تنها list اصلی و قرارداد مشترک تاریخ/ذخیره/شمارش گسترش می‌یابد.

| ID | قابلیت و شواهد مبنا | نقش | قبل / بعد هدف | تست و معیار | نتیجه |
|---|---|---|---|---|---|
| Q-01 | active — Quotation.get_qs / legacy link | نقش قبلی | همان q و scope | pinned parity, UI | PENDING |
| Q-02 | sales_user — همان | همان | بدون تغییر | pinned parity | PENDING |
| Q-03 | is_inquiry | همان | وضعیت واقعی استعلام | pinned parity | PENDING |
| Q-04 | not_over | همان | مستهلک نشده، بدون تغییر SUM/join | pinned parity, fractional | PENDING |
| Q-05 | q تاریخی خارج toolbar | همان | بدون ذخیره/facets، لینک قدیمی باقی | validate, UI | PENDING |
| Q-06 | trade special list | trade | unmarked قبلی؛ marked intersection | ORM و facet scope | PENDING |
| Q-07 | نمای تأیید — template | مدیر فروش/Superuser | بدون تغییر | render, live | PENDING |
| Q-08 | ایجاد پیش‌فاکتور | همان | بدون تغییر | render, live | PENDING |
| Q-09 | گزارش کار و تقویم/Modal | همان | بدون تغییر | render, live | PENDING |
| Q-10 | ستون/آمار ردیف | همان | بدون تغییر | frozen columns, live | PENDING |
| Q-11 | تعامل استعلام | همان | بدون تغییر | live | PENDING |
| Q-12 | ایجاد فاکتور | همان | بدون تغییر | live | PENDING |
| Q-13 | جدول/جستجو/export | همان | visible pk, hidden id، اندازه 6/10/15/50/-1 | initialize, native | PENDING |
| Q-14 | چاپ گروهی | همان | accepted q، انتخاب بین صفحات | print regression, browser | PENDING |
| Q-15 | چهار شرط افزوده 6C-1 | همان | بدون تغییر | ORM, schema | PENDING |
| Q-16 | created_date DateTime | فعال | تاریخ ثابت inclusive civil تهران، نسبی گذشته | boundary, validation | PENDING |
| Q-17 | expiration_date DateField | فعال | تاریخ ثابت inclusive، نسبی گذشته/آینده next3/next7 از فردا، null با بازه ناسازگار | ORM, browser | PENDING |
| Q-18 | تقویم مشترک | فعال | یک popup و چهار فیلد | browser, live RTL/LTR | PENDING |
| Q-19 | Saved Filters | فعال | API مشترک، صفحه مستقل، default/share/revoke، pk واقعی | saved tests, live | PENDING |
| Q-20 | Facets/quick | فعال | چهار شرط مستقیم، self-exclusion، تقاطع scope و native | counts, malformed/CSRF, browser | PENDING |

تفاوت تاریخی q-only و marked حفظ شده؛ count آینده‌نگر در scope مجاز با متن توضیحی. بازه انقضا بدون تاریخ با شرط تاریخ همزمان رد می‌شود، به جای تعریف تجاری جدید. تاریخ‌های نسبی هنگام اجرا resolve می‌شوند؛ UTC/Tehran برای ایجاد و Date بدون timezone برای انقضا. فیلترهای نسبی symbolic هستند، بدون migration. هیچ تغییر در گزارش کار، چاپ، عملیات استعلام، قیمت یا گردش کار. مسیر exceptional q مانند pay/delivery/all خارج از چهار انتخاب قابل ذخیره نیست. بنچمارک HTTP و بهینه‌سازی materialization همچنان معوق؛ هزینه Facets باید روی دیتای تست واقعی بررسی شود.

## آزمون
- Django full: 243 expected (235 + 8); browser 66 named + facet suite. Runner موجود، همان دستور --suite django/browser با report. تست ابزار 6R-7 نیز مستقل اجرا شود.
- قبل از پذیرش [قالب JSON](UNIFIED_FILTER_PAGE_ACCEPTANCE_TEMPLATE.json) برای همه Q-01–20 تکمیل شود، گزارش هر دو suite از HEAD یکسان، محیط و شواهد واقعی، تأیید کاربر؛ سپس checker. تغییر مشترک adapter/date helper نیازمند regression چهار صفحه و پذیرش عملی بخش‌های متاثر است. موارد باز 6R مستقل ثبت شده و باید در صورت اثر تعیین تکلیف شوند.
