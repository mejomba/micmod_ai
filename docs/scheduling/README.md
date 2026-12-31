# مرجع دائمی توسعه موتور زمان‌بندی پرتال

این پوشه نقطه ورود رسمی مستندات موتور زمان‌بندی و مرکز جامع زمان‌بندی پرتال است. برای ادامه توسعه در هر گفتگو، محیط محلی یا دستیار کدنویسی، ابتدا این مرجع و فایل [AGENTS.md](../../AGENTS.md) را بخوانید؛ سپس کد و تست‌های نسخه واقعی مخزن را بررسی کنید.

## PROD-FORECAST-READY-09 | Scheduling installation

On the private system with the approved source already mounted, use the existing Django environment and migrated PostgreSQL database. Replace USERNAME with an active scheduling operator. The first command only previews. The second completes installation in one run.

```bash
python manage.py bootstrap_workflow_scheduling --username USERNAME
python manage.py bootstrap_workflow_scheduling --username USERNAME --apply --publish
```

Expect five calendar definitions and versions, eight imports, 213 holiday rows and both published central-arrival policies. The command reuses compatible records, rejects conflicts, checks calendar coverage and runs both scheduling audits. It leaves automation, queues, documents and forecast history intact. The approved origin default is provisional CHN. The calendar ranges are finite. Review any forecast warning outside them.

The bootstrap accepts LF and Windows CRLF in the bundled calendar CSVs. It checks the reviewed SHA-256 after converting CRLF to LF and imports those same bytes. If a file still differs, compare it with the reviewed release before retrying.

Use only --apply for drafts. The linking service requires published calendar versions. Until then, the command stages the calendar data and initial policy drafts and reports deferred links. The [operator instructions](OPERATIONS.md#prod-forecast-ready-09) cover permissions, recovery and the [manual checklist](OPERATIONS.md#ready-09-manual-acceptance). The [test matrix](TEST_MATRIX.md#prod-forecast-ready-09) records the pending owner PostgreSQL check.

## PROD-FORECAST-READY-08

**Previous checkpoint · 2026-12-25.** The supervisor accepted the owner’s READY-07 technical results. The [integration and rollout guide](PROD-FORECAST-READY-08.md) contains the owner publication command, original workspace transition, production preflight and no-build sequence. The approved review is 0bb4a8b153515fa6263c4f86a1bdcbd496149a19. The final checkpoint adds documentation only. Manual portal acceptance, publication and production verification remain open.

## PROD-FORECAST-READY-07

The [final policy](PROD-FORECAST-READY-07.md) uses provisional CHN for missing origins. Attempt 02 passed 2/2 focused, 26/26 targeted, clean teardown, six private v3 upgrades and both audits. Protected inventory, earlier history and actual pins were preserved. Retain the isolated checkout and lab.

## PROD-FORECAST-READY-06

The [accepted validation](PROD-FORECAST-READY-06.md) covers 152 clean PostgreSQL tests, 857 paired previews, six upgrades, both audits and protected history. The automatic sweep included 1,352 Orders including 495 terminal cases. The owner retained the ten-job drain limit. The strict v2 origin settings and private runner steps are historical.

## PROD-FORECAST-READY-05

The [private validation](PROD-FORECAST-READY-05.md) finished with 857 eligible Orders, 10,284 current targets, zero errors and 81 protected fingerprints preserved. Complete arrival is provisional for 327 and incomplete for 530. The 1,558 pre-trade Orders were excluded.

## PROD-FORECAST-READY-04

The [private policy and Order pilot](PROD-FORECAST-READY-04.md) published both initial policies and recorded 240 targets for 20 Orders. The restored copy has no Packing documents.

## PROD-FORECAST-READY-03

**Historical checkpoint** — owner-confirmed READY-02 PostgreSQL 19 results are 11/11 KeepDB and 11/11 CleanDB. The [private restore and coverage runbook](PROD-FORECAST-READY-03.md) includes the approved disabled local postgres_fdw stub and exclusion of production mappings. The supervisor approved a single owner-run restore using the current disk space and a 6 GiB automatic stop. Earlier estimate and preflight-only instructions are superseded. The TAR restore succeeded. The owner reconciled the historical migration records, applied the ten approved steps and ran both audits. The [restore command](PROD-FORECAST-READY-03.md#one-owner-command) is historical.

## PROD-FORECAST-READY-02

**Historical checkpoint** — the owner accepted the integrated baseline for continued development. The isolated backend audit passed both owner test runs. The older PH1C checkpoint and release instructions below are historical. See [coverage and acceptance](PROD-FORECAST-READY-02.md), [current task](ACTIVE_TASK.md#prod-forecast-ready-02), [technical matrix](TEST_MATRIX.md#prod-forecast-ready-02) and [operational inspection](OPERATIONS.md#prod-forecast-ready-02).

The [isolated owner-run test environment](PROD-FORECAST-READY-02.md#owner-technical-gate) replaces the earlier portal-test execution instructions for this checkpoint. The owner reported 11/11 KeepDB and 11/11 clean on PostgreSQL 19.

## INT-MEJOMBA-01-FIX-13

The supervisor confirmed the technical gates on tested tree `6ca3f489ccdd9a05bb73e4406145c80c9e0aefc3`. The owner accepted the demonstrated behavior and authorized proceeding toward mejomba_dev. Remaining manual checks are **DEFERRED BY OWNER** to a second private system after integration. The FIX-07 pending status is historical. [Integration evidence](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-13) · [Post-merge private acceptance](INT-MEJOMBA-01-PORTAL.md) · [PERF-ORDER-EXPORT-01](../../order/ORDER_LIST_FIX.md#perf-order-export-01)

## INT-MEJOMBA-01-FIX-07 (historical)

The supervisor identified a private evidence filename collision before recovery. The corrected guard awaits review. [Recovery guard](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-07) · [Matrix](TEST_MATRIX.md#int-mejomba-01-fix-07)

## INT-MEJOMBA-01-FIX-06 (historical)

The owner completed the FIX-05 database gates. The 666-test suite failed before browser acceptance. FIX-06 is staged for supervisor review. [Regression recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-06) · [Matrix](TEST_MATRIX.md#int-mejomba-01-fix-06)

## INT-MEJOMBA-01-FIX-05 (historical)

The owner reached the four-operation baseline dry-run. The private runner now validates bound field names and captures corrective SQL separately from startup messages. Supervisor review is pending. [QA gate corrections](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-05) · [Matrix](TEST_MATRIX.md#int-mejomba-01-fix-05)

## INT-MEJOMBA-01-FIX-04 (historical)

The owner found four inherited field changes before baseline replay. The integrated graph now includes three corrective migrations. Supervisor review is pending. [Inherited drift and owner procedure](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-04) · [Matrix](TEST_MATRIX.md#int-mejomba-01-fix-04)

## INT-MEJOMBA-01-FIX-03 (historical)

The isolated runner stopped after provisioning. Supervisor review is pending. [Baseline recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-03) · [Matrix](TEST_MATRIX.md#int-mejomba-01-fix-03) · [Integrated portal checklist](INTEGRATION_PORTAL_PHASE1C.md#integrated-manual-acceptance)

## INT-MEJOMBA-01-FIX-02 (historical)

The isolated integration tree awaits supervisor review. **NOT RUN — OWNER EXECUTION REQUIRED.** [Owner sequence, recovery and portal checklist](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-02) · [Integration matrix](TEST_MATRIX.md#int-mejomba-01-fix-02) · [Print contract and acceptance](../../factor/PRINT_ACCESS.md)

## INT-MEJOMBA-01-FIX-01 (historical)

The isolated rehearsal on `rehearsal/ph1c` is staged for supervisor review. The feature checkpoint and owner-reported acceptance below are historical evidence for the frozen feature. The integration tree has its own gates. [Review and owner commands](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-01) · [Matrix](TEST_MATRIX.md#int-mejomba-01-fix-01)

## وضعیت مرجع

| مورد | وضعیت |
|---|---|
| مخزن | `mejomba/micmod_ai` |
| برنچ توسعه | `feature/workflow-scheduling-engine` |
| نسخهٔ محلی پذیرفته‌شدهٔ Phase 1A | checkpoint مالک `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` |
| مبنای بررسی کارایی 14A | `4b04adbc2601b011b1aa83b43d0717cd180a4a4d` |
| آخرین پذیرش طبق گزارش مالک | U01–U10 در PH1B-UX-02-FIX-01، U11–U16 در PH1B-UX-03، U17–U20 در PH1B-UX-04-FIX-01 و U21–U22 در PH1B-UX-05، همگی PASS |
| تاریخ ثبت این مرجع | 2026-12-05 |
| مرحله جاری | [PH1C-GIT-CHECKPOINT-01](ACTIVE_TASK.md#ph1c-git-checkpoint-01) — PH1C-RELEASE-01 با وضعیت CLOSED / OWNER ACCEPTED و دامنهٔ ثابت. [نتایج مالک](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-closeout-01) |
| مرحله بعد | پس از checkpoint محلی، بازبینی سرپرست و مجوز جداگانهٔ مالک برای دامنه و [تمرین ایزوله](INTEGRATION_PORTAL_PHASE1C.md). مبنای قبل از commit و remote برابر `ff7181cae3d8cefacaf2e11a667b6ce753bf996e` است. |
| مقصد Merge نهایی | `mejomba_dev`، فقط پس از تأیید صریح نهایی |
| وضعیت آزمون‌ها | ۱A و ۱B پذیرفته شده‌اند. مالک برای PH1C-RELEASE-01 تک‌متد ۱/۱، KeepDB و Clean هرکدام ۴۰/۴۰، Chrome دو زبان، LiveServer و C01–C05 را PASS گزارش کرد. [ماتریس](TEST_MATRIX.md#ph1c-release-closeout-01) |
| وضعیت انتشار | انتشار production انجام نشده است. سازگاری بدون build فقط در سطح مخزن تأیید شده است. زیرساخت production بررسی نشده است. [طرح انتشار](OPERATIONS.md#ph1b-closeout-01) |

SHAهای جدول مبنا و آخرین نسخه تأییدشده هستند، نه الزام به اینکه HEAD همیشه همان باشد. P2: میانگین خودکار 1.265s، گرم 0.649s در برابر 10.419s قبل؛ نخستین نمونه 2.496s (Template 2.176s). کاربر تست‌ها را تأیید و بررسی کندی اولین فراخوانی را صریحاً به آینده موکول کرد؛ علت از دید کاربر معلوم است ولی جزئیات در این مرجع ثبت نشده‌اند. P3.2 ماتریس و P3.3 پذیرش، سپس 14B؛ عملکرد نقش‌ها/Packing/داده populated و مرورگر باز. جزئیات ROADMAP و OPERATIONS. Migration/Seed/backfill/Merge ندارد.

## توقف توسعه و مسیر بازبینی (2026-12-07)

به تصمیم کاربر، توسعه 14B/14C و Merge/Release متوقف است. بازبینی از ابتدا با درک صف refresh سفارش‌ها، شمارش پوشش و تشخیص موارد فاقد پیش‌بینی آغاز می‌شود. هیچ عملیات صف، تغییر تنظیم worker/beat یا backfill بدون تأیید جداگانه انجام نشود. [برنامه بازبینی و مکانیزم صف](REVIEW_ORDER_FORECAST_QUEUE.md) نقطه ورود ادامه کار است. سوابق قبلی تاریخی‌اند و برنامه ادامه فوری 14B را لغو می‌کند؛ P3.1 نیز همچنان تعویق دارد.

## راهنمای مطالعه

| سند | محتوا |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | معماری، قراردادهای دامنه، منابع شواهد، امنیت و محدودیت‌ها |
| [DEVELOPMENT.md](DEVELOPMENT.md) | روند اجباری توسعه، Gate هر فاز، قواعد نگهداری مستندات و الگوی ثبت تغییر |
| [TEST_MATRIX.md](TEST_MATRIX.md) | انتظار قابل آزمون هر فاز، مسیر تست، دستور اجرا، رگرسیون و پذیرش مرورگر |
| [OPERATIONS.md](OPERATIONS.md) | Migration، Seed، Queue، Worker/Beat، عیب‌یابی، انتشار و Rollback |
| [ROADMAP.md](ROADMAP.md) | وضعیت فازها، کارهای باقی‌مانده، بدهی فنی و دفتر ثبت تغییرات |
| [DESIGN_PORTAL_PHASE1B.md](DESIGN_PORTAL_PHASE1B.md) | ممیزی و طرح مصوب مدل مستقل پیشنهاد Packing |
| [ACCEPTANCE_PORTAL_PHASE1B.md](ACCEPTANCE_PORTAL_PHASE1B.md) | مبنا، شواهد فنی، پذیرش U01–U22 و شواهد نهایی و PASS مستقل LiveServer |
| [ACTIVE_TASK.md](ACTIVE_TASK.md) | نقطهٔ ادامهٔ کار و محدودیت‌های اجرای مالک |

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

14A-P2 (2026-12-06): SCHEDULING_DASHBOARD_DISABLE_JIT به‌صورت پیش‌فرض فعال است (مقدار 0 برای بازگشت)، فقط DB پیش‌فرض PostgreSQL در محدوده workload؛ تنظیم سراسری و قواعد گزارش ثابت. توضیح تاریخی P1 بالا به زمان پیاده‌سازی آن مربوط است؛ اکنون تست P1 به تأیید کاربر رسیده است.

14A-P3 (2026-12-06): P3.1 deferred-by-user؛ اولین نمونه در خروجی حفظ اما فعلاً gate کارایی گرم مستقل از آن است. P3.2 فرمان benchmark_scheduling_matrix روی همان view و read-only benchmark قبلی؛ تست و خروجی واقعی ماتریس هنوز لازم است. خطوط تاریخی P1/P2 بالا مربوط به زمان اجرای آن مراحل هستند.

14A-P3.3: کاربر موفقیت تست‌های P3.2 را تأیید کرد؛ JSON واقعی ماتریس، نقش/coverage داده، مرورگر و regression نهایی هنوز گزارش نشده‌اند. سه تست تکمیلی parity با fixture populated در هر دو نوع سند اضافه شد. [چک‌لیست پذیرش](ACCEPTANCE_14A.md) مرجع تکمیل Gate است؛ P3.1 تعویق پابرجاست. 14B هنوز شروع نشده است.

## تکمیل دامنه بازبینی — 2026-12-08
خواسته‌های جدید کاربر (عملکرد مرحله‌ای و تجمعی، ردیابی کامل تخصیص/رسید، ارتباط GIO/Packing، بازبینی milestone و تعطیلات) و یافته‌های بررسی استاتیک در بخش ۵ [REVIEW_ORDER_FORECAST_QUEUE.md](REVIEW_ORDER_FORECAST_QUEUE.md) ثبت شده‌اند. ترتیب پیشنهادی A1–A5 و موارد نیازمند تصمیم در همان سند؛ هیچ تصمیم معماری/فرمولی جدید به عنوان مصوب یا پیاده‌شده معرفی نمی‌شود. مرجع اجرایی تأییدشده تغییر نکرده؛ Seed و عملیات صف و 14B/14C همچنان متوقف‌اند.

## طراحی تقویم A1 — 2026-12-09 (آخرین وضعیت بازبینی)
[REVIEW_A1_CALENDAR_DESIGN.md](REVIEW_A1_CALENDAR_DESIGN.md) مرجع مصوبات A1 و Gateهای جدید است؛ طراحی تفصیلی A1 به تأیید کاربر رسیده، شامل نمایش یکپارچه تقویم‌های سفارش با منشأ رخداد. **مرحله جاری: تأیید قواعد دقیق A1.1 (زیرساخت مرکزی)، نه پیاده‌سازی یا تکمیل**. تأخیر منفی/قرمز، تعجیل مثبت/سبز و دو نمودار در A2. این وضعیت بر «design pending» قبلی و مرحله بعد صف در جدول تاریخی مقدم است؛ عملیات صف پس از بازبینی A1–A5 و تأیید مستقل. 14B/14C/Release/Merge متوقف. هیچ تغییر اجرایی انجام نشده.

## A1.1 — زیرساخت مرکزی پیاده‌سازی شد؛ پذیرش باز (2026-12-09)
قواعد A1.1 تأیید کاربر؛ دو مدل CalendarDefinition/CalendarVersion، services و migration 0014 + guards، تست‌های جدید و مستندات در همان تغییر. **مرحله جاری: اجرای آزمون PostgreSQL ایزوله و تأیید کاربر، نه A1.2**. [جزئیات A1 و ارتقای انتخابی سفارش‌ها](REVIEW_A1_CALENDAR_DESIGN.md) بخش‌های ۶–۷؛ قرارداد فعلی موتور، policy و صف بدون تغییر. آخرین نسخه اجرایی تأییدشده جدول هنوز همان 14A-P3.3 است؛ این تغییر هنوز تأیید تست ندارد. هیچ seed، backfill، release یا merge انجام نشده.

## پذیرش A1.1 و طراحی A1.2 — 2026-12-14 (وضعیت جاری)
A1.1 در کامیت اجرایی 60e0b52d80bc4bfb0f0a734c32930a40e09df91a به تأیید کاربر رسیده (تست‌ها و Migrationها مطابق انتظار؛ لاگ و شمارش دقیق دریافت نشده). **مرحله جاری: تأیید قواعد تفصیلی A1.2**، [طرح تعطیلات و استثناها](REVIEW_A1_2_HOLIDAYS_DESIGN.md). این وضعیت بر بخش‌های تاریخی پذیرش باز مقدم است. کدنویسی A1.2، provisioning، dataset و عملیات forecast هنوز شروع نشده‌اند. A1.3 و عملیات صف و 14B/14C/release/merge همچنان Gate مستقل دارند.

## A1.2 — داده تعطیلات و استثناها؛ پیاده‌سازی، پذیرش باز (2026-12-14)
[سند A1.2](REVIEW_A1_2_HOLIDAYS_DESIGN.md) بخش ۸ مرجع جاری است. ایران فقط جمعه تعطیل هفتگی؛ ۳ مدل، migration 0015، ۴ guard، import/preview/coverage/override/clone/publish، فرمان provisioning و دو فایل چین 2026/2027. dataset کامل ایران/گمرک هنوز تأیید نشده؛ هیچ import یا publish خودکار. در اجرای گزارش‌شده کاربر یک خطای تست رخ داد؛ اصلاح تست ثبت شده و مرحله بعد اجرای مجدد PostgreSQL و تأیید کاربر، سپس قواعد A1.3. آخرین کامیت اجرایی تأییدشده همچنان A1.1. موتور/Policy/Forecast/queue/UI و عملیات B–G/14B/14C/Merge بدون تغییر.

## A1.2 — اصلاح تست حفاظت (2026-12-15)
گزارش کاربر: ۲۸ تست، یک AttributeError در حذف از RelatedManager. فراخوانی تست به QuerySet.delete اصلاح شد و معیار حفاظت Published ثابت است. اجرای مجدد PostgreSQL و پذیرش کاربر باز است؛ [ماتریس آزمون](TEST_MATRIX.md) و [سند A1.2](REVIEW_A1_2_HOLIDAYS_DESIGN.md) مرجع جاری‌اند. هیچ تغییر اجرایی یا Migration جدید و شروع A1.3 وجود ندارد.

## 2026-12-15 — سیاست تست و Gate عملیاتی A1.2
کاربر موفقیت تست‌های بعد از اصلاح را اعلام کرد؛ لاگ و شمارش دقیق دریافت نشده. سیاست عمومی `--keepdb` برای توسعه روزمره بدون تغییر معیار یا نتیجه تست و clean DB برای پذیرش نهایی در [DEVELOPMENT](DEVELOPMENT.md) ثبت شد. پذیرش عملیاتی A1.2 با provisioning/import/coverage/idempotency در portal_test باز است؛ [OPERATIONS](OPERATIONS.md). A1.3 فقط پس از پذیرش و Gate قواعد مستقل.

## A1.2 user acceptance / A1.3 design gate — 2026-12-15
کاربر پس از دریافت دستورهای پذیرش عملیاتی اعلام کرد «خروجی تست ها مورد انتظار بود و تایید میشود. توسعه را ادامه بده». در این زمینه به‌عنوان تأیید کاربر برای عبور از A1.2 ثبت شد؛ خروجی خام فرمان‌ها، شناسه‌ها، شمارش و شواهد مستقل DB دریافت نشده. مرحله جاری: بررسی و تصویب [طرح تفصیلی A1.3](REVIEW_A1_3_ENGINE_INTEGRATION.md)، نه پیاده‌سازی. هیچ انتشار یا عملیات صف انجام نشده.

## A1.3a — اتصال نسخه مرکزی (2026-12-16)
ده قاعده و تقسیم‌بندی به تأیید صریح کاربر رسید. کد A1.3a و migration 0016 و تست‌های مرتبط در همین تغییر؛ [قرارداد و محدودیت‌ها](REVIEW_A1_3_ENGINE_INTEGRATION.md). مرحله جاری پذیرش A1.3a روی PostgreSQL ایزوله، نه آغاز A1.3b/c. Legacy و Forecast/queue بدون تغییر، هیچ عملیات DB/production/Merge انجام نشده. آخرین تست تأییدشده همچنان A1.2 به گزارش کاربر است.


## A1.3a — رفع خطای بررسی JSONField خالی در Django 4.2.0 (2026-12-17)
- نتیجه گزارش‌شده کاربر: smoke اختصاصی بدون خطا؛ Regression ۱۱۹ تست، ۱ شکست در `order.test_scheduling_portal.SchedulingPortalTests.test_calendar_weekdays_and_exception` (پاسخ ۲۰۰ به‌جای ۳۰۲). خطای فرم با بررسی مستقیم: `Constraint “wf_sched_calendar_link_pair” is violated.`
- علت: باگ Django 4.2.0 در ارزیابی `JSONField(None)` به‌عنوان JSON `null` به‌جای SQL NULL در `CheckConstraint.validate()`؛ upstream Django ticket #34754، اصلاح‌شده در سری 4.2.x. این اشکال در `full_clean()` برای تقویم Legacy بدون لینک ظاهر می‌شود، نه در قید صحیح PostgreSQL.
- تغییر محدود: فقط هنگام خالی بودن هر دو فیلد مرکزی، `WorkflowCalendar.validate_constraints()` بررسی ORM قید جفتی را کنار می‌گذارد؛ `clean()` همچنان هر حالت ناسازگار را رد می‌کند؛ UniqueConstraintهای دیگر، CHECK واقعی دیتابیس، triggerهای 0013 و 0016 و محافظت نسخه منتشرشده فعال می‌مانند. Migration، schema، requirement، engine، history و Forecast بدون تغییر.
- یک تست جدید (مجموعاً ۱۲ تست اختصاصی): `full_clean()` و ذخیره تقویم Legacy، حفاظت UniqueConstraint، رد دو حالت ناسازگار، و صحت `full_clean()` پس از لینک نسخه Published. تست پورتال موجود بدون تغییر معیار `302` نگه داشته شد.
- اجرای اصلاح در محیط دستیار امکان‌پذیر نبود؛ پذیرش باز. ابتدا `workflow.test_policy_calendar_link` و تست پورتال ناموفق را با `--keepdb` اجرا کنید، سپس Regression کامل یکسان با keepdb و clean؛ بدون Skip PostgreSQL و با حفظ test DB اختصاصی.


## الزام دائمی پذیرش صفحه‌به‌صفحه — 2026-12-17
از این پس هر فاز در کنار اجرای تست‌ها، باید به کاربر یک دستورالعمل کامل و واقعی آزمون UI با URL دقیق، نقش، داده، گام‌های مشاهده/کلیک، طراحی، اعتبارسنجی، رفتار/ماندگاری و معیار PASS بدهد؛ نتیجه مرورگر باید مستقل از تست فنی ثبت شود. [استاندارد سراسری](../PORTAL_ACCEPTANCE_STANDARD.md) و [چک‌لیست A1.3a](ACCEPTANCE_A1_3A_PORTAL.md) مرجع جاری هستند. طبق گزارش کاربر Regression keepdb پس از اصلاح موفق بوده؛ clean DB و پذیرش عملی هنوز باز است. A1.3a صفحه جدیدی برای attach/link تقویم مرکزی ندارد.


## اصلاحات خوانایی رابط زمان‌بندی — 2026-12-17 (پذیرش باز)
به درخواست کاربر، در فهرست سیاست‌ها وسط‌چین؛ در فرم تقویم انتخاب IANA timezone با UTC offset و راهنمای شناسه دستی؛ در فرم استثنا انتخاب تاریخ از تقویم شمسی با ذخیره میلادی و توضیح روشن تیک روز کاری/تعطیل؛ در فرم مرحله مثال elapsed/restart/overdue؛ در جزئیات همه بخش‌ها جدول سربرگ‌دار و استثناها مرتب بر اساس تاریخ واقعی شدند. تست‌های جدید و راهنمای دقیق مرورگر در [چک‌لیست A1.3a](ACCEPTANCE_A1_3A_PORTAL.md) آمده‌اند. این تغییر هنوز با Django/Chrome واقعی تأیید نشده و Gate باز است؛ درخواست‌های بعدی UI پس از پذیرش این بسته بررسی شوند.

### 2026-12-17 — اصلاح تراز سربرگ‌ها و راهنمای کاربرد مسیرها (پذیرش باز)
- بازخورد کاربر بعد از بسته UI: در `/workflow/scheduling/<ID>/` مقادیر ردیف‌ها وسط‌چین‌اند اما سربرگ‌ها همچنان وسط‌چین نیستند؛ مسیر فهرست `/workflow/scheduling/` نیز باید سربرگ و مقادیر هم‌تراز داشته باشد. علت ظاهری: استفاده از `text-center` روی `table` برای غلبه بر قواعد قالب Metronic روی `th` کافی نیست؛ اصلاح با CSS `thead > tr > th { text-align: center !important; }` فقط روی کلاس محدود `scheduling-policy-table` در دو قالب.
- توضیح «مسیرها» در خود صفحه جزئیات به فارسی و انگلیسی ثبت شد: مبدأ/مقصد، شرط، فعال بودن، اولویت مرتب‌سازی نه انتخاب قطعی، تفاوت `alternatives` و `parallel`، نمونه مفهومی حمل هوایی و عدم تغییر وضعیت واقعی سفارش. مطابق کد `configuration.validate_policy` مسیر فعال تعریف‌شده می‌تواند خروجی پیش‌فرض یک مبدأ را جایگزین کند؛ هشدار این رفتار در سند طراحی باقی است.
- فقط قالب‌های index/detail، CSS جدید و یک متد تست markup دو زبان به همراه مستندات تغییر می‌کنند؛ no schema/migration/seed/worker/queue/forecast/permissions/operational write. تست Django/مرورگر بعد از کامیت توسط دستیار اجرا نشده و پذیرش کاربر همچنان باز است. معیار اصلی بصری: computed `text-align:center` روی همه `th`های پنج جدول جزئیات و جدول فهرست با Chrome واقعی، در هر دو زبان و عرض موبایل/دسکتاپ؛ ردیف‌ها و دکمه‌ها حفظ شوند.

## A1.3b — پوشش تقویم در موتور (2026-12-19؛ وضعیت جاری، مقدم بر وضعیت‌های تاریخی بالا)
کاربر موفقیت تست‌های A1.3a را گزارش و پس از درخواست تأیید Migration و پذیرش عملی، صریحاً تأیید و درخواست پیاده‌سازی A1.3b کرد. این تأیید کلی کاربر است؛ لاگ خام و نتیجه مستقل تک‌تک موارد مرورگر دریافت نشده. مبنا `e9acba423416038dfb211422031dd79a1bcb10a9`، پشتیبان `backup/pre-a1-3b-20261219-e9acba42` با SHA برابر بررسی شد.
موتور اکنون metadata نسخه دقیق را از snapshot محلی می‌خواند، پوشش روزهای بررسی‌شده را در level هر component/operation جمع می‌کند و پیش‌بینی دارای تاریخ با پوشش ناقص را provisional می‌کند. مسیرهای متعدد/سناریوهای incomplete و cancelled و Legacy مطابق قبل. ۱۵ تست pure جدید + ۲۴ تست قبلی روی Python 3.12.16 = ۳۹ PASS؛ ۱۰۰۰ cross-check قطعی envelope با شمارش روزانه؛ syntax check موفق. دو تست Django جدید نوشته شده ولی Django/PostgreSQL در محیط دستیار در دسترس نبود. [پذیرش A1.3b](ACCEPTANCE_A1_3B_PORTAL.md) **باز**؛ A1.3c بعد از Gate فنی و عملی. هیچ UI، Migration، seed، publish، history revision، queue/worker، Sepidar، ارتقای سفارش و merge انجام نشده. پیاده‌سازی propagation و snapshot history/pin interface در A1.3c و UI در A1.4 باقی است.

## A1.3c — انتقال پوشش و ثبت provenance در تاریخچه (2026-12-19؛ سابقه)
A1.3b: کاربر موفقیت تست‌ها و سپس صریحاً «تست های عملی صفحات پرتال تایید میکنم» را اعلام کرد. نتیجه raw، تعداد و log clean/keepdb و شواهد هر مرورگر مستقل دریافت نشده‌اند؛ این پذیرش به گزارش کاربر ثبت شد. مبنا `8da4c4265893fc6145941929597f2f2848b2b191`، حساب mejomba، backup `backup/pre-a1-3c-20261219-8da4c426` با SHA برابر تأیید شد.
A1.3c: metadata versioned فقط برای linked policies، هشدار محاسبه با shipment/stage/component/route/scenario، حفظ actual و declared، first receipt از snapshot ذخیره‌شده با تبدیل timestamps به typed بدون محاسبه مجدد، نسخه تاریخچه 3 برای linked و 2/JSON/fingerprint قبلی برای Legacy. guard تطبیق map نسخه صریح در preview؛ per-order pin/override عملیاتی در A5 مانده. پیام در بخش‌های موجود Preview و diagnostics تاریخچه فقط هنگام وجود هشدار؛ UI مدیریت مرکزی A1.4. هیچ migration/seed/publish/queue/worker/backfill/merge/production write اجرا نشده. ۵۳ تست unittest pure (۸ جدید + ۴۵ قبلی) و py_compile ۱۱ فایل موفق؛ چهار تست Django جدید نوشته‌شده، اجرای واقعی PG/Django/مرورگر باز. [پذیرش A1.3c](ACCEPTANCE_A1_3C_PORTAL.md). بعد از Gate مستقل، A1.4؛ استفاده عملیاتی linked policy فقط پس از پذیرش کامل و مجوز مجزا.

پذیرش جزئی T08 در 2026-12-20 و اصلاح لینک Quick Packing: [راهنمای رگرسیون لیست سفارش](../../order/ORDER_LIST_FIX.md). پذیرش کامل A1.3c هنوز باز است.

آخرین گزارش کاربر 2026-12-20: T09 خودکار و T10 مطابق انتظار؛ تاریخچه سفارش‌های QA صفر؛ لینک Quick Packing تأیید. رگرسیون نهایی و تصمیم صریح استثنای تست تاریخچه مرورگر لازم است. [جزئیات](ACCEPTANCE_A1_3C_PORTAL.md).


## Portal completion — Phase 1A (2026-12-22)

Phase 0 was owner-accepted with the recorded T09 browser exception. Phase 1A separates operational GIO registration at trade approval onward from physical Packing eligibility and was accepted by the owner on 2026-12-23. The earlier portal_test audit found missing effective order/packing policies. Live activation remains a separate gate. [Phase 1A acceptance](ACCEPTANCE_PORTAL_PHASE1A.md).

PH1A-FIX-01 updated test fixtures and assertions for the scoped picker, dual capacity annotations, bilingual layout and permission short circuit. The pre-fix owner run at `6e157818` failed. Docker socket access was denied to the assistant during that correction. The owner subsequently ran the ten modules on the locally corrected source.

PH1A-FIX-02 addressed three rendering errors from the next owner run. Quick GIO initializes the full-page layout, and the HTTP test starts each request with empty theme registries. Docker denied the assistant access during that preflight. [Historical evidence and browser checks](ACCEPTANCE_PORTAL_PHASE1A.md).

PH1A-FIX-03 follows two subsequent manual failures. Preview identifies missing accounting prerequisites while retaining the original sales item for Sepidar. The weight form posts to the literal endpoint and the weight view now requests the existing object scope as a queryset. The owner previously reported successful PH1A-FIX-02 targeted, ten-module, clean DB and T01–T09 runs, with six check warnings, zero check errors and no pending migrations. The current [T10–T11 and technical gate](ACCEPTANCE_PORTAL_PHASE1A.md) records the outstanding owner evidence and commands.

PH1A-FIX-04 supplied the required purchase group in both test fixtures. The owner confirmed that GIO 18 lacked order currency and reported both preview and manual weight resolved. The original sales item remains the accounting reference. PH1A-CLOSE-01 records the owner's keepdb and clean PASS for both suites, T01–T09, manual zero and automatic reset PASS, and explicit closure. Earlier Django check and migration results are historical. [Evidence, commands and portal checklist](ACCEPTANCE_PORTAL_PHASE1A.md).

## Portal completion — Phase 1B

[PH1B-CLOSEOUT-01](ACTIVE_TASK.md#ph1b-closeout-01) مرجع جاری است. موارد زیر سابقهٔ مراحل پیاده‌سازی‌اند.

مبنای محلی `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و شاخهٔ پشتیبان `backup/pre-portal-completion-phase1b-20261223-aeb74313` مستقلاً تطبیق داده شدند. فاز ۱B روی این مبنا مدل مستقل، مسیر تأیید و محافظ گردش‌کار/ظرفیت دارد. گیت فنی PostgreSQL برای UX-01 گذشت. وضعیت پذیرش جاری در بخش‌های بعد ثبت شده است. [طرح و D1–D6](DESIGN_PORTAL_PHASE1B.md) | [فرمان‌ها و پذیرش فاز ۱B](ACCEPTANCE_PORTAL_PHASE1B.md).

PH1B-FIX-01 شناسه‌های SKU داده‌های مصنوعی را کوتاه و آزمون کنترل‌های UI قبلی را اصلاح کرد. مالک پس از گزارش اجرای موفق، تجربهٔ دو رابط جدا را رد کرد. PH1B-UX-01 آن را با یک DataTable، یک Selected Items و یک Save جایگزین می‌کند. گیت PostgreSQL clean و مشاهدهٔ مرورگر U01–U06 جداگانه ثبت می‌شوند. [پذیرش و فرمان‌ها](ACCEPTANCE_PORTAL_PHASE1B.md) · [نقطهٔ ادامهٔ کار](ACTIVE_TASK.md)

## PH1B-UX-02 — پالایش نمایش Quick Packing
مالک نمایش پیشنهاد تأییدشده به عنوان ردیف واقعی را تأیید کرد و درخواست آکاردیون ردشده‌ها، نام و زمان ثبت/تصمیم، تعداد کل سفارش، حذف ستون‌های مخفی و نمایش خوانای اعداد را داد. این تغییر UI/read-only metadata است؛ D1–D6، داده و Save بدون تغییرند. گیت و [سناریوهای U07–U10](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02) مستقل از PASS تاریخی UX-01 بودند. نتیجهٔ نهایی در بخش FIX-01 ثبت شده است.

### PH1B-UX-02-FIX-01

Add اکنون pk را مستقل از ستون‌های جدول از JSON می‌گیرد. گیت و شواهد قبلی در تاریخچه جدا هستند. [نتایج و پذیرش جاری](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02-fix-01) · [checkpoint](ACTIVE_TASK.md)

### PH1B-UX-03 — توقف بررسی معماری

مالک صریحاً U01–U10 نسخهٔ PH1B-UX-02-FIX-01 را پذیرفت. ویرایش مستقیم، قالب‌بندی زنده و کامنت‌های Packing در UX-03 هنوز پیاده‌سازی نشده‌اند. شناسهٔ ۶۴ بیتی هر سه مدل هدف در کل دامنهٔ فیلد ۳۲ بیتی کامنت قابل ذخیره نیست. [وضعیت ادامهٔ کار](ACTIVE_TASK.md#ph1b-ux-03) · [بررسی معماری](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-03)

### PH1B-UX-03 — ادامه با ذخیرهٔ ایزوله

مالک مدل اختصاصی Packing را تصویب کرد و مانع تاریخی بالا رفع شد. ویرایش مستقیم پیشنهاد، نمایش زندهٔ عدد و مودال کامنت مستقل روی worktree اجرا شده‌اند. Phase 1B باز و Phase 1C شروع‌نشده است. [آزمون و چک‌لیست U11–U16](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-03-manual-acceptance--u11u16) · [checkpoint](ACTIVE_TASK.md#ph1b-ux-03)

### PH1B-UX-04

پذیرش مالک برای UX-03 ثبت شد. ماندهٔ سفارش، تفکیک دیداری کامنت‌ها و پیوست در worktree آمادهٔ آزمون مالک‌اند. مالک محدودیت شناسهٔ `files.File` و دسترسی مستقیم media را پذیرفت. [طرح مصوب](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-04) · [گیت و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04) · [checkpoint](ACTIVE_TASK.md#ph1b-ux-04)

### PH1B-UX-05

U01–U22 طبق گزارش مالک برای checkpointهای مربوط PASS هستند. مانده و مجموع pending سایر اسناد مجاز مستقل‌اند. وضعیت گروه نخست به سابقهٔ UX-05 تعلق دارد. [گیت نهایی](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) · [طرح](DESIGN_PORTAL_PHASE1B.md#ph1b-closeout-01) · [راهنمای Quick Packing](../../order/SCHEDULING_QUICK_PACKING.md#ph1b-closeout-01)

## Shop supply tracking

[Supply Tracking authorization amendment and owner checks](../../factor/SUPPLY_SCHEDULING.md#tracking-authorization-amendment) · [Test matrix](TEST_MATRIX.md#supply-tracking-role-amendment). Owner technical PASS, six PostgreSQL tests in 11.627 seconds with isolation and teardown verified.

[SUPPLY-API-02 access, allocation rules and owner handoff](../../factor/SUPPLY_SCHEDULING.md#supply-api-02) · [Verification status](TEST_MATRIX.md#supply-api-02). This Portal read path does not change forecasting operations.

[SUPPLY-API-03 timeline, field dictionary, examples and isolated commands](../../factor/SUPPLY_SCHEDULING.md#supply-api-03) · [Acceptance matrix](TEST_MATRIX.md#supply-api-03). SUPPLY-API-02 and SUPPLY-API-03 passed their owner technical gates. Manual acceptance and Shop approval remain pending. No change to production automation.

[SUPPLY-API-04 Shop query contract, registry, examples and checklist](../../factor/SUPPLY_SCHEDULING.md#supply-api-04) · [Test matrix](TEST_MATRIX.md#supply-api-04). Owner technical PASS, 138/138 in 99.203 seconds with verified dedicated PostgreSQL teardown.

[SUPPLY-API-05 Shop integration guide and release checks](../../factor/SUPPLY_SCHEDULING.md#supply-api-05) · [Integrated regression and acceptance](TEST_MATRIX.md#supply-api-05). The owner passed the combined regression and benchmark before the role amendment.

[SUPPLY-API-06 independent Shop integration branch](../../factor/SUPPLY_SCHEDULING.md#supply-api-06) · [Owner results](TEST_MATRIX.md#supply-api-06). Publication approval covers only `feature/shop-supply-tracking-api`. Manual, consumer, development integration and production gates remain separate.
