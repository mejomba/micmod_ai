# مرجع دائمی توسعه موتور زمان‌بندی پرتال

این پوشه نقطه ورود رسمی مستندات موتور زمان‌بندی و مرکز جامع زمان‌بندی پرتال است. برای ادامه توسعه در هر گفتگو، محیط محلی یا دستیار کدنویسی، ابتدا این مرجع و فایل [AGENTS.md](../../AGENTS.md) را بخوانید؛ سپس کد و تست‌های نسخه واقعی مخزن را بررسی کنید.

## وضعیت مرجع

| مورد | وضعیت |
|---|---|
| مخزن | `mejomba/micmod_ai` |
| برنچ توسعه | `feature/workflow-scheduling-engine` |
| آخرین نسخه اجرایی تأییدشده | `4b04adbc2601b011b1aa83b43d0717cd180a4a4d` (14A؛ تأیید تست توسط کاربر، کارایی باز) |
| مبنای بررسی کارایی 14A | `4b04adbc2601b011b1aa83b43d0717cd180a4a4d` |
| آخرین فاز دارای تأیید کاربر | 14A (تست‌ها؛ کارایی باز) |
| تاریخ ثبت این مرجع | 2026-12-05 |
| مرحله جاری | 14A-P1؛ تشخیص تفصیلی گلوگاه (profile جدید؛ اجرا و پذیرش باز) |
| مرحله بعد | 14A-P2 بهینه‌سازی Live بعد از پذیرش P1، سپس P3 و 14B |
| مقصد Merge نهایی | `mejomba_dev`، فقط پس از تأیید صریح نهایی |
| وضعیت آزمون‌ها | موفقیت تست‌های مراحل تا 14A طبق گزارش کاربر؛ تعداد دقیق/دامنه اعلام نشده؛ تست‌های profile جدید هنوز اجرا نشده‌اند |
| وضعیت انتشار | هنوز نیازمند Regression، بررسی PostgreSQL و مرورگر، و تأیید نهایی |

SHAهای جدول مبنا و آخرین نسخه تأییدشده هستند، نه الزام به اینکه HEAD همیشه همان باشد. کاربر موفقیت تست‌های 14A و سه نمونه benchmark با میانگین 10.65s را گزارش کرد؛ کارایی هنوز قابل پذیرش اعلام نشده. جزئیات در ROADMAP. ابزار profile اختیاری اضافه شد؛ تست و benchmark تفکیکی هنوز اجرا نشده‌اند. Migration/Seed/backfill/Merge ندارد.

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

نتیجه 14A در 2026-12-06: تست‌ها به تأیید کاربر؛ زمان پاسخ 9.95 تا 11.94 ثانیه، بررسی علت قبل از 14B. لاگ کامل regression و مرورگر همچنان باز.

نتیجه profile ارسالی 2026-12-06: میانگین 10.407s؛ سه cohort زنده در اجراهای دوم/سوم 7.548s از 9.850s. 14A-P1 ابزار تفکیک ساخت/compile/execute/fetch و طرح تخمینی را اضافه می‌کند؛ نتیجه اجرای ابزار جدید و تست‌ها هنوز باز است. هدف <2s پیشنهادی، نه SLA.
