# پذیرش پرتال PH1C-RELEASE-01

## PH1C-RELEASE-CLOSEOUT-01

**PH1C-RELEASE-01 — CLOSED / OWNER ACCEPTED / RELEASE FROZEN.** مالک پذیرش ستون آمادگی و فیلتر تاریخ پیش‌بینی شروع حمل را اعلام کرد. نتیجه‌های زیر گزارش مالک هستند. Codex آزمونی اجرا نکرد. بخش‌های FIX-01، FIX-02 و دستورهای قبلی سابقهٔ نسخه‌های مربوط‌اند. گیت این نسخه کامل است. [تحویل و فهرست commit](ACTIVE_TASK.md#ph1c-release-closeout-01) · [برنامهٔ ادغام](INTEGRATION_PORTAL_PHASE1C.md)

| گیت | نتیجهٔ مالک |
|---|---|
| Django تک‌متد اصلاح‌شده | ۱/۱ PASS |
| Django KeepDB | ۴۰/۴۰ PASS |
| Django Clean | ۴۰/۴۰ PASS |
| جمع اجراهای موفق Django | ۸۱ اجرای موفق، شامل تکرار آزمون‌ها در دو حالت DB |
| LiveServer | PASS، مالک خروجی نهایی `OK` را در log موجود بررسی کرد. |
| C01 | نمایش پیش‌بینی آمادگی Packing، PASS |
| C02 | تاریخ شروع حمل و فیلتر جزئی و کامل، PASS |
| C03 | حفظ ردیف‌های انتخاب‌شده و دادهٔ ذخیره‌نشده، PASS |
| C04 | تاریخ مشروط، نامعتبر و نامعلوم، PASS |
| C05 | رابط، پاسخ‌گویی مشاهده‌شده و مجوزها، PASS |

```text
PASS Chrome en 1440px: readiness filters, proposal balances and actions, live editing, independent comments, attachments, mixed Save
PASS Chrome fa 375px: readiness filters, proposal balances and actions, live editing, independent comments, attachments, mixed Save
Observed the deferred shared new-target.js flatpickr error.
```

مالک مشکل عملکردی تازه‌ای گزارش نکرد. خطای مشترک flatpickr همچنان طبق تصمیم مالک معوق است. پاسخ‌گویی در C05 مشاهدهٔ مالک است. زمان اجرا، latency، شمارش query و SQL plan برای گیت نهایی گزارش نشده‌اند. شواهد مستقل کارایی در این تحویل وجود ندارد. ادغام و QA نسخهٔ یکپارچه **NOT RUN — OWNER EXECUTION REQUIRED** هستند.

## PH1C-RELEASE-01-FIX-01

مالک موفقیت preflight PostgreSQL ایزوله را گزارش کرد. نخستین تلاش KeepDB هنگام import در خط ۸۹ `order/packing_picker_forecast.py` به علت تکرار `as_of__gte` متوقف شد. **BLOCKED — IMPORT-TIME SYNTAX ERROR — ZERO TESTS EXECUTED**. هیچ نتیجهٔ فردی ثبت نشده است. پس از اصلاح و بازبینی سرپرست، مالک همان گروه ۴۰ تستی زیر را ابتدا با KeepDB و سپس با تأیید هدف `test_portal_test` در حالت Clean اجرا کند. هر دو **NOT RUN — OWNER EXECUTION REQUIRED** هستند. این اصلاح UI جدید ندارد. [مراحل پرتال](#پذیرش-عملی-ستون-و-فیلتر) برای همان نسخه و با همان داده‌های مصنوعی لازم‌اند.

## PH1C-RELEASE-01-FIX-02

طبق گزارش مالک، پس از رفع خطای import، KeepDB روی PostgreSQL ایزوله هر ۴۰ تست را در 16.554 s اجرا کرد. ۳۹ PASS، یک failure، صفر error. در `test_picker_filter_invalid_dates_and_direct_requests` خط ۴۲۹، نخستین GET با `packing_ready_mode=other` و تاریخ امروز به جای ۴۰۰ پاسخ ۴۰۳ گرفت. حالت دوم `packing_include_gio=yes` در همان متد به دلیل توقف assertion اجرا نشد. در Django 4.2 دادهٔ GET جایگزین query string مسیر شد و `mode=unified` حذف شد. اکنون هر دو مورد با پارامترهای کامل در subTest بررسی می‌شوند. پاسخ ۴۰۳ برای درخواست محدود غیرمجاز همچنان لازم است.

**NOT RUN — OWNER EXECUTION REQUIRED**. پس از بازبینی سرپرست، preflight و آرایه‌های زیر را آماده کنید. ابتدا فقط متد اصلاح‌شده را اجرا کنید. پس از موفقیت، گروه کامل KeepDB و سپس Clean را طبق دستورهای زیر اجرا کنید. اجرای متمرکز باید یک تست موفق با صفر failure و error داشته باشد. این اصلاح UI جدید ندارد. پذیرش دستی موجود پس از موفقیت فنی برقرار است.

## گیت فنی

در ریشهٔ مخزن از [preflight قبلی](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-preflight) فقط تعریف‌های `dc` و `ph1b_preflight` را استفاده کنید. SHA و backup جدید را تطبیق دهید. فقط `test_portal_test` ایزوله، PostgreSQL، migration فعال، بدون runner هم‌زمان و با سرویس‌های بیرونی غیرفعال مجاز است. پیش از هر اجرای clean هدف بازسازی را دوباره تأیید کنید. در صورت شکست متوقف شوید.

```bash
git branch --show-current
git rev-parse HEAD refs/heads/backup/pre-portal-completion-phase1c-20261224-ff7181ca
dc ps
dc top web
ph1b_preflight && dc exec -T web python manage.py check
dc exec -T web python manage.py makemigrations --check --dry-run
dc exec -T web python manage.py showmigrations order workflow files
dc exec -T web python manage.py migrate --plan

suite=order.test_packing_proposals.PackingProposalTests
focus=(
  "$suite.test_picker_readiness_targets_and_bilingual_dates"
  "$suite.test_picker_readiness_live_partial_full_and_unknown"
  "$suite.test_picker_readiness_rejects_stale_evidence_without_writes"
  "$suite.test_picker_readiness_rejects_malformed_and_conflicting_revisions"
  "$suite.test_picker_readiness_sort_search_paging_and_query_growth"
  "$suite.test_picker_readiness_permission_and_mac_scope"
  "$suite.test_picker_filter_cutoff_modes_and_gio_opt_in"
  "$suite.test_picker_filter_unsaved_draft_and_departure_independence"
  "$suite.test_picker_filter_invalid_dates_and_direct_requests"
  "$suite.test_picker_filter_global_paging_search_and_stale_exclusion"
)
regression=(
  "$suite.test_unified_grid_search_scope_quantities_and_pagination"
  "$suite.test_unified_add_metadata_is_serialized_independently_of_columns"
  "$suite.test_mixed_save_edits_confirms_rejects_and_keeps_history_in_selected_items"
  "$suite.test_changed_capacity_and_stale_proposal_rollback_header_and_all_rows"
  "$suite.test_confirmation_revalidates_current_stage_gio_capacity_and_retries"
  "$suite.test_isolation_for_mixed_document_through_export_preview_and_evidence"
  order.test_packing_planning.PackingPlanningTests.test_original_packing_datatable_post
  order.test_allocation_milestones.PackingReadinessTests
  order.test_quick_packing_dates
  order.test_quick_packing_i18n
  order.test_quick_packing_brand_datatable
  order.test_quick_packing_price_visibility
)
ph1b_preflight && dc exec -T web python manage.py test "$suite.test_picker_filter_invalid_dates_and_direct_requests" --keepdb -v 2
ph1b_preflight && dc exec -T web python manage.py test "${focus[@]}" "${regression[@]}" --keepdb -v 2
dc top web
ph1b_preflight && dc exec -T web python manage.py test "${focus[@]}" "${regression[@]}" -v 2
```

انتظار ۱۰ تست متمرکز و ۴۰ تست مجموع بر اساس شمارش ایستا، صفر failure، error و skip و نتیجهٔ یکسان در دو حالت DB است. گروه دوم قرارداد عملیاتی، قیمت، برند، زبان، تاریخ و rollback را در مسیرهای درگیر کنترل می‌کند. در FIX-02 اجرای تک‌متد بالا پیش از گروه کامل الزامی است. از [فرمان‌های LiveServer و Chrome](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-final-qa-01-fix-02) با داده و media موقت و بدون انتشار cookie استفاده کنید. فقط harness به‌روز را اجرا کنید. کنترل دستی مستقل است. روی دادهٔ مصنوعی نماینده، تعداد query و زمان درخواست، صفحهٔ اول و آخر، جست‌وجو، هر دو جهت مرتب‌سازی، حالت خاموش، جزئی، کامل و انتخاب GIO و طرح SQL را ثبت کنید. محدودیت رشد query در تست حداکثر دو است. کندی وابسته به تعداد سفارش‌ها یا scan سنگین مانع انتشار تا بررسی است.

در دو ترمینال مجزا پس از preflight و بدون اجرای موازی دیگر، ابتدا LiveServer و سپس Chrome را اجرا کنید. فایل log خصوصی است.

```bash
umask 077
dc top web && ph1b_preflight &&
  dc exec -T web sh -c 'PACKING_UX03_SMOKE_HOST=$(hostname -i | cut -d" " -f1) python -m order.tests_js.packing_ux03_live' > /tmp/packing-ph1c-live.log 2>&1
```

```bash
node order/tests_js/packing_ux03_browser.mjs /tmp/packing-ph1c-live.log
```

انتظار یک آزمون LiveServer با خروجی نهایی `OK` و موفقیت هر دو زبان در Chrome است. با ثبت نسخه و نتیجهٔ مستقل، خطای قدیمی flatpickr طبق تصمیم پیشین تا اثبات اثر عملکردی معوق است.

### گیت ادغام پس از مجوز جداگانه

برنامهٔ جاری برای نسخهٔ یکپارچه و پایگاه‌های مستقل در [راهنمای ادغام](INTEGRATION_PORTAL_PHASE1C.md) است. دستورهای تاریخی زیر فقط سابقهٔ طراحی‌اند. تابع `ph1b_preflight` و نام‌های پایگاه QA پیشین برای ادغام کاربرد ندارند.

در محیط ادغام ایزولهٔ مالک، پس از کنترل graph و نصب clean و ارتقا، گروه‌های زیر را اجرا کنید. گزینهٔ A از تست‌های نسخهٔ پذیرفته‌شده استفاده می‌کند. گزینهٔ B گیت ستون و فیلتر را نیز دارد. در هر دو گزینه دستورهای preflight، کنترل DB و ثبت شمارش و خروجی واقعی الزامی‌اند.

```bash
integration=(
  order.test_packing_proposal_migration order.test_packing_comment_migration
  order.test_packing_proposal_concurrency order.test_packing_proposals
  order.test_packing_comments order.test_packing_attachments files.test_generic_file_regression
  order.test_gio_planning order.test_gio_redesign order.test_gio_registration_concurrency
  order.test_scheduling_portal order.test_scheduling_calendar_history
  workflow.test_policy_calendar_link order.test_allocation_milestones
  order.test_order_list_packing_links order.test_order_cancellation_save
  order.test_datatable_export order.test_order_list_brand_packaging
  order.test_trade_payment_filters order.test_trade_order_excel
  order.test_trade_payment_schedule_orm order.test_order_detail_packaging
  inquiry.test_train_pricing extra_data.test_train_item_costs
  factor.test_supply_schedule factor.test_sale_document_rmb micmod_base.test_quotation_supply
)
ph1b_preflight && dc exec -T web python manage.py test "${integration[@]}" -v 2
```

این گروه به دلیل تغییرهای هم‌زمان فهرست، پرداخت، export، لغو، تقویم، GIO، فرم فروش و مجوز فایل انتخاب شده است. شمارش نهایی وابسته به نسخهٔ ادغام‌شده است. در پرتال QA جست‌وجو و export کامل، پرداخت همراه فیلتر forecast، لینک Quick Packing، پیش‌نمایش GIO، فروش و صفحهٔ تقویم را با دادهٔ ساختگی بررسی کنید. [گیت انتشار](OPERATIONS.md#ph1c-release-01)

## پذیرش عملی ستون و فیلتر

**محیط** — `http://127.0.0.1:1000` طبق گیت قبلی. شناسهٔ واقعی پیش‌نویس ساختگی را جایگزین `<id>` کنید. دسترسی به ایجاد Packing یا ویرایش پیش‌نویس جاری و scope سفارش لازم است. نقش گزارش هر دو مجوز `order.view_order` و `workflow.view_workflowforecast` دارد. برای آزمون منفی، حساب مشابه بدون مجوز Forecast و حساب MAC با یک سفارش خارج از scope آماده کنید.

**داده** — پیش‌نویس editable و سفارش‌های خارجی ۱۰۰ واحدی با SKU و شمارهٔ مجزا در QA پرتال آماده شوند. A در تأیید نهایی بازرگانی با ثبت GIO برابر ۴۰، بدون Packing و دو تاریخ آیندهٔ معتبر برای اولین بخش و کل مانده. B در مرحله پرداخت با ۴۰ GIO و ۱۰ تخصیص در سند دیگر. C در همان مرحله با ۱۰۰ GIO و صفر تخصیص. D بدون revision، E دارای refresh در صف، F بازگشته پس از پیش‌بینی، G دارای مغایرت. دو پیشنهاد ۵۰ و ۴۰ برای A در دو پیش‌نویس قابل مشاهده و بیش از ۲۵ سفارش مجاز برای صفحه‌بندی آماده کنید. تاریخ‌ها از revision جاری و زمان تهران استخراج شوند. از fixture تست Django در پرتال استفاده نکنید. نبود داده BLOCKED است.

۱. در `http://127.0.0.1:1000/order/quick_packing/` و سپس `http://127.0.0.1:1000/order/quick_packing/<id>/` بخش Packing details را باز کنید. در پنل انتخاب، شماره، SKU، پارت، GIO، ظرفیت، کل، مانده، تاریخ ایجاد، شرح، مرحله، eligibility، آمادگی و Add را بررسی کنید. آمادگی قبل از Add است. Overview جدول انتخاب را پنهان می‌کند.
۲. A را جست‌وجو کنید. ظرفیت صفر، اولین بخش با برآورد موقت ورود و کل مانده با شرط ثبت GIO و پایان مرحله نمایش دارد. پیشنهادها مجموع ۹۰ هستند و از مانده کم نمی‌شوند. B ظرفیت ۳۰ و ماندهٔ ۹۰ و تاریخ مشروط کل مانده دارد. C اکنون آماده است. D بدون پیش‌بینی، E در انتظار refresh، F نامشخص و G مغایرت نشان می‌دهند.
۳. عنوان آمادگی را دو بار بزنید. تاریخ واقعی برای C مبنای امروز، برای B تاریخ کل مانده و برای A تاریخ اولین بخش است. نامشخص‌ها در هر دو جهت آخرند. با جست‌وجوی SKU و پارت، تغییر طول صفحه و رفتن به صفحهٔ بعد، تعداد کل و فیلترشده و نبود تکرار را کنترل کنید.
۴. Add روی A پیشنهاد و روی B ردیف واقعی ایجاد می‌کند. Propose روی B مسیر مستقل است. پس از جست‌وجو و مرتب‌سازی، ردیف انتخابی، مقدار، یادداشت و تصمیم باقی بمانند. تأیید بیش از ظرفیت در پیش‌نویس مصنوعی مستقل باید با rollback کامل رد شود. بعد از بازخوانی تخصیص تازه ایجاد نشده باشد. جمع، وزن، کارتن، ارز، قیمت، کامنت و پیوست مستقل بررسی شوند. ارسال خارجی انجام نشود.
۵. در Chrome انگلیسی LTR با عرض ۱۴۴۰ و فارسی RTL با عرض ۳۷۵ از منوی زبان تغییر دهید. تاریخ فارسی و ISO به همان روز اشاره کنند. ستون خوانا و اسکرول در پنل باشد. تغییر زبان داده‌های فرم را پاک نکند.
۶. بدون Forecast ستون غایب و Add مجاز فعال باشد. در Network پاسخ `http://127.0.0.1:1000/order/quick_packing_datatable/?mode=unified` بدون اطلاعات آمادگی باشد. در حساب MAC سفارش خارج از scope در شمارش و نتیجه غایب باشد. درخواست سند غیرمجاز ۴۰۳ بدهد. مسیر legacy بدون `mode=unified` ستون جدید ندارد.

۷. در هر دو مسیر، بالای جدول در پنل انتخاب، «آماده تا تاریخ پیش‌بینی شروع حمل» خاموش است. تاریخ خالی باید کنترل را غیرفعال و پیام درخواست تاریخ معتبر را نشان دهد. در فرم اصلی، تاریخ پیش‌بینی شروع حمل را برابر اولین تاریخ A بگذارید و Save نزنید. تغییر تاریخ به‌تنهایی فیلتر را فعال نمی‌کند. تاریخ خروج واقعی در بخش superuser را جدا تغییر دهید و ثابت ماندن نتیجه را کنترل کنید.
۸. فیلتر را روشن کنید. «حداقل بخشی از مانده» انتخاب اولیه است. A در روز برابر، B به دلیل ظرفیت جزئی و C به دلیل ظرفیت کامل دیده می‌شوند. D تا G خارج‌اند. تاریخ را یک روز عقب ببرید، مشروط به اینکه قبل از امروز نباشد. A حذف شود. تاریخ را به روز برابر برگردانید. جدول از صفحهٔ اول با همان جست‌وجو دوباره بارگیری شود.
۹. «کل مانده» را انتخاب کنید. فقط C از سه سفارش A تا C با شرط پیش‌فرض باقی می‌ماند. یک سفارش H با ۱۰۰ GIO قبل از مرحلهٔ پرداخت و تاریخ معتبر ورود برای کل مانده اضافه کنید. H در روز برابر وارد می‌شود. گزینهٔ «شامل تاریخ‌های نیازمند ثبت بیشتر GIO» را روشن کنید و تاریخ را برابر بزرگ‌ترین تاریخ معتبر کل A و B بگذارید. A و B با توضیح مشروط ظاهر شوند. خاموش کردن گزینه آن‌ها را حذف کند. مرتب‌سازی در هر حالت با تاریخ همان هدف و ظرفیت فعلی با امروز است.
۱۰. در حین تغییر حالت، تاریخ و جست‌وجو یک ردیف واقعی، یک پیشنهاد تازه، یادداشت، تصمیم و توضیح ذخیره‌نشده نگه دارید. پس از حذف سفارش از جدول، همه در بخش انتخاب‌شده باقی بمانند. در Network فقط درخواست DataTable با `packing_ready_by`، `packing_ready_mode` و `packing_include_gio` دیده شود. هنگام خاموش کردن، این پارامترها حذف، فهرست کامل بازگردانده و تاریخ فرم حفظ شود. فعال‌سازی مجدد به حالت جزئی و بدون GIO برگردد.
۱۱. تاریخ را پاک کنید، سال نامعتبر یا روز گذشته انتخاب کنید. فیلتر خاموش و غیرفعال و پیام تاریخ نامعتبر یا گذشته دیده شود. ظرفیت امروز به گذشته نسبت داده نشود. تقویم شمسی و میلادی باید همان روز را در درخواست بفرستند. درخواست ساختگی با تاریخ نامعتبر ۴۰۰ و درخواست فیلتر بدون مجوز ۴۰۳ بدهد. در پایان، بدون Save بازخوانی کنید و تاریخ ذخیره‌شدهٔ قبلی را ببینید.

برای هر سناریو نقش، نسخه، تاریخ، نتیجهٔ PASS / FAIL / BLOCKED / NOT RUN و شاهد پاک‌سازی‌شده ثبت شود. نتیجهٔ مالک فعلاً **NOT RUN** است.

## INT-MEJOMBA-01-FIX-02

The prior owner results concern the frozen feature. For the isolated rehearsal use the [integrated steps](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-02) at `http://127.0.0.1:19081` and its manifest for C01–C05. Record separate results for payment, GIO, reports, both exports and the [print workflows](../../factor/PRINT_ACCESS.md). The earlier host port and command examples are historical for this rehearsal. **NOT RUN — OWNER EXECUTION REQUIRED.**

## INT-MEJOMBA-01-FIX-13

The earlier C01–C05 results apply to the frozen feature. The integrated rehearsal has separate evidence and uses port 19081. The owner accepted the demonstrated behavior and deferred the remaining manual checks. Follow the [post-merge private-system checklist](INT-MEJOMBA-01-PORTAL.md) with an authorized production backup copy. Record manual outcomes independently of the accepted technical results. The historical synthetic instructions are specific to the rehearsal.
