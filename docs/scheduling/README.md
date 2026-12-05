# مرجع دائمی توسعه موتور زمان‌بندی پرتال

این پوشه نقطه ورود رسمی مستندات موتور زمان‌بندی و مرکز جامع زمان‌بندی پرتال است. برای ادامه توسعه در هر گفتگو، محیط محلی یا دستیار کدنویسی، ابتدا این مرجع و فایل [AGENTS.md](../../AGENTS.md) را بخوانید؛ سپس کد و تست‌های نسخه واقعی مخزن را بررسی کنید.

## وضعیت مرجع

| مورد | وضعیت |
|---|---|
| مخزن | `mejomba/micmod_ai` |
| برنچ توسعه | `feature/workflow-scheduling-engine` |
| آخرین نسخه اجرایی تأییدشده | `9a9d14623b97cb59953fd32997b58afe235d29ed` (13C-3A؛ تأیید کاربر) |
| مبنای توسعه 13C-3B | `9a9d14623b97cb59953fd32997b58afe235d29ed` |
| آخرین فاز دارای تأیید کاربر | 13C-3A |
| تاریخ ثبت این مرجع | 2026-12-05 |
| مرحله جاری | 13C-3B؛ تکمیل فیلترها و شاخص‌ها، در انتظار تست و سنجش |
| مرحله بعد | فاز 14 پس از تأیید Regression و ممیزی 13C-3B |
| مقصد Merge نهایی | `mejomba_dev`، فقط پس از تأیید صریح نهایی |
| وضعیت آزمون‌ها | موفقیت تست‌های مراحل تا 13C-1 طبق گزارش کاربر؛ نه اجرای مستقل در محیط مستندسازی |
| وضعیت انتشار | هنوز نیازمند Regression، بررسی PostgreSQL و مرورگر، و تأیید نهایی |

SHAهای جدول مبنا و آخرین نسخه تأییدشده هستند، نه الزام به اینکه HEAD همیشه همان باشد. کاربر موفقیت تست‌های 13C-2 و رفع مشکل ذخیره نما در پرتال را تأیید کرد؛ تعداد پاس اجرای مجدد را اعلام نکرد. 13C-3A نیاز به Migration جدید، Seed، backfill یا Merge ندارد؛ تست‌های جدید و Benchmark واقعی PostgreSQL هنوز اجرا نشده‌اند.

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

## الزام دائمی نگهداری

**در هر توسعه، اصلاح، بازطراحی، تغییر عملکرد، محدودیت یا تست، مستندات مرتبط باید در همان مرحله و همان تغییر Git به‌روز شوند.** این الزام محدود به فازهای موتور زمان‌بندی نیست؛ برای تمام توسعه‌های پرتال مطابق AGENTS.md برقرار است. برای توسعه‌های مستقل، مستندات ماژول مربوط ایجاد یا اصلاح و قابل کشف شوند. سند جایگزین تست نیست؛ تست نیز جایگزین سند نیست. در گزارش هر مرحله به صراحت بنویسید چه چیز اجرا و تأیید شده و چه چیز هنوز اجرا نشده است.

تأیید کاربر در 2026-12-05: تست‌های 13C-3A موفق بودند. در 13C-3B فیلترهای توسعه‌یافته و شاخص‌های Snapshot رسید اضافه شدند؛ هنوز تست‌های جدید، full regression، benchmark و پذیرش مرورگر اجرا/تأیید نشده‌اند. Migration جدید ندارد. جزئیات محدودیت‌های باقی‌مانده در ROADMAP.
