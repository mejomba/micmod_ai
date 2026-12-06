# مرجع دائمی توسعه موتور زمان‌بندی پرتال

این پوشه نقطه ورود رسمی مستندات موتور زمان‌بندی و مرکز جامع زمان‌بندی پرتال است. برای ادامه توسعه در هر گفتگو، محیط محلی یا دستیار کدنویسی، ابتدا این مرجع و فایل [AGENTS.md](../../AGENTS.md) را بخوانید؛ سپس کد و تست‌های نسخه واقعی مخزن را بررسی کنید.

## وضعیت مرجع

| مورد | وضعیت |
|---|---|
| مخزن | `mejomba/micmod_ai` |
| برنچ توسعه | `feature/workflow-scheduling-engine` |
| آخرین نسخه اجرایی تأییدشده | `313cc219861d3119e5f24a85d9d2e74795839a9d` (13C-3B؛ تأیید تست توسط کاربر) |
| مبنای توسعه 14A | `313cc219861d3119e5f24a85d9d2e74795839a9d` |
| آخرین فاز دارای تأیید کاربر | 13C-3B (تست‌ها) |
| تاریخ ثبت این مرجع | 2026-12-05 |
| مرحله جاری | 14A؛ داشبورد عملیاتی، در انتظار تست و پذیرش |
| مرحله بعد | 14B؛ گلوگاه‌ها و داشبورد مدیریت پس از تأیید 14A |
| مقصد Merge نهایی | `mejomba_dev`، فقط پس از تأیید صریح نهایی |
| وضعیت آزمون‌ها | موفقیت تست‌های مراحل تا 13C-3B طبق گزارش کاربر؛ دامنه اجرای کامل و تعداد دقیق اعلام نشده |
| وضعیت انتشار | هنوز نیازمند Regression، بررسی PostgreSQL و مرورگر، و تأیید نهایی |

SHAهای جدول مبنا و آخرین نسخه تأییدشده هستند، نه الزام به اینکه HEAD همیشه همان باشد. کاربر موفقیت تست‌های 13C-3B را گزارش کرد؛ لاگ کامل Regression، benchmark و پذیرش مرورگر هنوز ثبت نشده‌اند و پیش از Release لازم‌اند. 14A نیاز به Migration جدید، Seed، backfill یا Merge ندارد. تست‌های جدید هنوز اجرا نشده‌اند.

## راهنمای مطالعه

| سند | محتوا |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | معماری، قراردادهای دامنه، منابع شواهد، امنیت و محدودیت‌ها |
| [DEVELOPMENT.md](DEVELOPMENT.md) | روند اجباری توسعه، Gate هر فاز، قواعد نگهداری مستندات و الگوی ثبت تغییر |
| [TEST_MATRIX.md](TEST_MATRIX.md) | انتظار قابل آزمون هر فاز، مسیر تست، دستور اجرا، رگرسیون و پذیرش مرورگر |
| [OPERATIONS.md](OPERATIONS.md) | Migration، Seed، Queue، Worker/Beat، عیب‌یابی، انتشار و Rollback |
| [ROADMAP.md](ROADMAP.md) | وضعیت فازها، کارهای باقی‌مانده، بدهی فنی و دفتر ثبت تغییرات |

## مستندات جزئی موجود در ماژول‌ها

این فایل‌ها حفظ می‌شوند؛ بعضی از آنها گزارش تاریخی زمان پیاده‌سازی یک فاز هستند. عباراتی مانند «در فاز بعد»، «هنوز اعمال نشده» یا «بدون Migration» را در متن تاریخی همان فاز بخوانید، نه به‌عنوان وضعیت آخرین HEAD. مرجع فعلی این پوشه و کد نسخه بررسی‌شده است. اگر مغایرتی پیدا شد، آن را مستند و رفع کنید؛ بدون بررسی کد تصمیم نگیرید.

| حوزه | سند تخصصی |
|---|---|
| موتور و مدل‌ها | [workflow/scheduling/README.md](../../workflow/scheduling/README.md) |
| وزن GIO | [order/GIO_WEIGHT.md](../../order/GIO_WEIGHT.md) |
| قواعد عملیاتی و رسید | [order/SCHEDULING.md](../../order/SCHEDULING.md) |
| تاریخچه و Refresh | [order/FORECAST_HISTORY.md](../../order/FORECAST_HISTORY.md) |
| رابط سیاست و تاریخچه | [order/SCHEDULING_UI.md](../../order/SCHEDULING_UI.md) |
| انتشار اولیه | [order/SCHEDULING_RELEASE.md](../../order/SCHEDULING_RELEASE.md) |
| نقاط عطف و شواهد تخصیص | [order/SCHEDULING_MILESTONES.md](../../order/SCHEDULING_MILESTONES.md) |
| برنامه‌ریزی GIO | [order/SCHEDULING_QUICK_GIO.md](../../order/SCHEDULING_QUICK_GIO.md) |
| برنامه‌ریزی Packing | [order/SCHEDULING_QUICK_PACKING.md](../../order/SCHEDULING_QUICK_PACKING.md) |
| تجمیع بار | [order/SCHEDULING_CONSOLIDATION.md](../../order/SCHEDULING_CONSOLIDATION.md) |
| کارایی و UX برنامه‌ریزی | [order/SCHEDULING_PLANNING_UX.md](../../order/SCHEDULING_PLANNING_UX.md) |
| تأمین فاکتور | [factor/SUPPLY_SCHEDULING.md](../../factor/SUPPLY_SCHEDULING.md) |
| تأمین پیش‌فاکتور | [micmod_base/QUOTATION_SUPPLY_SCHEDULING.md](../../micmod_base/QUOTATION_SUPPLY_SCHEDULING.md) |
| مرکز زمان‌بندی | [order/SCHEDULING_CENTER.md](../../order/SCHEDULING_CENTER.md) |
| داشبورد زمان‌بندی | [order/SCHEDULING_DASHBOARD.md](../../order/SCHEDULING_DASHBOARD.md) |

## الزام دائمی نگهداری

**در هر توسعه، اصلاح، بازطراحی، تغییر عملکرد، محدودیت یا تست، مستندات مرتبط باید در همان مرحله و همان تغییر Git به‌روز شوند.** این الزام محدود به فازهای موتور زمان‌بندی نیست؛ برای تمام توسعه‌های پرتال مطابق AGENTS.md برقرار است. برای توسعه‌های مستقل، مستندات ماژول مربوط ایجاد یا اصلاح و قابل کشف شوند. سند جایگزین تست نیست؛ تست نیز جایگزین سند نیست. در گزارش هر مرحله به صراحت بنویسید چه چیز اجرا و تأیید شده و چه چیز هنوز اجرا نشده است.

تأیید کاربر در 2026-12-06: تست‌های 13C-3B موفق بودند. 14A اولین زیرمرحله داشبورد است؛ اندازه‌گیری واقعی کارایی، کامل بودن suite و پذیرش مرورگر همچنان باید در Release Gate ثبت شوند.
