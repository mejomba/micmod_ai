# پذیرش پرتال Phase 1B

## PH1B-CLOSEOUT-01

**Phase 1B — CLOSED / OWNER ACCEPTED.** مالک موفقیت همهٔ گیت‌ها را تأیید کرد. فاز ۱A قبلاً پذیرفته شده است. ثبت نهایی PH1B-CLOSEOUT-01 تکمیل شد. مالک در PH1B-GIT-CHECKPOINT-01 بستن رسمی فاز و یک commit محلی را تصویب کرد. انتشار انجام نشده است. Phase 1C شروع نشده است. موارد NOT RUN، شکست‌ها و فرمان‌های اجرای مجدد در بخش‌های بعد سابقهٔ همان نسخه‌ها هستند. این تحویل فقط مستندات است و UI جدید ندارد. [ماتریس](TEST_MATRIX.md#ph1b-closeout-01) · [checkpoint و فهرست فایل‌ها](ACTIVE_TASK.md#ph1b-closeout-01)

### شواهد گزارش‌شدهٔ مالک

| پذیرش | نتیجه |
|---|---|
| Phase 1A | [پذیرش قبلی](ACCEPTANCE_PORTAL_PHASE1A.md) |
| پرتال Phase 1B | U01–U22 همگی PASS در نسخه‌های مربوط |
| Django متمرکز UX-05 | 73/73 PASS در 20.470 s با keepdb |
| Node قالب‌بندی عدد | 5/5 PASS |
| PostgreSQL 19.0 ایزوله | preflight موفق، بررسی‌های migration و schema قبلاً موفق |
| Django نهایی | هر ۱۵ اجرای گروهی PASS، شامل ۷ گروه keepdb و ۸ گروه clean. نتیجهٔ متمرکز UX-05 جزو همین گیت است. |
| Chrome پس از FIX-02 | انگلیسی LTR در ۱۴۴۰ و فارسی RTL در ۳۷۵ هر دو PASS |
| LiveServer مستقل | PASS طبق گزارش نهایی مالک با خروجی `OK` |

| گروه | KeepDB | Clean |
|---|---|---|
| generic_files | PASS | PASS |
| ux05 | PASS | PASS |
| writers | PASS | PASS |
| gio | PASS | PASS |
| planning | PASS | PASS |
| operations | PASS | PASS |
| quick | PASS | PASS |
| adjacent | N/A | PASS |

گزارش مالک پس از PH1B-FINAL-QA-01-FIX-02

```text
PASS Chrome en 1440px: proposal balances and actions, live editing, independent comments, attachments, mixed Save
PASS Chrome fa 375px: proposal balances and actions, live editing, independent comments, attachments, mixed Save
Observed the deferred shared new-target.js flatpickr error.
```

برای سایر گروه‌ها شمارش، زمان و تعداد skip تازه گزارش نشده‌اند. میزان اجرای مراحل قبلی به گیت حاضر تعمیم داده نمی‌شود. به تصمیم مالک، خطای flatpickr تا اثبات اثر عملکردی معوق است. در این بازبینی فقط کد و مستندات به‌صورت ایستا بررسی شدند.

### تأیید نهایی LiveServer

مالک پایان موفق اجرای مستقل LiveServer را با خروجی زیر تأیید کرد. این گزارش جایگزین وضعیت قبلی «گزارش نشده» است. [آزمون سرور](../../order/tests_js/packing_ux03_live.py#L100) پس از سیگنال پایان مرورگر، وضعیت پایگاه، ثبت و رد پیشنهاد، ردیف واقعی، کامنت‌ها و بایت پیوست‌ها را بررسی می‌کند.

```text
grep -E 'PASS|FAIL|ERROR|Traceback|Ran [0-9]+ tests|^OK$' \
  /tmp/packing-ux05-live.log

OK
```

این شاهد از مالک است. شمارش، زمان و کد خروج فرایند جداگانه گزارش نشده‌اند. برای پذیرش Phase 1B اجرای دیگری لازم نیست. لاگ کامل و خط `UX03_READY` حاوی دادهٔ نشست هستند و باید خصوصی بمانند.

## PH1B-UX-01 — پذیرش انتخاب، ردیف‌ها و ثبت یکپارچهٔ Quick Packing

**سابقهٔ UX-01.** مالک اجرای موفق پس از PH1B-FIX-01 را گزارش کرد. تعداد، skip و حالت پایگاه آزمون در گزارش مشخص نیست. مالک رابط جست‌وجو و پنل جداگانه را رد کرد و مراحل عملی زیر جایگزین B01–B04 قبلی هستند. مالک فاز ۱A را در ۲۰۲۶-۱۲-۲۳ پذیرفت. تأییدهای ۱A به فاز ۱B تعمیم داده نمی‌شوند. [شواهد فاز ۱A](ACCEPTANCE_PORTAL_PHASE1A.md)

| مورد | شاهد |
|---|---|
| شاخه | `feature/workflow-scheduling-engine` |
| کامیت checkpoint مالک و HEAD تأییدشدهٔ Codex | `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` — `Accept Portal Phase 1A and approve Phase 1B design` |
| پشتیبان محلی | `backup/pre-portal-completion-phase1b-20261223-aeb74313`، مستقلاً برابر با SHA بالا. مانع تاریخی `.git/index.lock` برای ایجاد checkpoint رفع شد. |
| Git این مرحله | checkpoint مالک شامل ۱۷ فایل مجاز است. تغییرات ۱B unstaged هستند. فایل‌های محلی Docker، ابزارهای تست محیط و SQL خارج از دامنه‌اند. |
| شواهد محلی | ۱۷ فایل Python کامپایل شدند، نحو JavaScript و diff گذشتند و گراف ایستای ۱۵۲ migration در order با leaf جدید تطبیق داشت. پنج بلوک Bash و وجود ماژول‌های آزمون نیز بررسی شد. اجرای `python3 -m unittest order.test_gio_weight_math order.test_scheduling_business_rules -v` روی Python 3.12.3 شامل ۱۴ PASS و صفر خطا، شکست یا skip بود. |
| PostgreSQL قبل از PH1B-FIX-01 | گزارش مالک روی مبنای بالا: `Ran 22 tests in 49.987s. FAILED (failures=1, errors=1).` جزئیات keepdb/clean و skip گزارش نشده‌اند. |
| PostgreSQL پس از PH1B-FIX-01 | اجرای موفق به گزارش مالک. شمارش و حالت DB مشخص نیست. چک‌های UX-01 جداگانه ثبت می‌شوند. |

## سابقهٔ PH1B-FIX-01 — اصلاح fixture و بررسی کنترل‌های رابط قبلی

- خطای تست جداسازی از SKUهای بلندتر از سقف ۱۰ نویسهٔ `Item.sku` بود. سه کالای متمایز با `QA-SALES`، `QA-TRADE` و `QA-PROP` ایجاد می‌شوند. گروه خرید، پارت‌نامبر، نگاشت‌های مصنوعی سپیدار و تمام مقایسه‌های Excel، preview و شواهد عملیاتی حفظ شده‌اند.
- در تست CSRF و نقش‌ها، حضور یا غیبت `id="pk-proposal-add"` بررسی می‌شود. انتخابگر CSS هم‌نام روی نتیجه اثر ندارد. کنترل‌های Edit/Cancel/Confirm بعد از ثبت پیشنهاد بررسی می‌شوند. `can_edit_proposals` برای ویرایشگر true و برای خواننده و نقش مالی false است. صفحهٔ حداقلی تغییر مسئول این مقدار را ارائه نمی‌کند. انتظار ۴۰۳ برای POST بدون CSRF، POST و جست‌وجوی نقش‌های محدود و رد گردش‌کار نامعتبر یا سند قفل‌شده پابرجاست.
- fixture مرورگر از SKUهای کوتاه و ثابت استفاده می‌کند و عنوان‌های توصیفی سفارش و پارت‌نامبرهای قبلی را نگه می‌دارد. این مرحله UI جدید ندارد. تغییرها در تست و راهنمای دادهٔ مصنوعی‌اند. اجرای دوبارهٔ دو تست زیر برای سابقه نگهداری شده است. گیت جاری شامل آزمون‌های UX-01 و سناریوهای U01–U06 است.

## D1–D6 و نقاط تغییر

| تصمیم | رفتار اجراشده |
|---|---|
| D1 | allowlist مستقل `PackingProposal` از تأیید بازرگانی تا پرداخت / PACKING / GIO در شش مرحله. GIO صفر برای ذخیره مجاز است. مرحلهٔ زودتر، نهایی، ناشناخته، بسته، لغوشده، حذف‌شده، محلی یا انباری از ثبت و جست‌وجو خارج‌اند. Scope مستقل سفارش و شرط MAC حفظ می‌شود. |
| D2 | یک pending برای هر جفت Packing/Order با قید یکتایی شرطی و بررسی سرویس. ثبت در چند سند مجاز است و مصرف ظرفیت ندارد. تأیید در حضور ردیف واقعی فعال همان سفارش در همان سند رد می‌شود. پس از برنده‌شدن تأیید در رقابت، ایجاد واقعی بعدیِ همان سفارش در همان سند نیز رد می‌شود. |
| D3 | عملیات پیشنهاد فقط در پیش‌نویس معتبر با رخداد شناخته‌شده و سند باز مجاز است. خروج رو به جلو و حذف نرم با pending مسدودند. سندی که سابقهٔ پیشنهاد دارد پیش از خروج از پیش‌نویس به حداقل یک ردیف واقعی فعال نیاز دارد. بازگشت مجاز هیچ پیشنهادی را باز نمی‌کند. |
| D4 | سفارش، مقدار و یادداشت حداکثر ۲۵۵ نویسه. مقدار مثبت متناهی، حداکثر چهار رقم اعشار و سقف `999999999.9999`، محدود به ماندهٔ سفارش هنگام ایجاد/ویرایش. فرم و مسیر `save()` دقت را پیش از coercion ستون numeric بررسی می‌کنند. تأیید تبدیل و بازخوانی Decimal/float را مقایسه می‌کند و تنها کل مقدار را می‌پذیرد. |
| D5 | همان ویرایشگر پیش‌نویس، با مجوز مستقل سفارش. نقش فقط‌خواندنی، مالی یا فقط تغییر مسئول با آن نقش به‌تنهایی دسترسی نوشتن ندارد. ایجادکننده، آخرین عامل و زمان‌ها، نسخه و عامل/زمان خاتمه ثبت می‌شوند. FK والد، سفارش و عامل‌ها `PROTECT` است. اگر سفارش حذف نرم شود و از scope ویرایشگر خارج شود، تعیین تکلیف سابقه با superuser مجاز QA انجام می‌شود. ID یکتای ردیف واقعی scalar است. تکرار تأیید یا لغو با نسخهٔ درخواست خاتمه، همان نتیجه را در پیش‌نویس باز پس می‌دهد. حذف بعدی ردیف واقعی باعث ایجاد تخصیص دوم نمی‌شود. |
| D6 | جست‌وجو و نمایش مشترک‌اند. parser و جمع‌زن واقعی فقط ردیف‌های عملیاتی را پردازش می‌کنند. فهرست عادی هدر پیش‌نویس را نمایش می‌دهد. ظرفیت رزرو، تخصیص، وزن، کارتن، ارزش، خروجی Excel، نقاط عطف، رسید و payload تنها از دادهٔ عملیاتی تغذیه می‌شوند. کاهش یا حذف GIO که کسری تخصیص واقعی ایجاد یا تشدید کند مسدود است. |

- `order/models.py` و `order/migrations/0149_packing_proposal.py` مدل و قیدهای مقدار، وضعیت/نتیجه، نسخه و یکتایی pending را اضافه می‌کنند. وابستگی `order.0148_scheduling_saved_view` و مدل کاربر. تریگر و دادهٔ `0147`، backfill، seed، worker و فعال‌سازی سیاست در این تغییر جایی ندارند.
- `order/views.py`، `packing_proposals.py` و `packing_proposal_views.py` حالت یکپارچهٔ DataTable و قرارداد `proposal_commands` را فراهم می‌کنند. سقف هر Save برابر ۱۰۰ دستور پیشنهاد است. endpointهای قبلی همچنان با همان مجوز از writer مشترک استفاده می‌کنند.
- در عملیات موجود، ترتیب قفل Packing → Proposal → Order است. ساخت هدر در تراکنش خود مالک همان ردیف است. Quick و legacy Packing پس از والد، سفارش‌ها را می‌گیرند. درخواست چندسفارشی قفل‌ها را به ترتیب PK صعودی می‌گیرد. مسیرهای ویرایش گردش‌کار Order نیز هنگام تغییر مرحله یا مقدار همین Order را قفل می‌کنند. تأیید با `validate_new_packing_allocation`، `Order.validate_for_packing` و سازندهٔ ردیف Quick انجام می‌شود. درج ردیف واقعی، رویداد تریگر و نتیجهٔ proposal با یک commit یا یک rollback پایان می‌یابند.
- `order/gio_planning.py`، `order/forms.py` و `order/allocation_deletions.py` کاهش یا جابه‌جایی legacy و حذف نرم GIO/GIOItem را زیر قفل GIO و Order بررسی می‌کنند. حذف از مسیر GIO به مجوز حذف و scope والد نیاز دارد. قفل سپیدار حفظ می‌شود. `core/views.py`، `core/allocation_access.py`، `order/admin.py` و `workflow/admin.py` عملیات عمومی و مدیر را به مسیر مجاز محدود می‌کنند. در admin فیلدهای عملیاتی و workflow خواندنی‌اند و metadata مجاز همچنان قابل ویرایش است. ردیف‌های پیشنهاد در export عمومی یا admin عرضه نمی‌شوند.
- قالب‌های `quick_packing_create.html`، `proposals.html`، `proposal_row.html` و JS فقط چیدمان Selected Items و staging را فراهم می‌کنند. یک POST از دکمهٔ «ثبت پکینگ» انجام می‌شود. نقش تغییر مسئول صفحهٔ حداقلی قبلی را دارد.
- سه فایل `order/test_packing_proposals.py`، `test_packing_proposal_concurrency.py` و `test_packing_proposal_migration.py` HTTP، دامنهٔ مقدار و قیدها، جداسازی، rollback، migration و رقابت‌های PostgreSQL را پوشش می‌دهند. [ماتریس آزمون](TEST_MATRIX.md)

در UX-01، `packing_error_messages.py` علت خطای ردیف واقعی را به پیام قابل ترجمه وصل می‌کند. فرهنگ‌های فارسی و انگلیسی برچسب نوع، وضعیت و عملیات را دارند. هر شش فرهنگ پرتال، دو خطای جدید ردیف واقعی را پوشش می‌دهند. fixtureهای Query و Permission از درخواست Django استفاده می‌کنند و رگرسیون i18n برچسب‌های قالب ردیف را هم بررسی می‌کند.

## آزمون‌های فنی در محیط مالک

### PH1B Preflight

از ریشهٔ مخزن، پیش از اجرای تست‌های هدفمند، هر اجرای clean و اعمال migration پرتال، این preflight را اجرا کنید. در `dc top web` نیز نبودن runner دیگر را بررسی کنید. اگر شرطی شکست خورد، فرمان‌های بعدی را اجرا نکنید. فقط دیتابیس تست اختصاصی `test_portal_test` برای بازسازی clean است.

```bash
cd /home/mojtaba/w/micmod_ai
dc() { ./portal-test-dc "$@"; }
git rev-parse HEAD refs/heads/backup/pre-portal-completion-phase1b-20261223-aeb74313
git branch --show-current
dc ps
dc top web

ph1b_preflight() {
  dc exec -T web python manage.py shell <<'PY'
import os
from django.conf import settings
from django.db import connection

cfg = connection.settings_dict
test_db = connection.creation._get_test_db_name()
assert (cfg["ENGINE"], cfg["HOST"], cfg["NAME"], test_db) == (
    "django.db.backends.postgresql", "db", "portal_test", "test_portal_test",
), "Unexpected database target"
assert cfg["TEST"]["MIGRATE"] and None not in settings.MIGRATION_MODULES.values()
assert not settings.WORKFLOW_SCHEDULING_AUTO_ENABLED
for prefix in ("SEPIDAR_CUSTOM_API", "SHOP", "PRODUCT_API"):
    assert (os.getenv(f"{prefix}_HOST"), os.getenv(f"{prefix}_PORT")) == ("127.0.0.1", "9"), prefix
assert os.getenv("SHOP_URL") == "http://127.0.0.1:9/"
assert (os.getenv("SE_HOST"), os.getenv("SE_NAME")) == ("127.0.0.1", "disabled")
with connection.cursor() as cursor:
    cursor.execute(
        "SELECT current_database(), current_setting('server_version'), "
        "(SELECT count(*) FROM pg_stat_activity WHERE datname = %s)",
        [test_db],
    )
    portal_db, version, sessions = cursor.fetchone()
assert portal_db == "portal_test" and sessions == 0, (portal_db, test_db, sessions)
print(f"PostgreSQL {version}, portal={portal_db}, test={test_db}, active test sessions={sessions}")
PY
}
```

اجرای هدفمند PH1B-FIX-01 پس از تأیید preflight. انتظار اجرای دو تست با صفر failure و error است.

```bash
ph1b_preflight &&
  dc exec -T web python manage.py test \
    order.test_packing_proposals.PackingProposalTests.test_isolation_for_mixed_document_through_export_preview_and_evidence \
    order.test_packing_proposals.PackingProposalTests.test_csrf_roles_and_invalid_parent \
    --keepdb -v 2
```

برای گیت فنی فاز ۱B، بسته‌های کامل را به ترتیب اجرا کنید.

```bash
phase1b_new=(
  order.test_packing_proposals order.test_packing_proposal_concurrency
  order.test_packing_proposal_migration
)
phase1a_focused=(
  order.test_gio_weight_db order.test_gio_weight_math order.test_gio_sepidar
  order.test_gio_redesign order.test_gio_manual_review order.test_gio_manual_documents
)
phase1a_regression=(
  order.test_gio_planning order.test_gio_registration_concurrency
  order.test_packing_planning order.test_consolidation order.test_scheduling_milestones
  order.test_allocation_milestones order.test_quick_packing_workflow_row_edit
  order.test_gio_sepidar order.test_gio_redesign order.test_scheduling_center_trade
)
phase1b_regression=(
  order.test_quick_packing_document_permissions order.test_packing_workflow_stages
  order.test_packing_excel order.test_packing_overview order.test_packing_carton_size
  order.test_packing_carton_report order.test_packing_transport_schedule
  order.test_packing_sepidar order.test_packing_sepidar_ui order.test_allocation_history
  order.test_shipment_milestones
)
quick_packing=()
for file in order/test_quick_packing_*.py; do
  module=${file%.py}
  quick_packing+=("${module/\//.}")
done
ph1b_preflight &&
  dc exec -T web python manage.py check &&
  dc exec -T web python manage.py makemigrations --check --dry-run &&
  dc exec -T web python manage.py migrate order 0149_packing_proposal --plan &&
  dc exec -T web python manage.py findstatic order/js/packing_proposals.js --first &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${phase1b_new[@]}" --keepdb -v 2 &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${phase1a_focused[@]}" --keepdb -v 2 &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${phase1a_regression[@]}" --keepdb -v 2 &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${phase1b_regression[@]}" --keepdb -v 2 &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${quick_packing[@]}" --keepdb -v 2
```

پس از PASS همهٔ اجرای تکراری، در همان Bash و با preflight جدا پیش از هر clean:

```bash
ph1b_preflight &&
  dc exec -T web python manage.py test "${phase1b_new[@]}" --noinput -v 2 &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${phase1a_focused[@]}" --noinput -v 2 &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${phase1a_regression[@]}" --noinput -v 2 &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${phase1b_regression[@]}" --noinput -v 2 &&
  ph1b_preflight &&
  dc exec -T web python manage.py test "${quick_packing[@]}" --noinput -v 2
```

رگرسیون تکمیلی پیام‌ها، ارز، کنترل وزن و کارتن، تاریخچه، timeline و لینک‌های Quick Packing را در همان Bash اجرا کنید.

```bash
packing_adjacent=(
  order.test_packing_error_messages order.test_packing_carton_weight_input
  order.test_packing_currency_conversion order.test_packing_change_history
  order.test_packing_change_history_scope order.test_packing_workflow_timeline
  order.test_packing_xe_manual_entry order.test_order_list_packing_links
)
ph1b_preflight &&
  dc exec -T web python manage.py test "${packing_adjacent[@]}" --noinput -v 2
```

انتظار schema، «No changes detected» برای makemigrations و برنامهٔ افزایشی پیش‌بینی‌شده برای migrate است. PG concurrency باید واقعاً اجرا شود. پس از هر اجرا نام suite، SHA و حالت worktree، نسخهٔ PostgreSQL، تعداد pass/fail/error/skip و زمان را ثبت کنید. مشاهدهٔ اختلاف clean و keepdb یا migration اضافه blocker است.

### اعمال migration فقط برای مرورگر QA و توسط مالک

```bash
ph1b_preflight &&
  dc exec -T web python manage.py showmigrations order &&
  dc exec -T web python manage.py migrate order 0149_packing_proposal --plan
```

اگر مقصد `portal_test` و تنها عمل جدیدِ برنامه ایجاد مدل PackingProposal در `0149` است:

```bash
ph1b_preflight &&
  dc exec -T web python manage.py migrate order 0149_packing_proposal &&
  dc exec -T web python manage.py showmigrations order &&
  dc exec -T web python manage.py check
```

انتظار `[X] 0149_packing_proposal` و موفقیت check است. این کار خودکار انجام نشده است. هنگام بازگشت نسخه، وجود هر سابقهٔ پیشنهاد نیاز به تصمیم مالک برای نگهداری شواهد دارد. تست rollback مربوط به جدول خالی است.

## دادهٔ مصنوعی و نقش‌ها برای پذیرش U01–U06 — NOT RUN

**محیط** `http://127.0.0.1:1000`، پروژهٔ `portal-test`، DB پرتال `portal_test`. دادهٔ Django test DB در پرتال دیده نمی‌شود. ابتدا migration بالا، نقش‌ها و رکوردهای مصنوعی را تأیید کنید. برای هر مورد، محیط، نقش، شناسه‌های آزمایشی، تاریخ، PASS/FAIL/BLOCKED و مشاهدهٔ واقعی را ثبت کنید. تست‌ها از ارسال واقعی Sepidar یا Shop استفاده نمی‌کنند.

**داده و نقش‌ها.** یک کاربر فعال با `packing_user_p` و scope همان Order برای ساخت/ویرایش، عضو `packing_user_dep` برای مرحلهٔ بعد، کاربر مالی/فقط‌خواندنی/فقط تغییر مسئول، کاربر MAC با scope محدود و superuser QA برای admin آماده کنید. با سفارش‌های مصنوعی ۱۰۰تایی و SKU قابل جست‌وجو، موارد زیر را آماده کنید. یک سفارش با تأیید بازرگانی و GIO صفر، سفارش دوم با پرداخت / PACKING / GIO و GIO صفر، سفارش سوم در تأیید بازرگانی با GIO ۴۰، سفارش چهارم در پرداخت با GIO ۸۰ و وزن واحد ۲٫۵، و یک سفارش قبل از بازرگانی یا خارج از scope. سفارش‌ها باید `is_over=False` باشند. GIO مصنوعی با `http://127.0.0.1:1000/order/quick_gio/` ثبت می‌شود. از SKU و شمارهٔ واقعی مشتری استفاده نکنید.

اگر QA دادهٔ مصنوعی ندارد، پس از preflight و با نام کاربری QA جایگزین‌شده، بخش زیر dataset پایهٔ محدود را به‌صورت idempotent می‌سازد. کاربران نقش‌ها را جداگانه تنظیم کنید. اگر سابقهٔ قبلی با همان علامت پیدا شد، همان داده بررسی می‌شود و وضعیت آن بازنویسی نمی‌شود.

| SKU جست‌وجو | عنوان سفارش و پارت‌نامبر |
|---|---|
| `P1B-TRADE` | `PH1B-QA-TRADE` |
| `P1B-NOGIO` | `PH1B-QA-PAY-NOGIO` |
| `P1B-GIO40` | `PH1B-QA-TRADE-GIO40` |
| `P1B-READY` | `PH1B-QA-READY` |
| `P1B-READY2` | `PH1B-QA-READY2` |
| `P1B-TOTAL` | `PH1B-QA-TOTAL`، کل ۱۵۰ و GIO ۸۰ |
| `P1B-NUM` | `PH1B-QA-NUM`، کل ۷۰۰۰ و GIO ۵۰۰۰ |
| `P1B-PG01` تا `P1B-PG12` | سفارش‌های اضافی با مرحلهٔ بازرگانی برای صفحه‌بندی |
| `P1B-BEFORE` | `PH1B-QA-BEFORE` |

```bash
ph1b_preflight &&
dc exec -T -e PH1B_QA_EDITOR=replace-with-qa-editor web python manage.py shell <<'PY'
import os
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import connection, transaction
from django.utils import timezone
from extra_data.models import Item, ItemWeight, PurchaseGroup
from micmod_base.base import Currency
from order.models import GIO, GIOItem, Order
from workflow.models import WorkFlow

cfg = connection.settings_dict
assert (cfg["ENGINE"], cfg["HOST"], cfg["NAME"]) == ("django.db.backends.postgresql", "db", "portal_test")
assert not settings.WORKFLOW_SCHEDULING_AUTO_ENABLED
actor = get_user_model().objects.get(username=os.environ["PH1B_QA_EDITOR"], is_active=True)
assert actor.groups.filter(name="packing_user_p").exists()
trade = "تایید بازرگانی"
physical = "پرداخت / PACKING / GIO"
with transaction.atomic():
    group, _ = PurchaseGroup.objects.get_or_create(title="PH1B-QA-PURCHASE-GROUP")
    currency, _ = Currency.objects.get_or_create(title="ارز آزمون پکینگ", title_en="P1B-QA")
    for key, sku, stage, gio_qty in [
        ("TRADE", "P1B-TRADE", trade, 0), ("PAY-NOGIO", "P1B-NOGIO", physical, 0),
        ("TRADE-GIO40", "P1B-GIO40", trade, 40), ("READY", "P1B-READY", physical, 80),
        ("READY2", "P1B-READY2", physical, 30),
        ("TOTAL", "P1B-TOTAL", physical, 80), ("NUM", "P1B-NUM", physical, 5000),
        ("BEFORE", "P1B-BEFORE", "تایید مدیر فروش", 0),
        *((f"PAGE-{index:02}", f"P1B-PG{index:02}", trade, 0) for index in range(1, 13)),
    ]:
        marker = f"PH1B-QA-{key}"
        item = Item.objects.filter(sku=sku, part_number=marker, purchase_group=group).first()
        if item is None:
            assert not Item._base_manager.filter(sku=sku).exists(), sku
            item, = Item.objects.bulk_create([Item(sku=sku, part_number=marker, purchase_group=group)])
        ItemWeight.objects.get_or_create(sku=item, creator_user=actor, defaults={"weight": 2.5})
        order = Order._base_manager.filter(order_title=marker, creator_user=actor).first()
        if order is None:
            order = Order.objects.create(
                order_title=marker, item=item, item_trade=item, creator_user=actor,
                quantity={"TOTAL": 150, "NUM": 7000}.get(key, 100),
                price_trade=20, currency=currency, buy_operator="me",
            )
            event = WorkFlow.objects.create(
                content_type=ContentType.objects.get_for_model(Order), object_id=order.pk,
                state=stage, current_state_name=stage, wf_status=3, to_user=actor,
                creator_user=actor,
            )
            Order.objects.filter(pk=order.pk).update(last_work_flow=event)
            if gio_qty:
                gio = GIO.objects.create(gio_date=timezone.localdate(), creator_user=actor, description=marker)
                GIOItem.objects.create(gio=gio, order=order, quantity=gio_qty, creator_user=actor)
        else:
            assert (order.item_id, order.item_trade_id) == (item.pk, item.pk), marker
        print(sku, marker, order.pk, order.order_number)
PY
```

برای SKU خارج از scope از کاربر QA دوم با تیم جدا استفاده کنید، یا سفارش `PH1B-QA-TRADE` با `buy_operator=me` را با کاربر MAC مجاز ساخت آزمایش کنید. برای پیش‌نمایش مثبت Sepidar، یک **نگاشت مصنوعی** روی کالای اصلی فروش و مقصد آزمایشی ۲ انتخاب کنید. اگر نگاشت و رسید مصنوعی قابل تهیه نیست، بررسی مثبت U05 در حالت BLOCKED ثبت می‌شود. سوابق تأیید و لغو را برای تکرار پذیرش به pending تبدیل نکنید. برای دور بعد Packing مصنوعی تازه بسازید.

### U01 — انتخابگر مشترک و ساخت ترکیبی

1. با مدیر QA دارای مجوزهای موجود و سپس با عضو مجاز `packing_user_p` به `http://127.0.0.1:1000/order/quick_packing/` بروید. نوع حمل Air را انتخاب کنید. در **جزئیات پکینگ**، جدول Orders را در ستون انتخابگر و **اقلام انتخاب‌شده / Selected Items** را در سمت فرم پیدا کنید. دکمهٔ **ثبت پکینگ / Save Packing** در نوار عملیات پایین است.
2. در همان جست‌وجوی جدول به‌ترتیب `P1B-READY`، `PH1B-QA-TRADE` و شمارهٔ چاپ‌شدهٔ سفارش را وارد کنید. در جدول، کنترل جزئیات سپس ستون‌های شمارهٔ سفارش، SKU، پارت‌نامبر، GIO، ظرفیت واقعی، ماندهٔ سفارش، تاریخ، شرح، مرحله، وضعیت و افزودن قرار دارند. کنترل جزئیات همان سطر را باز می‌کند و نقش فاقد مجوز قیمت مبلغی در آن نمی‌بیند. برای READY پیش از هر تخصیص، GIO=۸۰، ظرفیت=۸۰ و ماندهٔ سفارش=۱۰۰ است. برای TRADE هر دو مقدار GIO و ظرفیت صفر و ماندهٔ سفارش ۱۰۰ است و علت مرحله دیده می‌شود. برای NOGIO علت GIO دیده شود. BEFORE و سفارش خارج از scope هیچ نتیجه‌ای نداشته باشند.
3. با جست‌وجوی خالی، مرتب‌سازی ظرفیت و فیلتر ستون SKU را بررسی کنید. سپس فیلتر `P1B-PG` و اندازهٔ صفحهٔ ۱۰ را بزنید. ۱۰ مورد در صفحهٔ نخست و ۲ مورد متمایز در صفحهٔ بعد باشند. یک سفارش واجد هر دو عمل فقط یک ردیف جدول دارد. با «＋» روی READY یک ردیف واقعی بسازید و مقدار را به ۱۰ تغییر دهید. با همان «＋» روی TRADE ردیف پیشنهادی بسازید، مقدار ۶۰ و یادداشت `QA U01` را بنویسید. گزینهٔ **پیشنهاد / Propose** روی READY نیز باید بتواند در همان سند یک پیشنهاد صریح بسازد. آن نمونهٔ اضافی را پیش از ثبت بردارید.
4. در همان ظرف، ردیف واقعی بالا و پیشنهاد با نشان نوع و «ذخیره‌نشده» بلافاصله پایین آن است. ردیف پیشنهاد شماره، SKU، پارت، مرحله، ظرفیت، eligibility، مقدار و یادداشت دارد. فیلدهای کارتن، وزن، حجم، قیمت، انبار و رسید فقط برای ردیف واقعی عرضه می‌شوند. جست‌وجوی دوم، پنل و دکمهٔ ذخیرهٔ دیگری وجود ندارد. در DevTools فقط یک POST به مسیر ساخت Quick ببینید. بعد از رفتن به `http://127.0.0.1:1000/order/quick_packing/<packing_id>/` و refresh، مقدار واقعی ۱۰، پیشنهاد Pending ۶۰ و یادداشت باقی بمانند. جمع واقعی فقط ۱۰ باشد.
5. این روند را با NOGIO در سند تازه، فقط با یک پیشنهاد تکرار کنید. بعد از refresh پیشنهاد در همان ظرف، جمع واقعی صفر و هدر در `http://127.0.0.1:1000/order/packing/list/` دیده شود. در دو سند روی یک سفارش پیشنهاد pending مجاز است. در هر سند تنها یک pending. دادهٔ آزمایشی را با ایجاد سند تازه برای دور بعد حفظ کنید.

### U02 — ویرایش و چند تصمیم در یک Save

1. URL ویرایش سند U01 را باز کنید. از READY در سند مصنوعی دیگری یک پیشنهاد صریح ۶۰ بسازید و با Save ثبت کنید. در همان سند پیشنهاد TRADE را هم ذخیره کنید. سپس ردیف واقعی READY2 را با مقدار ۵ به‌صورت ذخیره‌نشده اضافه کنید. اگر READY2 قبلاً به همین سند افزوده شده، مقدار همان ردیف را ۵ واحد تغییر دهید.
2. روی پیشنهاد READY **ویرایش پیشنهاد** را بزنید، مقدار ۴۰ و یادداشت `QA U02` را وارد کنید و **تأیید تخصیص** را بزنید. روی پیشنهاد TRADE **رد پیشنهاد** را بزنید. نشان تصمیم‌های در انتظار ذخیره کنار همان ردیف‌ها دیده شود. با **Undo** می‌توان تصمیم را برداشت و دوباره صریحاً تعیین کرد. پیش از Save، تب دیگری همان سند را باز کند و هر دو پیشنهاد را Pending ببیند.
3. یک بار Save کنید. بعد از refresh یک ردیف واقعی ۴۰ از READY با نشان «واقعی · تأیید پیشنهاد»، یک تاریخچهٔ ردشدهٔ TRADE در پایین، و ردیف واقعی دیگر با تغییر مستقل‌اش دیده شوند. READY نباید در تاریخچهٔ ردیفی تکرار شود. سپس فقط همان تخصیص مصنوعی تأییدشده را در پیش‌نویس حذف کنید. سابقهٔ «تأییدشده · ردیف واقعی حذف شده» پایین ظرف دیده شود.

### U03 — اعتبارسنجی زنده، نمایش خطا و rollback

1. در ویرایش Quick، مقدار یک پیشنهاد را به‌ترتیب ۰، اعشار پنج‌رقمی، `1000000000`، بیش از ماندهٔ سفارش و یادداشت بیش از ۲۵۵ نویسه امتحان کنید. محدودیت فیلد یا پاسخ خطای سطر باید دیده شود. هم‌زمان توصیف هدر و یک ردیف واقعی معتبر را تغییر دهید. بعد از پاسخ ناموفق، ورودی‌ها در همان تب بمانند و تب دوم هیچ تغییر ذخیره‌شده‌ای نبیند.
2. یک پیشنهاد NOGIO و یک GIO40 با مرحلهٔ بازرگانی را صریحاً تأیید و Save کنید. علت GIO یا مرحله روی سطر ظاهر شود. برای انجام آزمایش با ظرفیت ۴۰، مرحلهٔ GIO40 را فقط از گردش مجاز آزمایشی `http://127.0.0.1:1000/order/view/<order_id>/` به پرداخت ببرید. نیاز به پرداخت یا ارسال واقعی یعنی BLOCKED. مقدار ۶۰ با گزارش ظرفیت رد شود. مقدار را به ۴۰ اصلاح و صریحاً تأیید کنید.
3. برای یک سفارش مصنوعی آماده، پس از انتخابِ ردیف واقعی، در محیط QA توسط نقش مجاز GIO آن را کاهش دهید. ذخیرهٔ مقدار قدیمی باید با خطای همان ردیف برگردد. نباید پیشنهاد جای آن ایجاد شود. در همان سند اگر برای سفارش یک ردیف واقعی فعال وجود دارد، تأیید پیشنهاد همان سفارش با تعارض رد شود.
4. دو تب یک پیشنهاد را در نسخهٔ یکسان باز کنند. در تب اول ویرایش و Save کنید. تب دوم تغییر نسخه را با ۴۰۹ و پیام تازه‌سازی ببیند و ورودی‌اش حفظ شود. برای تأیید، replay همان درخواست POST در نشست QA (همان revision و مقدار) نباید تخصیص دوم بسازد. در دو سند رقابت برای ظرفیت باید تنها به اندازهٔ ظرفیت زنده تخصیص بدهد.

### U04 — گذار، GIO و دسترسی

1. با ردیف ذخیره‌نشده یا تصمیم مرحله‌بندی‌شده، **مرحلهٔ بعد / Next** را بزنید. پیام «ابتدا تغییرات ردیف‌ها را … ذخیره کنید» و حفظ ورودی‌ها انتظار می‌رود. با Pending ذخیره‌شده، گذار Quick و `http://127.0.0.1:1000/order/packing/view/<packing_id>/` رد شوند. حذف والد Pending از `POST http://127.0.0.1:1000/core/delete/` با CSRF و JSON شامل `app_label:"order"`، `model:"packing"`، `object_id:<packing_id>` نیز باید ۴۰۹ بدهد.
2. پس از رد همهٔ Pendingها، خروج از سند بدون ردیف واقعی همچنان رد شود. با دست‌کم یک ردیف واقعی و بدون Pending، انتقال و بازگشت مجاز را انجام دهید. هیچ سابقهٔ بسته‌ای دوباره Pending نشود. در `http://127.0.0.1:1000/admin/order/packing/<packing_id>/change/` حذف سخت و تغییر مستقیم گردش‌کار در دسترس نباشند. در صفحات ویرایش `packingitem`، `gioitem` و `workflow/workflow` دادهٔ عملیاتی حفاظت شود.
3. برای نمونهٔ مصنوعی با تخصیص واقعی ۴۰ و GIO ۴۰، `http://127.0.0.1:1000/order/quick_gio/<gio_id>/` را باز کنید. آیکن مداد کنار ردیف، فرم `/order/gioitem/update/<gio_item_id>/` را باز می‌کند. Quantity را ۳۹ کنید و ذخیره بزنید. خطا و مقدار قبلی ۴۰ انتظار می‌روند. حذف ردیف با آیکن سطل و حذف والد از `/order/gio/list/` (برای نقش دارای حذف) نیز باید رد شوند. در نمونهٔ جدا فقط با پیشنهاد، کاهش یا حذف مجاز GIO با نقش درست و بدون قفل سپیدار ظرفیت رزروشده‌ای ندارد.
4. URL ویرایش Quick و `http://127.0.0.1:1000/order/quick_packing_datatable/?mode=unified&packing=<packing_id>&action=initialize` را با نقش مالی، خواننده و تغییرمسئول باز کنید. نقش‌های فاقد ویرایش پاسخ ۴۰۳ برای DataTable و POST تغییر پیشنهاد می‌گیرند. خواننده دارای scopeهای سند و سفارش بتواند سوابق را بخواند. نقش تغییرمسئول همان نمای حداقلی را ببیند. POST بدون CSRF پاسخ ۴۰۳ دارد. MAC با scope محدود سفارش خارج از scope را در جدول یا تغییر مستقیم نبیند. تغییر پیشنهاد در سند قفل‌شده یا خارج از پیش‌نویس با ۴۰۹ رد شود.

### U05 — جداسازی عملیاتی

1. در Details ردیف واقعی READY با مقدار ۱۰، شمارهٔ کارتن `QA-C-1`، تعداد کارتن ۲ و اندازهٔ `40*30*20` ثبت کنید. با نقش دارای قیمت، مقدار ۱۰، وزن ۲۵، کارتن ۲، حجم محاسبه‌شده و ارزش ۲۰۰ در ارز `P1B-QA` را در **نمای کلی / Overview** بخوانید. `http://127.0.0.1:1000/order/quick_packing/<packing_id>/?export_excel=1` را باز کنید. منشأ هر ردیف فایل را ثبت کنید. در نمونهٔ دارای رسید مصنوعی ۸، خرابی صفر و مقصد ۲، `http://127.0.0.1:1000/order/quick_packing/<packing_id>/sepidar/preview/` را ثبت کنید. Send را فشار ندهید.
2. یک پیشنهاد ۶۰ روی سفارش دیگر اضافه و Save کنید. حجم، کارتن ۲، وزن ۲۵، مقدار واقعی ۱۰، ارزش قبلی و رسید ۸ در Overview، فایل و preview یکسان باقی بمانند. شناسهٔ سفارش پیشنهادی در Excel، payload preview، رسید، تاریخچهٔ تخصیص و جدول عملیاتی حمل نباشد. مسیر حمل موجود `http://127.0.0.1:1000/order/packing/transport-schedule/` را باز کنید و فیلتر و بازکردن جزئیات را بررسی کنید.

### U06 — ظاهر، زبان و کار با صفحه‌کلید

1. U01 و U02 را در فارسی RTL، انگلیسی LTR و عرض حدود ۳۷۵ و ۱۴۴۰ پیکسل بازبینی کنید. در ناحیهٔ انتخاب و اقلام، اسکرول افقی در عرض کم داخل جدول بماند. ترتیب ردیف‌ها واقعی، باز، تاریخچه باشد. نشان‌های متنی نوع و نتیجه بدون اتکا به رنگ خوانا باشند. فیلدهای مقدار و یادداشت در عرض کم زیر هم قرار بگیرند. عنوان و دکمهٔ Save و فیلترها قابل دسترسی بمانند.
2. با Tab و Enter از دکمهٔ افزودن به مقدار و یادداشت و سپس ویرایش، تأیید، رد و Undo بروید. متن تصمیم صریحاً در سطر نمایش داده شود. در زمان Save دکمه‌ها غیرفعال و وضعیت «در حال ذخیره» مشخص باشد. در خطا تمرکز/اسکرول سطر و پیام مربوط به سفارش امکان اصلاح در همان صفحه را بدهد. در ردیف واقعی، **اطلاعات بیشتر** و سپس **ویرایش ردیف** را باز کنید. شماره/تعداد کارتن، سایز، حجم، وزن ناخالص، برند، دسته و شرح باید طبق مجوز قابل ویرایش و پس از Save قابل بازخوانی باشند. رسید، خرابی و مقصد انبار را با نقش و مرحلهٔ دارای دسترسی در همان فرم موجود بررسی کنید. دکمهٔ تاریخچهٔ همان سطر و فیلدهای مجاز سربرگ (نوع حمل، شرح و ارز برای نقش مالی مجاز) با اضافه‌شدن پیشنهاد قابل استفاده باشند.

## شواهد اجرای PH1B-UX-01

Codex در ۲۰۲۶-۱۲-۲۳ روی worktree فاز ۱B بالای `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و تنظیمات `_keenthemes.settings` در پروژهٔ `portal-test` اجرا کرد. preflight، PostgreSQL 19.0 و هدف اختصاصی `test_portal_test` را پیش از هر بسته تأیید کرد. هر سلول تعداد اجرا و زمان گزارش‌شدهٔ Django را نشان می‌دهد.

| بسته | keepdb | clean، بدون keepdb | نتیجه |
|---|---:|---:|---|
| فاز ۱B، سرویس و HTTP، رقابت و migration | 26 / 56.649 ثانیه | 26 / 60.300 ثانیه | PASS |
| فاز ۱A، focused | 95 / 10.743 ثانیه | 95 / 11.935 ثانیه | PASS |
| فاز ۱A، regression | 172 / 24.506 ثانیه | 172 / 23.006 ثانیه | PASS |
| رگرسیون عملیاتی فاز ۱B | 129 / 4.479 ثانیه | 129 / 4.416 ثانیه | PASS |
| همهٔ test_quick_packing_* | 147 / 0.723 ثانیه | 147 / 0.334 ثانیه | PASS |
| پیام‌ها، ارز، کارتن، تاریخچه، timeline، XE و لینک Quick | — | 61 / 0.321 ثانیه | PASS |

گیت اصلی در هر حالت ۵۶۹ اجرا داشت. هم‌پوشانی برچسب‌های بسته‌ها در این مجموع به‌عنوان اجرای جدا شمرده شده است. خطا، شکست و skip صفر بودند. بستهٔ `test_quick_packing_*` مجموعهٔ بدون DB است و Django برای آن DB نساخت. چهار بستهٔ DB در حالت clean جداگانه `test_portal_test` را ساختند و پس از موفقیت حذف کردند. ۶۱ آزمون تکمیلی فقط در clean اجرا شدند. مجموع clean با آن‌ها ۶۳۰ اجرا و صفر خطا، شکست یا skip بود. ۱۱ آزمون هدفمند پس از اصلاح با keepdb در ۰٫۵۴۷ ثانیه PASS شدند. شواهد شکست‌های میانی و علت اصلاح در [ACTIVE_TASK](ACTIVE_TASK.md) ثبت شده‌اند.

`manage.py check` با شش هشدار شناخته‌شده و صفر خطا پایان یافت. `makemigrations --check --dry-run` تغییر و `migrate order 0149_packing_proposal --plan` عملیات پیدا نکرد. `findstatic` مسیر فایل را یافت. فایل JS و شش فرهنگ از درخواست HTTP لوپ‌بک `/assets/` با فایل‌های محلی تطبیق داشتند. بررسی syntax و smoke در Node با DOM جایگزین و بررسی نحو قطعه‌های Bash/Python انجام شدند. شواهد عملی U01–U06 از مالک جداگانه ثبت می‌شوند.

## ثبت شواهد و توقف

| مورد | شاهد | نتیجه |
|---|---|---|
| پس از PH1B-FIX-01 | موفق به گزارش مالک. شمارش و حالت DB ارائه نشده است. | گزارش مالک |
| U01–U06 | مشاهدهٔ واقعی مرورگر هنوز ثبت نشده است. | NOT RUN |
| فاز ۱B | بسته‌های اصلی در هر دو حالت و بستهٔ تکمیلی در clean PASS شدند. پذیرش صریح مالک هنوز ثبت نشده است. | باز |

به ازای هر سناریو، محیط، نقش، تاریخ، شناسه‌های مصنوعی، مقدار مشاهده‌شده و PASS/FAIL/BLOCKED/NOT RUN را ثبت کنید. تاریخچهٔ آزمایشی را به Pending برنگردانید. فاز بعد تا پذیرش مالک باز نمی‌شود.

## PH1B-UX-02

**سابقهٔ اولیهٔ UX-02.** اجرای ثبت‌شده در آن دور به آزمون‌های ایستا محدود بود. گزارش بعدی مالک ۱۹ آزمون و دو خطای `KeyError: pk` داشت. وضعیت اجرای مستقل و اصلاح در بخش FIX-01 آمده است. مالک در این دور فقط مشاهدهٔ «پیشنهاد تأییدشده به عنوان ردیف اصلی» را تأیید کرده است؛ سایر گام‌های U01–U06 را نمی‌توان PASS دانست. UX-01 گیت تاریخی خود را حفظ می‌کند اما تغییر جدید باید دوباره آزمون شود. HEAD و backup همان مبنای بالا، بدون commit یا migration جدید.

### شواهد تاریخی UX-02

- `node order/tests_js/packing_numeric_display.test.js` — دو PASS، صفر fail/skip (فرمت اعشاری و grouping، عدم تغییر value/defaultValue).
- `python3 -m unittest order.test_gio_weight_math order.test_scheduling_business_rules -v` — ۱۴ PASS، صفر failure/error/skip.
- compileall چهار فایل Python تغییرکرده، node --check فایل مستقل و inline JS پس از جایگزینی template expressions، خواندن شش JSON و کلیدهای جدید fa/en، git diff --check: PASS. بررسی inline با template substitutions جایگزین رندر Django نیست.
- `docker ps` و `./portal-test-dc ps`: permission denied روی Docker socket. Django روی Python میزبان نصب نیست. هیچ DB preflight یا suite مربوط به Django، migration plan و asset HTTP و مرورگر این increment اجرا نشده است. پیش از پذیرش ابتدا در Bash همان بلوک dc و ph1b_preflight و آرایه‌های بسته‌های بالا را تعریف کنید. Docker/running test target را طبق همان preflight بررسی کنید؛ اجرا موازی نباشد:

```bash
node order/tests_js/packing_numeric_display.test.js
dc top web &&
ph1b_preflight &&
dc exec -T web python manage.py test order.test_packing_proposals order.test_quick_packing_i18n --keepdb -v 2
```

پس از PASS آزمون متمرکز، تمام فرمان‌های فنی مستقل بالا (check، makemigrations dry-run، migrate plan، finder، پنج بسته keepdb و clean، و complementary clean) را اجرا کنید. در کاربر QA روی portal_test و تنها test_portal_test برای بازسازی تست Django؛ بدون تماس خارجی یا تغییر volume. تعداد واقعی جدید/خطا/skip را ثبت کنید. آزمون جدید فرق ۱۵۰/۱۳۰/۶۰ و assertions عدم ستون مخفی/تاریخچه/عامل را اضافه می‌کند.

### پذیرش افزوده بر U01–U06

همان محیط محلی `http://127.0.0.1:1000`، مسیرهای تأییدشده در `order/urls.py`: ساخت `/order/quick_packing/`، ویرایش `/order/quick_packing/<packing_id>/` (شناسه از سند QA). داده و نقش مصنوعی U01–U06؛ بدون ارسال سپیدار/Shop. برای هر مورد PASS/FAIL/BLOCKED/NOT RUN، نقش و نتیجه را ثبت کنید.

**U07 — خلاصهٔ ردها (NOT RUN).** با ویرایشگر packing_user_p دارای scope، سند پیش‌نویس حاوی یک واقعی تأییدشده، یک pending و دو پیشنهاد ردشده با مقدار ۶۰ و ۲۵ باز کنید. «اقلام انتخاب‌شده» باید واقعی، pending و پس از آن آکاردیون بسته «پیشنهادهای ردشده» با عدد ۲ و مجموع مقدار سابقهٔ رد ۸۵ را نشان دهد. کلیک یا Enter/Space روی summary: هر دو رکورد و یادداشت‌ها باز شوند، بدون کنترل تصمیم. دوباره ببندید و refresh کنید؛ بسته باشد، تعداد و جمع عملیاتی و واقعی تغییر نکند. اگر هیچ ردشده‌ای وجود ندارد، آکاردیون نمایش داده نشود. افزودن پیشنهاد تازه به سند فقط ردشده بالای آکاردیون باشد. سابقه تأیید پس از حذف ردیف واقعی همچنان مستقل و قابل مشاهده باشد. خواننده مجاز همین سابقه را فقط‌خواندنی می‌بیند.

**U08 — عامل و زمان (NOT RUN).** با دو حساب QA مجاز به یک سند و سفارش، A پیشنهاد را ذخیره کند و B آن را تأیید یا رد کند (در صورت نیاز مسیر تغییر مسئول مجاز قبلی). بعد از Save و refresh، روی «جزئیات ثبت و تصمیم» ردیف pending/تأییدشده/ردشده کلیک کنید: نام A و زمان ثبت و برای بسته‌ها نام B و زمان تصمیم واقعی. در حالت pending تصمیم هنوز نباید نمایش داده شود. بستهٔ جزئیات پیش‌فرض صفحه را شلوغ نکند. در تقویم شمسی و میلادی و زبان fa/en زمان یکسانِ رخداد با تبدیل تقویم و زمان تهران نمایش داده شود. نقش فاقد دسترسی به سفارش/سند هیچ تاریخچه اضافه دریافت نکند؛ کاربران مجاز به مشاهده حق ویرایش تازه نگرفته‌اند.

**U09 — انتخابگر و تعداد کل سفارش (NOT RUN).** صفحه ساخت Quick Packing با Air را باز کنید. روی `P1B-TOTAL` در یک پیش‌نویس مصنوعی دیگر ابتدا ردیف واقعی ۲۰ ثبت کنید. شمار کل سفارش ۱۵۰ و GIO برابر ۸۰ است. جدول سه ستون مستقل با تعداد کل ۱۵۰، ظرفیت ۶۰ و مانده ۱۳۰ را نشان دهد. «پیشنهاد» را همان ردیف بزنید؛ ردیف تازه ظرفیت واقعی ۶۰ و تعداد کل سفارش ۱۵۰ را نشان دهد؛ Save و refresh، همان مقادیر در صورت ثابت بودن داده. جدول دیگر فضای خالی ناشی از هفت ستون d-none نداشته باشد. جست‌وجو، فیلتر SKU/پارت، صفحه‌بندی ۱۰، انتخاب واقعی و پیشنهاد، برند و وزن و ارز مجاز همچنان درست باشند. با نقش فاقد قیمت در پاسخ JSON قیمت و currency_pk خالی بماند. انتخابگر قدیمی non-unified تغییر قرارداد ندارد.

**U10 — عدد و layout (NOT RUN).** در سند QA با ظرفیت کافی مقدار پیشنهادی/واقعی ۱۲۳۴٫۵۰۰۰ یا ۲۰۰۰٫۰۰۰۰، وزن، کارتن، حجم و نرخ ارز مجاز را وارد کنید؛ در blur باید 1,234.5 و 2,000 نمایش داده شوند و 2.0000 به 2 تبدیل نمایشی شود. با focus مقدار خام بدون comma قابل ویرایش است و Save همان عدد دقیق را ثبت می‌کند. بعد از refresh مقدار و جمع/وزن/ارزش واقعی مطابق قبل و پیشنهاد از جمع مستقل باشد. صفر/بیش از ظرفیت/پنج اعشار پیشنهاد همچنان رد و فرم حفظ شود؛ قیمت برای نقش فاقد مجوز دیده نشود. اندازهٔ چندبعدی، SKU و شماره سفارش ارزش عددی قالب‌بندی‌شده نگیرند. در فارسی RTL و انگلیسی LTR با عرض ۳۷۵ و ۱۴۴۰، عدم هم‌پوشانی اعداد/فلش آکاردیون و جزئیات، Tab، Enter و ویرایش با صفحه‌کلید را بررسی کنید. U03 و U05 تکرار شوند، زیرا مقدار raw و خروجی عملیاتی باید بدون تغییر بماند.

## PH1B-UX-02-FIX-01

حذف ستون پنهان `id` در UX-02 باعث شد کتابخانه آن را به کلید `pk` در سطر JSON تبدیل نکند. `DT_RowId` همچنان وجود داشت، اما Add برای ساخت ردیف و همگام‌سازی دکمه از `raw.pk` استفاده می‌کرد. حالت unified اکنون `pk` رشته‌ای را مستقیماً در serializer می‌دهد و ستون شناسه اضافه نمی‌کند. قیمت و شناسهٔ ارز با همان مجوز قبلی فرستاده می‌شوند. برند، وزن، نام ارز، SKU، پارت و اعداد GIO/ظرفیت/مانده برای فرانت‌اند در JSON باقی می‌مانند. کل تعداد مؤثر ستون عددی مرتب‌شدنی است. حالت قدیمی ستون و قرارداد پاسخ خود را دارد.

در بازبینی UX-02، نمایش بستهٔ ردها با شمارش و مجموع Decimal، جزئیات نام و زمان ثبت/خاتمه، و نمایش تأییدشده روی ردیف واقعی معتبر بودند. نمایش اعداد پس از ایجاد/بازنشانی ورودی، ویرایش یا تغییر برنامه‌ای حجم همگام می‌شود. در حالت focus مقدار خام و اعتبارسنجی بومی حفظ می‌شوند. نمایش read-only و blur بدون گردکردن و با حذف صفرهای اعشاری اضافه انجام می‌شود. حالت رنگ اجباری سیستم به مقدار خوانای بومی برمی‌گردد. تغییر مدل، migration، worker، seed عملیاتی یا فراخوانی بیرونی لازم نیست.

### نتایج مستقل FIX-01

- بازتولید نخست روی PostgreSQL 19.0 و `test_portal_test` با keepdb، ۲ تست در ۰٫۶۷۳ ثانیه و ۲ error از `KeyError: 'pk'`.
- اجرای متمرکز اصلاح با keepdb، ۴۴ تست در ۷٫۷۹۵ ثانیه و صفر شکست، خطا یا skip. دو مورد شکست اولیه همراه آزمون قرارداد Add و metadata، انتخابگر قدیمی، ترجمه، قیمت، برند و ارز گذشتند.
- `node order/tests_js/packing_numeric_display.test.js`، دو PASS. این آزمون، دقت نمایش و ثبات input را می‌سنجد.
- Chrome واقعی ۱۵۸ در LiveServerTestCase با دادهٔ مصنوعی `test_portal_test` و درخواست‌های بیرونی مسدود، PASS. افزودن/حذف/افزودن مجدد واقعی، افزودن پیشنهاد، آکاردیون و دو زمان ثبت/تصمیم، نمایش ۱٬۲۳۴٫۵ در blur با value خام ۱۲۳۴٫۵۰۰۰، ثبت ترکیبی و reload مشاهده شدند. تست DB همان smoke، یک PASS در ۵٫۰۴۰ ثانیه بود. خطای `dueDate.flatpickr` از ویجت مشترک موجود `new-target.js` گزارش شد و مسیر Quick را متوقف نکرد.
- گیت کامل روی PostgreSQL 19.0 و `test_portal_test` با تنظیمات `_keenthemes.settings` تکمیل شد. HEAD همان `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` است. اجرای clean شامل مجموعهٔ تکمیلی ۶۱ تستی و بازسازی‌های مستقل پایگاه آزمون است.

| بسته | keepdb، تعداد / زمان | clean، تعداد / زمان | نتیجه |
|---|---:|---:|---|
| فاز ۱B، شامل رقابت و migration | 28 / 108.039 ثانیه | 28 / 62.244 ثانیه | PASS |
| فاز ۱A، هدفمند | 95 / 11.117 ثانیه | 95 / 12.898 ثانیه | PASS |
| فاز ۱A، رگرسیون | 172 / 23.300 ثانیه | 172 / 24.069 ثانیه | PASS |
| رگرسیون عملیاتی فاز ۱B | 129 / 4.555 ثانیه | 129 / 4.947 ثانیه | PASS |
| Quick Packing | 147 / 0.222 ثانیه | 147 / 0.242 ثانیه | PASS |
| پیام‌ها، ارز، تاریخچه، کارتن و مسیرهای تکمیلی | — | 61 / 0.286 ثانیه | PASS |

مجموع ۵۷۱ اجرای keepdb و ۶۳۲ اجرای clean با صفر failure/error/skip بود. بسته‌های هم‌پوشان در مجموع به‌عنوان اجرای جدا شمرده می‌شوند. مجموعهٔ Quick Packing در هر دو حالت به DB نیاز نداشت. `check` با شش هشدار شناخته‌شده و صفر خطا، `makemigrations --check --dry-run` بدون تغییر، `migrate --plan` بدون عملیات و `findstatic` موفق بودند. JS و شش فرهنگ ارائه‌شده در `/assets/` پرتال محلی با فایل‌ها تطبیق داشتند. هنگام ثبت این گیت، مشاهده و تأیید مالک برای U01–U10 هنوز ثبت نشده بود. گزارش بعدی مالک در بخش پذیرش زیر ثبت شده است.


### تکرار فنی و پذیرش عملی FIX-01

ابتدا تابع `ph1b_preflight` و آرایه‌های بسته‌ها را از همین سند در Bash بار کنید و از `dc top web` برای کنترل اجرای سری استفاده کنید. دستور متمرکز مستقل:

```bash
node order/tests_js/packing_numeric_display.test.js &&
ph1b_preflight &&
dc exec -T web python manage.py test order.test_packing_proposals order.test_packing_planning.PackingPlanningTests.test_original_packing_datatable_post order.test_quick_packing_i18n order.test_quick_packing_price_visibility order.test_quick_packing_brand_datatable order.test_packing_currency_conversion --keepdb -v 2
```

پس از PASS، بلوک‌های کامل keepdb، clean، تکمیلی و بررسی schema و static را اجرا کنید. هیچ پاک‌کردن `portal_test` یا volume در این روند لازم نیست.

1. **U09 از نو.** در `http://127.0.0.1:1000/order/quick_packing/` با مدیر QA و ویرایشگر دارای scope وارد شوید و نوع حمل Air را انتخاب کنید. در همان جدول، مقدارهای ۱۵۰ کل، ۶۰ ظرفیت و ۱۳۰ مانده را مقایسه کنید. «＋» واقعی را بزنید، در اقلام انتخاب‌شده شماره، SKU، پارت، مقدار، برند، وزن و ارز مجاز را بررسی کنید. ردیف را حذف و دوباره اضافه کنید. برای سفارش بدون GIO همان «＋» باید پیشنهاد بسازد. روی سفارش آماده، دکمهٔ مستقل «پیشنهاد» نیز قابل استفاده باشد. جست‌وجو، فیلتر و مرتب‌سازی تعداد کل، و جلو/عقب صفحه را امتحان کنید. در پاسخ DataTable هر ردیف `pk` دارد و هیچ ستون پنهان اضافه دیده نمی‌شود. قیمت و شناسهٔ ارز برای نقش فاقد دسترسی خالی‌اند.
2. **U07 و U08 در سند ذخیره‌شده.** در `http://127.0.0.1:1000/order/quick_packing/<packing_id>/` سندگذاری مصنوعی با دو رد ۶۰ و ۲۵ و یک تأیید فعال را باز کنید. آکاردیون ابتدا بسته و دارای شمارش ۲ و مجموع ۸۵ است. Enter یا Space آن را باز کند. هر ردیف یادداشت و جزئیات نام و زمان ثبت/تصمیم را دارد. تأیید فعال یک‌بار در ردیف واقعی دیده شود. در دو حساب QA، نام ثبت‌کننده و تصمیم‌گیر باید با حساب‌های آزمون یکسان باشند.
3. **U10 و ذخیرهٔ ترکیبی.** در عرض ۳۷۵ و ۱۴۴۰ و زبان فارسی و انگلیسی، از `P1B-NUM` با کل ۷۰۰۰ و GIO ۵۰۰۰ و بدون تخصیص قبلی استفاده کنید. در همان پیش‌نویس، مقدار پیشنهادی `1234.5000` و واقعی `2000.0000` را وارد کنید. blur عدد `1,234.5` و `2,000` را نمایش می‌دهد. focus یا Tab مقدار خام را برای ویرایش نشان می‌دهد. مقدار و max بومی، نوع ورودی، نشانگر focus و پیام مقدار نامعتبر باید سالم بمانند. یک پیشنهاد از پیش ذخیره‌شده را در همان Save صریحاً تأیید یا رد کنید و روی ردیف واقعی وزن و تعداد کارتن را بررسی کنید. خطای نسخه یا ظرفیت نباید فرم را پاک کند.
4. **U03–U06 و خروجی.** در همان سند، رد تراکنش ترکیبی با یک ردیف نامعتبر و بازگشت کامل سربرگ/اقلام را بررسی کنید. با نقش خواننده، مالی، تغییرمسئول و MAC از مسیر واقعی و پاسخ HTTP، مجوز دیدن/ویرایش را کنترل کنید. Overview، `?export_excel=1` و `/order/quick_packing/<packing_id>/sepidar/preview/` باید فقط اثر مقادیر واقعی را نشان دهند. GIO و رسید انبار موجود را مطابق U04/U05 کنترل کنید. ارسال واقعی سپیدار یا Shop را اجرا نکنید.

در تحویل اولیه، ریسک پذیرش شامل نمایش روی مرورگر و اندازه‌های صفحهٔ مالک و رفتار سند با مقادیر دقیق قدیمی بود. برای هر سناریو نقش، دادهٔ مصنوعی، نتیجهٔ مشاهده‌شده و PASS/FAIL/BLOCKED/NOT RUN را ثبت کنید. مشاهدهٔ Chrome خودکار از پذیرش مالک جداست.

### پذیرش گزارش‌شدهٔ مالک برای PH1B-UX-02-FIX-01

مالک در تحویل UX-03 برای هر ده سناریوی زیر صریحاً PASS گزارش کرد. این نتیجه پذیرش دستی همین نسخه است و از شواهد خودکار و smoke ثبت‌شدهٔ Chrome مستقل است. نتیجه جایگزین وضعیت‌های تاریخی NOT RUN مربوط به پذیرش مالک در بخش‌های بالا است. جزئیات اجرای جداگانه، شناسهٔ داده‌ها و لاگ مرورگر مالک همراه گزارش ارائه نشدند.

| سناریو | موضوع | مشاهدهٔ گزارش‌شدهٔ مالک |
|---|---|---|
| U01 | انتخابگر مشترک و ساخت ترکیبی | PASS |
| U02 | ویرایش و چند تصمیم در یک Save | PASS |
| U03 | اعتبارسنجی زنده، خطا و rollback | PASS |
| U04 | گذار، GIO و دسترسی | PASS |
| U05 | جداسازی عملیاتی | PASS |
| U06 | ظاهر، زبان و کار با صفحه‌کلید | PASS |
| U07 | خلاصهٔ ردها | PASS |
| U08 | عامل و زمان ثبت و تصمیم | PASS |
| U09 | انتخابگر و تعداد کل سفارش | PASS |
| U10 | عدد و layout | PASS |

## PH1B-UX-03

در checkpoint تاریخی پیش از تصویب ذخیرهٔ ایزوله، بررسی معماری به ناسازگاری دامنهٔ شناسهٔ کامنت و سه مدل Packing رسید. U11 و U12 در وضعیت NOT RUN و U13 تا U16 در وضعیت BLOCKED طراحی بودند. با تصویب مالک و پیاده‌سازی UX-03، چک‌لیست زیر مرجع پذیرش جاری است. پذیرش PH1B-UX-02-FIX-01 به این سناریوها تعمیم ندارد. فاز ۱B باز است. [بررسی معماری](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-03)

### PH1B-UX-03 manual acceptance — U11–U16

**محیط و داده.** فقط `http://127.0.0.1:1000`، پروژهٔ `portal-test` و پایگاه پرتال `portal_test`. دادهٔ LiveServer یا `test_portal_test` در مرورگر مالک وجود ندارد. پس از preflight و مشاهدهٔ `[X] 0150_packing_comment` در `showmigrations order`، از نمونه‌های مصنوعی U01–U10 استفاده کنید یا سند تازه بسازید. به یک ویرایشگر فعال `packing_user_p` با دسترسی سند/سفارش، یک مدیر QA، یک خواننده با دسترسی سفارش، یک خوانندهٔ مالی، یک کاربر صرفاً تغییر مسئول و یک کاربر MAC با دو سفارش داخل/خارج از scope نیاز است. ابتدا یک پیش‌نویس Air با ردیف واقعی `P1B-READY` به مقدار ۱۰، یک پیشنهاد `P1B-READY2` به مقدار ۱۵، یک پیشنهاد `P1B-TRADE` به مقدار ۶۰ و یک پیشنهاد `P1B-NUM` به مقدار `1234.5000` ذخیره کنید. برای آزمون هم‌زمانی و حذف/رد، از اسناد مصنوعی جدا استفاده کنید. دو سند متفاوت را برای کنترل تعلق ردیف آماده کنید. ثبت نتایج هر مورد با نقش، تاریخ، شناسهٔ مصنوعی و PASS/FAIL/BLOCKED/NOT RUN لازم است. همهٔ موارد زیر برای مالک **NOT RUN** هستند.

#### U11 — ویرایش مستقیم پیشنهاد

1. در `http://127.0.0.1:1000/order/quick_packing/<packing_id>/`، تب جزئیات و بخش **اقلام انتخاب‌شده** را باز کنید. ورودی‌های مقدار پیشنهادی و یادداشت در ردیف **در انتظار** باید بی‌درنگ قابل ویرایش باشند. دکمهٔ مستقل Edit وجود ندارد. روی مقدار و یادداشت Tab کنید و بدون تغییر، یک بار «ثبت پکینگ» را بزنید. در DevTools، POST نباید برای این پیشنهاد فرمان edit داشته باشد. `data-revision` همان عدد اولیه باشد. تغییر نمایش `1234.5000` به `1,234.5` به‌تنهایی edit نسازد.
2. مقدار READY2 را ۱۵ به ۲۰ و یادداشت را به `QA direct edit` تغییر دهید. نشان ویرایش در انتظار Save روی همان ردیف دیده شود. **تأیید تخصیص** را بزنید و Undo را امتحان کنید. Undo تصمیم صریح را برمی‌دارد و ویرایش مقدار و یادداشت در فرم می‌ماند. یک بار دیگر تأیید و روی TRADE «رد پیشنهاد» را بزنید. در تب دوم پیش از Save همچنان مقادیر ذخیره‌شده و Pending دیده شوند.
3. یک بار Save کنید. بعد از refresh ردیف اصلی ۲۰ با نشان تأیید، رد TRADE در آکاردیون و یک افزایش revision در هر تصمیم مشاهده شود. یک Save با مقدار پنج رقم اعشار یا بالاتر از ظرفیت و یک تغییر معتبر دیگر را امتحان کنید. خطا ذخیره را متوقف کند و ورودی‌ها باقی بمانند. ویرایش هم‌زمان دو تب باید در تب قدیمی پیام conflict بدهد. خواننده، نقش مالی بدون ویرایش و ردیف بسته فیلد ویرایش و دکمهٔ تصمیم ندارند.

#### U12 — قالب زندهٔ عدد

1. روی همان URL در فارسی RTL با عرض ۳۷۵ و انگلیسی LTR با عرض ۱۴۴۰، مقدار `P1B-NUM` یا ردیف QA دیگری با ظرفیت کافی را انتخاب و یک‌به‌یک رقم‌های `1234.5000` وارد کنید. در همان focus به‌ترتیب `1`، `12`، `123`، `1,234` و `1,234.5000` دیده شوند. blur مقدار نمایشی `1,234.5` دهد. در عدد میانی، Arrow، Backspace، Delete، Tab و جایگزینی selection را بررسی کنید. مکان نشانگر باید کنار همان رقم بماند.
2. Paste مقادیر `1,234.5000`، `۱٬۲۳۴٫۵۰۰۰` و `١٬٢٣٤٫٥٠٠٠` نتیجهٔ عددی یکسان دارد. `12,34.5`، پنج رقم اعشار پیشنهاد، مقدار منفی و بالاتر از max را امتحان کنید. Save متوقف شود یا اعتبارسنجی سطر مقدار را رد کند. مقدار نامعتبر با گردکردن یا تغییر خودکار پذیرفته نشود. بررسی کنید در DevTools مقدار POST برای پیشنهاد `1234.5000` و برای ردیف واقعی `2000.25` بدون جداکننده است.
3. در جزئیات ردیف واقعی، شمارهٔ کارتن `QA-C-12`، سایز `40*30*20`، تعداد کارتن ۲ و وزن/حجم مجاز را وارد کنید. قالب عدد فقط روی مقادیر عددی اعمال شود. SKU، شماره سفارش، شماره کارتن و سایز همان رشته‌ها بمانند. برای نقش دارای ارز، نرخ با شش تا هشت اعشار را بررسی کنید. برای نقش انبار روی سند مصنوعی، مقدار دریافت از مقدار برنامه‌ریزی‌شده بیشتر و خرابی از دریافت بیشتر نشود. مجموع کارتن، وزن، حجم و تبدیل ارز بعد از refresh با مقادیر خام ثبت‌شده برابر باشد.

#### U13 — کامنت سند

1. در `http://127.0.0.1:1000/order/quick_packing/` نوع حمل Air را بزنید. توضیح Save-first در سربرگ و ردیف تازه دیده شود. در سند ذخیره‌شده، آیکن کامنت کنار فیلدهای سربرگ و شمارش را باز کنید. عنوان مودال باید نام سند را داشته باشد. حالت بارگذاری و سپس تاریخچه یا وضعیت خالی دیده شوند.
2. در مودال، `QA document only` در ورودی **کامنت ساده** بنویسید و **ثبت کامنت** را بزنید. نام حساب، زمان و متن نمایش داده شوند و شمارش سند یک واحد بیشتر شود. تایپ هدر یا ردیف ذخیره‌نشده در پشت مودال باید باقی بماند. ارسال متن خالی، بیش از ۱۰۰۰ نویسه یا فرستادن نوع دیگر رد شود. بعد از refresh کامنت باقی بماند و در مودال ردیف‌ها دیده نشود. روی موبایل محتوا در مودال اسکرول شود.

#### U14 — کامنت ردیف واقعی

1. در URL ویرایش، آیکن ردیف واقعی READY را در ناحیهٔ عملیات ردیف باز کنید. عنوان باید ردیف واقعی و شمارهٔ سفارش را نشان دهد. `QA actual only` را ثبت کنید. شمارش همان ردیف زیاد شود، ولی سند و پیشنهاد همان شمارش قبلی را داشته باشند. از ویرایشگر ردیف، مقدار یا وزن را تغییر دهید و قبل از Save کامنت ثبت کنید. تب دوم باید فقط کامنت را ببیند و مقدار ذخیره‌شدهٔ قبلی را بخواند.
2. ردیف تازه هنوز فقط توضیح Save-first دارد. پس از Save می‌توان روی شناسهٔ پایدار کامنت ثبت کرد. در نمونهٔ مصنوعی دارای ردیف حاصل از تأیید، حذف نرم ردیف و refresh را بررسی کنید. در سابقهٔ پیشنهاد، آیکن کامنت ردیف حذف‌شده با عنوان مستقل باز می‌شود و امکان ثبت تازه ندارد.

#### U15 — کامنت پیشنهاد و پیوستگی تاریخچه

1. آیکن پیشنهاد READY2 و TRADE را در Selected Items باز کنید. روی هر کدام یک متن متفاوت وارد کنید. مقدار/یادداشت proposal و revision سابق بعد از POST کامنت باید ثابت بمانند. در U11، READY2 را تأیید و TRADE را رد کنید.
2. بعد از Save، کنار ردیف واقعی تأییدشده دو آیکن برای **کامنت‌های ردیف واقعی** و **کامنت‌های پیشنهاد اولیه** دیده شوند. متن پیشنهاد فقط از آیکن دوم خوانده شود. در آکاردیون ردشده‌ها، کامنت TRADE با همان زمان/نام و بدون امکان ثبت تازه باقی بماند. بعد از حذف نرم تخصیص تأییدشده، سابقهٔ پیشنهاد و کامنت مستقل ردیف حذف‌شده در تاریخچه قابل تشخیص باشند. پیشنهادها و کامنت‌ها در Excel یا preview عملیاتی ظاهر نشوند.

#### U16 — مجوز، هدف دقیق و استقلال عملیات

1. با خوانندهٔ دارای scope، همان URL سند را باز کنید. مودال خواندنی است و ورودی/دکمهٔ ثبت ندارد. با خوانندهٔ مالی و نقش صرفاً تغییر مسئول، حق نوشتن تازه ایجاد نشود. نقش صرفاً تغییر مسئول نما و کنترل موجود تغییر مسئول را دارد. کاربر MAC ردیف خارج از scope را از آیکن یا دریافت مستقیم نتواند ببیند. در URL واقعی آیکن، `/order/quick_packing/<packing_id>/comments/<kind>/<target_id>/`، جایگزینی target با ردیف سند دیگر باید ۴۰۴ بدهد. در DevTools، POST بدون CSRF پاسخ ۴۰۳ و POST با فیلد اضافه مانند `comment_title`، `object_id`، `for_customer` یا `for_sku` پاسخ ۴۰۰ بگیرد. درخواست معتبر JSON فقط فیلد `text` دارد.
2. یک تغییر معتبر هدر/مقدار و یک تصمیم تأیید را بدون Save نگه دارید. یک کامنت معتبر ثبت کنید. در Network تنها POST مسیر کامنت دیده شود. تب دوم فقط شمارش/متن تازه را بخواند. workflow، مقادیر، revision، ظرفیت و شواهد عملیاتی قبلی باقی بمانند. با Save اصلی، تصمیم‌های مرحله‌بندی‌شده یک بار ثبت شوند.
3. روی سند مصنوعی، Overview، `http://127.0.0.1:1000/order/quick_packing/<packing_id>/?export_excel=1` و `http://127.0.0.1:1000/order/quick_packing/<packing_id>/sepidar/preview/` را با همان نقش‌های مجاز U05 مقایسه کنید. فقط مقادیر عملیاتی اثر داشته باشند. از Send استفاده نکنید. روی یک شیء آزمایشی غیر Packing، مودال کامنت موجود را از UI خودش باز کنید و رفتار قبلی را بررسی کنید. دادهٔ پایگاه اصلی، Shop و Sepidar برای این آزمون به کار نمی‌روند.

### Gate فنی UX-03

پس از تعریف `dc` و `ph1b_preflight` و آرایه‌های بسته‌ها از بخش فنی همین سند، در محیط اختصاصی با migrationهای فعال اجرا کنید:

```bash
node order/tests_js/packing_numeric_display.test.js
ph1b_preflight &&
dc exec -T web python manage.py test order.test_packing_comments order.test_packing_comment_migration order.test_packing_proposals comments --keepdb -v 2
```

برای گیت کامل، `order.test_packing_comments`، `order.test_packing_comment_migration` و `comments` را به آرایهٔ PH1B اولیه اضافه کنید و پنج بستهٔ قبلی را در هر دو حالت `--keepdb` و clean با `--noinput` و بستهٔ مکمل را در clean سری اجرا کنید. قبل از هر بسته preflight جداگانه لازم است. `comments` در نسخهٔ فعلی تست مستقل ندارد. تست `test_legacy_read_compatibility_and_unrelated_comment_delete` رفتار مسیر قدیمی و جداسازی داده را پوشش می‌دهد.

برای آزمون Chrome، در ترمینال اول پس از preflight و بدون اجرای Django دیگری روی همان DB، یک سرور مصنوعی ایجاد کنید. مسیر لاگ خصوصی است و نشست موقت آزمایش را نگه می‌دارد. در ترمینال دوم Node را اجرا کنید. Chrome تنها به origin همان سرور مصنوعی درخواست مجاز دارد.

```bash
umask 077
ph1b_preflight &&
dc exec -T web sh -c 'PACKING_UX03_SMOKE_HOST=$(hostname -i | cut -d" " -f1) python -m order.tests_js.packing_ux03_live' > /tmp/packing-ux03-live.log 2>&1
```

```bash
node order/tests_js/packing_ux03_browser.mjs /tmp/packing-ux03-live.log
```

بررسی پایان `manage.py check`، `makemigrations --check --dry-run`، `migrate --plan` و `findstatic order/js/packing_proposals.js order/js/packing_comments.js` لازم است. از خواندن plan پرتال انتظار می‌رود 0150 را تا زمان اعمال مجاز QA نشان دهد. گیت clean نصب 0150 را در `test_portal_test` بررسی می‌کند. صرفاً اجرای تست به معنای اجرا یا پذیرش مالک در پرتال نیست.

### شواهد اجرای UX-03

| بررسی | نتیجهٔ ثبت‌شده |
|---|---|
| مدیریت نسخه | `feature/workflow-scheduling-engine`، HEAD و backup برابر `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`، index خالی |
| بررسی legacy QA | تراکنش فقط‌خواندنی روی `portal_test`: تعداد رکوردهای قدیمی برای Packing، PackingItem و PackingProposal هر سه صفر |
| اجرای متمرکز PostgreSQL | ۲۶ PASS در ۵۸٫۱۹۰ ثانیه با keepdb، صفر failure/error/skip، PostgreSQL 19.0 و `test_portal_test`. کلید `9223372036854775807` برای هر سه هدف، قید دقیق تعلق، تاریخچه بعد از تأیید/رد/حذف، rollback خالی 0150 و یکسانی داده/تعریف shared Comments بررسی شدند. آزمون شمارش با ContentType گرم، از یک ردیف تا ۱۳ ردیف واقعی و ۱۳ پیشنهاد همان سه query را اجرا کرد. |
| Node | ۵ PASS، صفر failure/skip در قالب، paste، نگاشت مکان نشانگر و تشخیص مقدار معادل |
| Chrome و DB مصنوعی | PASS در انگلیسی LTR با عرض ۱۴۴۰ و فارسی RTL با عرض ۳۷۵. LiveServer روی `test_portal_test`: یک PASS در ۳۵٫۰۸۰ ثانیه. یک POST عملیاتی با payload ungrouped، عدم تغییر revision پیشنهاد معادل، سه POST جداگانهٔ کامنت، عدم refresh هنگام کامنت، تاریخچهٔ پیشنهاد بعد از تأیید و نتیجهٔ ثبت‌شدهٔ DB بررسی شدند. درخواست بیرونی مسدود بود. خطای شناخته‌شدهٔ `dueDate.flatpickr` مشاهده شد و همچنان با تصمیم مالک تعویق دارد. |
| گیت کامل | ۵۸۰ اجرای keepdb و ۶۴۱ اجرای clean در PostgreSQL 19.0، صفر failure/error/skip |
| مالک U11–U16 | NOT RUN؛ نتیجهٔ Chrome خودکار پذیرش مالک محسوب نمی‌شود. |

شواهد محلی `/tmp/micmod-ux03-focused-final.log`، `/tmp/micmod-ux03-chrome.log` و لاگ خصوصی LiveServer. اجراهای اولیهٔ متمرکز به دلیل fixture کلید صریح، handler عمومی ۴۰۴/۴۰۵ و assertion رابط قبلی شکست خوردند؛ اجرای نهایی اصلاح را تأیید کرد. دورهای قبلی Chrome مشکلات harness نسخهٔ Python، یکتایی part number، fixture ظرفیت GIO، زمان آماده‌شدن مودال و اثر scroll روی کلیک داشتند. این اجراها PASS محسوب نشده‌اند.

#### نتیجهٔ نهایی گیت UX-03

تمام بسته‌ها سری با تنظیمات `_keenthemes.settings` در پروژهٔ `portal-test` اجرا شدند. DB تست اختصاصی `test_portal_test` و PostgreSQL 19.0 پیش از هر بسته بررسی شد. شش بستهٔ clean شامل یک بستهٔ ۶۱ تستی تکمیلی است. Quick Packing به‌تنهایی DB لازم ندارد. بسته‌های هم‌پوشان اجرای جداگانه شمرده شده‌اند.

| بسته | keepdb، تعداد / زمان | clean، تعداد / زمان |
|---|---:|---:|
| فاز ۱B، UX-03 و migration | 37 / 103.958 ثانیه | 37 / 104.998 ثانیه |
| فاز ۱A، متمرکز | 95 / 10.839 ثانیه | 95 / 11.788 ثانیه |
| فاز ۱A، رگرسیون | 172 / 24.616 ثانیه | 172 / 26.043 ثانیه |
| فاز ۱B، رگرسیون عملیاتی | 129 / 5.154 ثانیه | 129 / 5.232 ثانیه |
| Quick Packing | 147 / 0.244 ثانیه | 147 / 0.219 ثانیه |
| رگرسیون تکمیلی | — | 61 / 0.286 ثانیه |

مجموع ۵۸۰ اجرا در keepdb و ۶۴۱ اجرا در clean، صفر شکست/خطا/skip. تست 0150 نصب/rollback خالی و قیود DB را تأیید کرد. `manage.py check` شش هشدار شناخته‌شده و صفر خطا داشت. `makemigrations --check --dry-run` تغییر مدل بدون migration پیدا نکرد. plan روی QA پایدار `portal_test` فقط `order.0150_packing_comment` را نشان داد. این migration در DB اختصاصی تست اعمال شد و در QA پایدار هنوز برای پذیرش مالک در انتظار اعمال مجاز است. `findstatic` هر دو فایل JavaScript را یافت. پذیرش U11–U16 مالک همچنان NOT RUN است.

## پذیرش گزارش‌شدهٔ مالک برای PH1B-UX-03

مالک در تحویل UX-04 هر شش نتیجهٔ زیر را صریحاً گزارش کرد. این گزارش وضعیت تاریخی NOT RUN بالا را برای UX-03 جایگزین می‌کند. مالک همچنین اعمال `order.0150_packing_comment` در QA پایدار را گزارش کرده است. وضعیت فعلی `portal_test` مستقلاً بررسی نشده است. گزارش مالک برای U01–U10 در PH1B-UX-02-FIX-01 معتبر است. هیچ‌یک به UX-04 تعمیم داده نمی‌شوند.

| سناریو | موضوع | گزارش مالک |
|---|---|---|
| U11 | ویرایش مستقیم پیشنهاد | PASS |
| U12 | قالب زندهٔ عدد | PASS |
| U13 | کامنت سند | PASS |
| U14 | کامنت ردیف واقعی | PASS |
| U15 | کامنت پیشنهاد و پیوستگی تاریخچه | PASS |
| U16 | مجوز و استقلال عملیات | PASS |

## PH1B-UX-04

گیت UX-03 تاریخی است. U17–U20 در انتظار مالک‌اند. استفاده از `files.File` و دریافت مستقیم رسانه [طبق تصمیم مالک](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-04) اجرا شده است. فاز ۱B باز است. وضعیت آزمون اولیه و اصلاح در [PH1B-UX-04-FIX-01](#ph1b-ux-04-fix-01) ثبت شده است.

### ترتیب آزمون مالک

پس از بازبینی سرپرست، از ریشهٔ مخزن در Bash تعریف `dc` و `ph1b_preflight` ابتدای همین سند را بارگذاری کنید. برنچ و SHA و backup جدول مبنا، پروژهٔ `portal-test`، کد و static جاری، PostgreSQL 19.0، مهاجرت فعال، سرویس‌های بیرونی مسدود، زمان‌بندی خودکار خاموش و نبود runner در `dc top web` را پیش از هر اجرای DB بررسی کنید. فقط `test_portal_test` قابل بازسازی است. دادهٔ مصنوعی، فضای موقت کافی برای multipart و backend فایل محلی لازم‌اند. آزمون‌های Django و LiveServer پوشهٔ موقت جدا دارند. در صورت خطا توقف کنید و گزارش بدهید. این تغییر migration، seed، worker، backfill یا تغییر تنظیمات media ندارد.

```bash
ph1b_preflight &&
  dc exec -T web python manage.py check &&
  dc exec -T web python manage.py makemigrations --check --dry-run &&
  dc exec -T web python manage.py showmigrations order files &&
  dc exec -T web python manage.py migrate --plan &&
  dc exec -T web python manage.py findstatic order/js/packing_proposals.js order/js/packing_comments.js
```

انتظار صفر خطا، شش هشدار شناخته‌شده، نبود drift، مشاهدهٔ `[X] 0150_packing_comment`، plan خالی و مسیر دو فایل است. در صورت اختلاف هیچ migration روی QA اجرا نکنید.

```bash
ux04=(
  order.test_packing_proposals order.test_packing_comments order.test_packing_attachments
  order.test_quick_packing_i18n order.test_quick_packing_controls_layout
  order.test_quick_packing_document_permissions order.test_quick_packing_workflow_row_edit
  order.test_quick_packing_price_visibility order.test_quick_packing_brand_datatable
  order.test_packing_planning.PackingPlanningTests.test_original_packing_datatable_post
)
ph1b_preflight &&
  dc exec -T web python manage.py test "${ux04[@]}" --keepdb -v 2 &&
  node order/tests_js/packing_numeric_display.test.js
```

سه ماژول اصلی سناریوهای جدید و scope، ویرایش، تاریخچه، جداسازی، مجوز، rollback، فایل عمومی و صادرات را پوشش می‌دهند. بسته‌های رابط و DataTable برای چیدمان، زبان، کنترل‌های مرحله، قیمت و metadata هستند. اجرای جداگانهٔ همان موارد متمرکز لازم نیست. انتظار پنج PASS در Node و صفر failure/error/skip در Django است. برای Chrome، در ترمینال اول پس از preflight و بدون runner دیگر روی همین DB، با لاگ خصوصی و در ترمینال دوم روی میزبان دارای Node و `google-chrome` اجرا کنید. فایل لاگ شامل نشست آزمایشی است و نباید منتشر شود.

```bash
umask 077
ph1b_preflight &&
  dc exec -T web sh -c 'PACKING_UX03_SMOKE_HOST=$(hostname -i | cut -d" " -f1) python -m order.tests_js.packing_ux03_live' > /tmp/packing-ux04-live.log 2>&1
```

```bash
node order/tests_js/packing_ux03_browser.mjs /tmp/packing-ux04-live.log
```

انتظار PASS در انگلیسی ۱۴۴۰ و فارسی ۳۷۵ و یک PASS در LiveServer است. پس از پایان هر دو، برای تأیید همین مجموعه روی DB تمیز با preflight جدید اجرا کنید.

```bash
ph1b_preflight &&
  dc exec -T web python manage.py test "${ux04[@]}" --noinput -v 2
```

نتیجهٔ یکسان دو حالت الزامی است. گزارش مالک شامل SHA، وضعیت worktree، تنظیمات، تعداد و زمان هر گروه، وضعیت Chrome و خطاها باشد. این برنامه برای بازبینی کامل UX-04 است. گیت کامل نهایی فاز، آزمون‌های هم‌زمانی و migration و بسته‌های قبلی طبق سیاست فاز محفوظ‌اند. تصمیم ادامه فقط پس از گزارش و دستور صریح بعدی است.

### پذیرش عملی U17–U20

محیط فقط `http://127.0.0.1:1000` روی `portal_test` با 0150 و دادهٔ مصنوعی است. شناسه‌ها را از URL سند و سفارش‌های QA بردارید. از دادهٔ پاک سناریوهای اولیه یا نمونه‌های تازه با همان مشخصات استفاده کنید. اگر نمونهٔ قبلی تخصیص دارد، سند و سفارش آزمایشی دیگری بسازید و تاریخچه را بازنویسی نکنید. برای هر مورد تاریخ، نقش، شناسهٔ مصنوعی، زبان، اندازهٔ صفحه، مشاهده و PASS/FAIL/BLOCKED/NOT RUN را ثبت کنید. از Send و API بیرونی استفاده نکنید.

#### U17 — ماندهٔ سفارش، NOT RUN

1. با ویرایشگر فعال `packing_user_p` دارای scope سفارش، در `http://127.0.0.1:1000/order/quick_packing/` نوع Air را انتخاب کنید. سفارش آزمایشی `P1B-TOTAL` با کل مؤثر ۱۵۰، مرحلهٔ پرداخت، GIO برابر ۸۰ و بدون تخصیص قبلی را در جدول Orders جست‌وجو کنید. با ＋ یک ردیف واقعی ۲۰ وارد و با Save Packing پایین صفحه ثبت کنید. شناسهٔ این سند را نگه دارید.
2. در دو پیش‌نویس Air دیگر A و B، همان سفارش را جست‌وجو و با Propose انتخاب کنید. جدول و ردیف زیر Selected Items در تب Packing details باید Total order quantity برابر ۱۵۰، Remaining in Order برابر ۱۳۰ و Current actual capacity برابر ۶۰ نشان دهند. مقدار پیشنهادی A را ۷۵ و B را ۳۰ بگذارید. یادداشت متفاوت وارد کنید. در هر سند یک Save و سپس refresh در `http://127.0.0.1:1000/order/quick_packing/<packing_id>/` انجام دهید. در هر دو سه عدد ثابت‌اند. جمع عملیاتی هر پیش‌نویس صفر است.
3. در B، Confirm allocation و Save را بزنید. A را دوباره باز کنید. کل ۱۵۰، مانده ۱۰۰، ظرفیت ۳۰ و پیشنهاد ۷۵ است. تلاش برای تأیید A باید خطای ظرفیت بدهد و ردیف واقعی ایجاد نکند. در سند تازه برای `P1B-NOGIO` کل/مانده ۱۰۰ و ظرفیت صفر را ببینید. با نمونهٔ `P1B-NUM` بدون تخصیص و GIO برابر ۵۰۰۰، بعد از تخصیص واقعی ۱۲۵۰٫۲۵ در سند دیگر، مقادیر `7,000`، `5,749.75` و `3,749.75` را بررسی کنید. پیشنهاد `1234.5000` باید مستقل و با نمایش `1,234.5` باقی بماند. جست‌وجو، فیلتر، صفحه‌بندی و انتخاب خارج از scope را کنترل کنید.

#### U18 — رنگ و جای کنترل‌ها، NOT RUN

1. در همان URL سند A، فارسی RTL با عرض ۳۷۵ و انگلیسی LTR با عرض ۱۴۴۰ را بررسی کنید. در ردیف pending زیر مقدار و یادداشت، تأیید و رد کنار هم در ابتدای منطقی و کامنت در انتهای منطقی است. در فارسی گروه سمت راست و کامنت چپ است. در انگلیسی برعکس است. در عرض کم گروه‌ها می‌توانند به خط بعد بروند. برش، هم‌پوشانی یا اسکرول افقی تازه در ردیف شکست است.
2. در یک پیش‌نویس جدا برای سفارش مجاز با ظرفیت کافی، یک پیشنهاد تازه بسازید. قبل از Save راهنمای ذخیرهٔ کامنت و عمل حذف دیده شود. پس از Save با Tab به تأیید، رد و حباب دوخطی هشدار برسید. عنوان و نام قابل دسترس باید هدف پیشنهاد را بیان کنند. با Enter کامنت `QA proposal` را ثبت کنید. شمارش همان هدف یک شود. مقدار و یادداشت را تغییر دهید، Confirm و Undo را بزنید. تصمیم بازگردد و ویرایش حفظ شود. با Confirm و Save ردیف واقعی را ایجاد کنید.
3. روی ردیف تأییدشده حباب سادهٔ primary برای ردیف واقعی با شمارش صفر و حباب دوخطی warning برای پیشنهاد اولیه با شمارش یک دیده شود. هر مودال با کلید و کلیک تاریخچهٔ خود را باز کند. پیشنهاد بسته فقط خواندنی است. روی ردیف واقعی `QA actual` را ثبت کنید. شمارش سند کنار سربرگ مستقل بماند. در سند جدا پیشنهاد دیگری را پس از کامنت رد کنید؛ آکاردیون ردشده‌ها، جزئیات ثبت و تصمیم و تاریخچه را پس از refresh بررسی کنید. خوانندهٔ `packing_viewer` با scope سفارش دکمهٔ تصمیم یا ثبت کامنت ندارد. کاربر MAC خارج از scope به هدف دسترسی ندارد.

#### U19 — انتخاب، ارسال و نمایش پیوست، NOT RUN

1. در `http://127.0.0.1:1000/order/quick_packing/<packing_id>/` سند Air ذخیره‌شده با ردیف واقعی READY و پیشنهاد pending برای READY2 را باز کنید. با همان ویرایشگر روی حباب سند در سربرگ، ردیف واقعی و پیشنهاد در Selected Items جداگانه کار کنید. در هر مودال ابتدا کامنت متنی ساده ثبت کنید. متن `QA files` را تایپ کنید. زیر متن در انتخاب‌گر پیوست‌ها دو فایل مصنوعی PDF و PNG را هم‌زمان انتخاب کنید، فایل UTF-8 با نام فارسی بلند تا ۶۵ نویسه را اضافه و PNG را با × حذف کنید. متن و دو فایل باقیمانده حفظ شوند.
2. در یک ارسال، وضعیت بارگذاری و جلوگیری از دوبار ثبت را ببینید. بدون reload، شمارش یک واحد افزایش یابد. فقط زیر کامنت همان هدف نام، اندازه، آیکن و لینک دریافت دو فایل دیده شود. پس از refresh دریافت را با اصل فایل مقایسه کنید. سابقهٔ متنی قبلی بدون پیوست باقی بماند. در هر دو عرض U18 نام بلند نباید بیرون بزند. در ارسال دوم برای همان هدف، نمونه‌های XLSX، DOCX، CSV، JPG و PNG را اضافه کنید. هر پنج فایل زیر کامنت دوم و جدا از قبلی باشند. با Tab و Enter دسترسی به لینک و حذف از انتخاب پیش از ارسال را کنترل کنید. هیچ حذف پس از ثبت وجود ندارد.

#### U20 — مجوز، اعتبارسنجی، تاریخچه و استقلال، NOT RUN

1. روی دو سند مصنوعی مجزا، با خوانندهٔ مجاز فقط مشاهده و دریافت را بررسی کنید. نقش مالی یا تغییر مسئول اجازهٔ نوشتن تازه ندارد. MAC خارج از scope و کاربر بدون مجوز نباید تاریخچه یا لینک را از API ببینند. در `http://127.0.0.1:1000/order/quick_packing/<packing_id>/comments/<kind>/<target_id>/` با شناسهٔ هدف سند دیگر انتظار ۴۰۴، با کاربر فقط‌خواندنی برای POST انتظار ۴۰۳ و با فیلدهای اضافی content_type و object_id انتظار ۴۰۰ است. دسترسی مستقیم به URL رسانه طبق تصمیم مالک ممکن است. حفاظت حذف عمومی و اطلاعات نوع دیگر را با آزمون مصنوعی بررسی کنید.
2. در همان مودال، متن خالی، فایل اجرایی، HTML، SVG، فایل متنی با پسوند PDF، نام ناامن و نام بیش از ۶۵ نویسه را جداگانه امتحان کنید. شش فایل کوچک، یک فایل بزرگ‌تر از ۵ MiB و سه فایل ۴ MiB باید رد شوند. خطا باید متن و انتخاب قبلی را نگه دارد. هیچ کامنت ناقصی دیده نشود. خطای ذخیرهٔ میانی، overflow شناسه و rollback فقط با آزمون مصنوعی کنترل‌شده بررسی شوند.
3. با تغییر ذخیره‌نشدهٔ یادداشت و تصمیم، کامنت دارای فایل ثبت کنید. تنها POST کامنت در Network دیده شود. در تب دوم فقط شمارش و تاریخچه عوض شوند. بعد از Save و تأیید یا رد در دو سند مستقل، فایل فقط در تاریخچهٔ پیشنهاد اولیه یا آکاردیون ردشده‌ها باشد. روی ردیف واقعی جدید کپی نشود. Overview و `http://127.0.0.1:1000/order/quick_packing/<packing_id>/?export_excel=1` باید فقط اثر تخصیص واقعی را نشان دهند. پس از refresh، کامنت متنی معمولی و فایل‌های خود سند را نیز بررسی کنید.

## PH1B-UX-04-FIX-01

### گزارش مالک پیش از اصلاح

مالک محیط `portal-test`، PostgreSQL 19.0 و پایگاه اختصاصی `test_portal_test`، شش هشدار شناخته‌شده و صفر خطای check، نبود drift، اعمال `order.0150_packing_comment`، plan خالی و کشف هر دو JS را تأیید کرد. اجرای Django مجموعهٔ UX-04 با keepdb در ۱۵٫۳۴۹ ثانیه، ۱۲۷ اجرا، ۱۲۴ PASS و سه failure داشت. به دلیل توقف زنجیرهٔ فرمان، Node اجرا نشد. گزارشی از Chrome یا clean این تغییر در دست نیست. این شواهد متعلق به نسخهٔ قبل از اصلاح‌اند.

1. `test_exact_comment_content_type_and_generic_file_protection` در خط ۲۰۵، POST به `/files/file/delete/single/<pk>/` انتظار ۴۰۴ داشت و ۴۰۵ گرفت. `DeleteSingleFile` روی queryset محدود، `Http404` می‌دهد. `handler404` پرتال از `SystemView(TemplateView)` است و POST را به ۴۰۵ می‌رساند. اصلاح محلی پاسخ JSON با ۴۰۴ برای POST و DELETE ناموجود یا محافظت‌شده می‌دهد.
2. `test_rejects_bad_names_types_contents_and_limits_before_writing` برای `hidden\u202e.txt` انتظار ۴۰۰ داشت و ۲۰۱ با نام `hidden.txt` گرفت. Django پیش از ساخت UploadedFile، کاراکتر غیرقابل چاپ را در `MultiPartParser.sanitize_file_name` حذف می‌کند. کنترل جدید فقط برای همان درخواست، metadata اولیه را با ابزار خود Django می‌سنجد. پس از آن پردازش فایل و بررسی CSRF طبق قرارداد Django انجام می‌شوند.
3. ثبت همان کامنت باعث شکست بعدی `self.assertFalse(PackingComment.objects.exists())` شد. هر subtest اکنون savepoint و media موقت مستقل دارد و رکوردهای قبل و بعد و بایت‌های فایل موجود را مقایسه می‌کند.

### آزمون مالک پس از اصلاح

**NOT RUN — OWNER EXECUTION REQUIRED**. پس از بازبینی سرپرست، تعریف `dc` و `ph1b_preflight` ابتدای سند و آرایهٔ `ux04` در بخش UX-04 را در Bash بارگذاری کنید. قبل از هر بسته نبود runner دیگر و نام پایگاه اختصاصی را تأیید کنید. تکرار check، schema و static برای این اصلاح لازم نیست. اجرای محلی از ریشهٔ مخزن و با همان محیط ایزوله و media موقت باشد.

```bash
dc top web
ph1b_preflight &&
  dc exec -T web python manage.py test \
    order.test_packing_attachments.PackingAttachmentTests.test_exact_comment_content_type_and_generic_file_protection \
    order.test_packing_attachments.PackingAttachmentTests.test_rejects_bad_names_types_contents_and_limits_before_writing \
    --keepdb -v 2
```

انتظار دو PASS و صفر failure/error/skip. سپس همان مجموعهٔ پیشین را بدون افزودن متد جدید اجرا کنید.

```bash
dc top web
ph1b_preflight &&
  dc exec -T web python manage.py test "${ux04[@]}" --keepdb -v 2 &&
  node order/tests_js/packing_numeric_display.test.js
```

انتظار ۱۲۷ PASS و پنج PASS در Node. در صورت شکست توقف و گزارش. آزمون Chrome و clean و پذیرش مستقل طبق برنامهٔ اصلی بعد از دستور بعدی لازم‌اند. برای بررسی دقیق نسخهٔ نصب‌شدهٔ Django در صورت نیاز به عیب‌یابی نام، فقط منبع تابع را بخوانید.

```bash
dc exec -T web python -c 'import django, inspect; from django.http.multipartparser import MultiPartParser; print(django.get_version()); print(inspect.getsource(MultiPartParser.sanitize_file_name))'
```

### تکمیل پذیرش دستی

گام‌های U17–U20 بالا همچنان مرجع‌اند. UI تازه‌ای در FIX-01 وجود ندارد. در U19 روی هر هدف، نام فارسی دارای نیم‌فاصله مثل `گزارش‌ها.txt` را در هر دو جهت بررسی کنید. در U20 از فایل مصنوعی دارای U+202E همراه یک فایل سالم استفاده کنید. انتظار ۴۰۰، خطای نام، حفظ متن و انتخاب و نبود کامنت یا فایل تازه است. پس از حذف فایل نامعتبر، ارسال مجدد باید یک کامنت با تنها فایل سالم ایجاد کند. روی پیوست مصنوعی در آزمون خودکار، POST و DELETE به مسیر حذف عمومی باید ۴۰۴ و POST حذف عمومی core باید ۴۰۳ بدهد. دانلود مستقیم media طبق تصمیم مالک باقی است.

## PH1B-UX-05

### پذیرش مالک در PH1B-UX-04-FIX-01

مالک اجرای متمرکز Django روی محیط ایزوله را با ۱۲۷/۱۲۷ PASS در ۱۸٫۵۵۰ ثانیه و Node با ۵/۵ PASS، صفر failure، error و skip، شش هشدار شناخته‌شده و بدون migration معوق گزارش کرد. tracebackهای خطای مصنوعی storage و DB رفتار پیش‌بینی‌شدهٔ آزمون rollback بودند. نتیجهٔ پیشین ۱۲۴/۱۲۷ سابقهٔ قبل از اصلاح است. این گزارش شامل اجرای تازهٔ clean یا Chrome نیست.

| سناریو | موضوع | گزارش مالک |
|---|---|---|
| U17 | ماندهٔ سفارش | PASS |
| U18 | آیکن و چیدمان کنترل کامنت | PASS |
| U19 | انتخاب و نمایش چند پیوست | PASS |
| U20 | دسترسی، اعتبارسنجی، تاریخچه و استقلال | PASS |

U01–U10 در PH1B-UX-02-FIX-01، U11–U16 در PH1B-UX-03 و U17–U20 در PH1B-UX-04-FIX-01 پذیرفته شده‌اند. مالک U21 و U22 را در PH1B-UX-05 هر دو PASS گزارش کرد. همهٔ U01–U22 در نسخه‌های مربوط به خود پذیرفته شده‌اند. مالک مشکل یا درخواست تازه‌ای گزارش نکرد. فاز ۱B تا پایان گیت فنی باز است.

### گروه نخست گیت نهایی، گزارش مالک

در PH1B-UX-05 مالک روی `test_portal_test` با `--keepdb` نتیجهٔ Django **73/73 PASS** در **20.470 s** و Node **5/5 PASS** در **10.580488 ms** را گزارش کرد. failure، error و skip هر سه صفر بودند. این گروه شامل کنترل query، picker، مجوز مرحله، ویرایش، Save، تاریخچه و حفاظت فایل است. تا زمانی که پیاده‌سازی و آزمون‌ها ثابت‌اند، این نتیجه گروه نخست keepdb گیت نهایی است. تغییر مستندات این تحویل به اجرای مجدد نیاز ندارد.

### اجرای مالک و گیت نهایی فاز ۱B

#### PH1B Remaining Commands

وضعیت جاری در [PH1B-CLOSEOUT-01](#ph1b-closeout-01) ثبت شده است. فرمان‌ها و وضعیت‌های اجرای زیر سابقهٔ گیت هستند.

**NOT RUN — OWNER EXECUTION REQUIRED** برای مراحل باقی‌مانده. پس از بازبینی سرپرست، در Bash ابتدا [بلوک preflight](#ph1b-preflight) ابتدای سند را تا پایان تعریف `ph1b_preflight` اجرا کنید. شاخه و HEAD و backup را با [نقطهٔ ادامه](ACTIVE_TASK.md#ph1b-final-qa-01-fix-01) تطبیق دهید. کد و static جاری، PostgreSQL 19.0، مهاجرت فعال، سرویس‌های بیرونی مسدود، زمان‌بندی خودکار خاموش، فضای موقت کافی و نبود runner هم‌زمان را بررسی کنید. فقط `test_portal_test` قابل بازسازی است. با هر failure، error، skip یا مغایرت توقف کنید. این تغییر migration، seed، worker، build یا تغییر محیط ندارد.

در همین Bash گروه نخست را برای اجرای clean تعریف کنید. اجرای keepdb این گروه و Node تمام شده است.

```bash
git --no-optional-locks status --short --branch --untracked-files=all
ux05=(
  order.test_packing_proposals order.test_packing_comments order.test_packing_attachments
  order.test_quick_packing_i18n order.test_quick_packing_document_permissions
  order.test_packing_workflow_stages
)
```

پیش از ادامه، وضعیت check، schema، plan و static را بررسی کنید. انتظار شش هشدار شناخته‌شده، صفر خطا، بدون drift، 0150 اعمال‌شده، plan خالی و کشف دو JS است.

```bash
ph1b_preflight &&
  dc exec -T web python manage.py check &&
  dc exec -T web python manage.py makemigrations --check --dry-run &&
  dc exec -T web python manage.py showmigrations order files &&
  dc exec -T web python manage.py migrate --plan &&
  dc exec -T web python manage.py findstatic order/js/packing_proposals.js order/js/packing_comments.js
```

#### PH1B-FINAL-QA-01

مالک اجرای اولیهٔ `generic_files` را روی `test_portal_test` با `--keepdb` گزارش کرد. از ۱۰ آزمون در 0.694 s، هشت PASS، یک failure و یک error ثبت شد. این نتیجه پیش از اصلاح است. پذیرش U01–U22 و نتیجهٔ ۷۳/۷۳ و ۵/۵ مالک معتبرند. UI جدید ندارد.

#### PH1B-FINAL-QA-01-FIX-01

در [دو متد اصلاح‌شده](TEST_MATRIX.md#ph1b-final-qa-01-fix-01)، پرداخت با شناسهٔ خودکار ثبت می‌شود و شناسهٔ کامنت برای تداخل عددی با آن تطبیق داده می‌شود. در AJAX انتظار دقیق `file.path.url` جایگزین URL مطلق شد. پس از preflight و بررسی محیط بالا، مالک در همان Bash ابتدا دو متد را اجرا کند. فقط در صورت ۲ PASS و صفر failure، error و skip به مجموعهٔ کامل برود.

**NOT RUN — OWNER EXECUTION REQUIRED** برای دو متد.

```bash
dc top web && ph1b_preflight &&
  dc exec -T web python manage.py test \
    files.test_generic_file_regression.GenericFileRegressionTests.test_customer_request_api_exposes_only_its_payment_attachment \
    files.test_generic_file_regression.GenericFileRegressionTests.test_shared_ajax_view_filters_files_by_content_type_even_with_matching_object_ids \
    --keepdb -v 2
```

**NOT RUN — OWNER EXECUTION REQUIRED** برای مجموعهٔ کامل ۱۰ آزمون. نتیجهٔ موفق این اجرای keepdb را در گیت کامل ثبت و خط اول زنجیرهٔ اجرا را حذف کنید تا تکرار نشود. اجرای clean این گروه همچنان لازم است.

```bash
dc top web && ph1b_preflight &&
  dc exec -T web python manage.py test files.test_generic_file_regression --keepdb -v 2
```

انتظار ۱۰ آزمون PASS با صفر failure، error و skip در هر دو حالت است. آزمون‌ها فقط روی `test_portal_test` با دادهٔ مصنوعی و `MEDIA_ROOT` موقت اجرا می‌شوند. نتیجهٔ واقعی هر حالت، زمان و شمارش را جداگانه ثبت کنید. اگر آزمون فرم یا API شکست خورد، خروجی اصلی و وضعیت رکورد و فایل را برای بررسی سرپرست نگه دارید.

در همان Bash، شش گروه باقی‌ماندهٔ keepdb و سپس هشت گروه clean را سری اجرا کنید. `generic_files` در هر دو حالت نخست است. آزمون migration و هم‌زمانی PostgreSQL در گروه `writers` اجباری است. گروه `ux05` در clean دوباره اجرا می‌شود و حفاظت مسیرهای عمومی آن در [ماتریس](TEST_MATRIX.md#ph1b-ux-05) مشخص است. با تغییر پیاده‌سازی یا آزمون‌های مؤثر، ابتدا اعتبار نتیجهٔ متمرکز را با سرپرست بازبینی کنید.

```bash
generic_files=(files.test_generic_file_regression)
writers=(
  order.test_packing_proposal_concurrency order.test_packing_proposal_migration
  order.test_packing_comment_migration comments
)
gio=(
  order.test_gio_weight_db order.test_gio_weight_math order.test_gio_sepidar
  order.test_gio_redesign order.test_gio_manual_review order.test_gio_manual_documents
)
planning=(
  order.test_gio_planning order.test_gio_registration_concurrency
  order.test_packing_planning order.test_consolidation order.test_scheduling_milestones
  order.test_allocation_milestones order.test_scheduling_center_trade
)
operations=(
  order.test_packing_excel order.test_packing_overview order.test_packing_carton_size
  order.test_packing_carton_report order.test_packing_transport_schedule
  order.test_packing_sepidar order.test_packing_sepidar_ui order.test_allocation_history
  order.test_shipment_milestones
)
quick=()
for file in order/test_quick_packing_*.py; do
  case "$file" in
    order/test_quick_packing_i18n.py|order/test_quick_packing_document_permissions.py) continue ;;
  esac
  module=${file%.py}
  quick+=("${module/\//.}")
done
adjacent=(
  order.test_packing_error_messages order.test_packing_carton_weight_input
  order.test_packing_currency_conversion order.test_packing_change_history
  order.test_packing_change_history_scope order.test_packing_workflow_timeline
  order.test_packing_xe_manual_entry order.test_order_list_packing_links
)
run_ph1b() {
  local mode=$1
  shift
  dc top web && ph1b_preflight &&
    dc exec -T web python manage.py test "$@" "$mode" -v 2
}
run_ph1b --keepdb "${generic_files[@]}" &&
  run_ph1b --keepdb "${writers[@]}" &&
  run_ph1b --keepdb "${gio[@]}" &&
  run_ph1b --keepdb "${planning[@]}" &&
  run_ph1b --keepdb "${operations[@]}" &&
  run_ph1b --keepdb "${quick[@]}" &&
  run_ph1b --noinput "${generic_files[@]}" &&
  run_ph1b --noinput "${ux05[@]}" &&
  run_ph1b --noinput "${writers[@]}" &&
  run_ph1b --noinput "${gio[@]}" &&
  run_ph1b --noinput "${planning[@]}" &&
  run_ph1b --noinput "${operations[@]}" &&
  run_ph1b --noinput "${quick[@]}" &&
  run_ph1b --noinput "${adjacent[@]}"
```

#### PH1B-FINAL-QA-01-FIX-02

مالک PASS هر هفت گروه keepdb و هر هشت گروه clean، شامل `generic_files` در هر دو حالت، preflight ایزولهٔ PostgreSQL 19.0 و بررسی‌های قبلی migration و schema را تأیید کرد. U01–U22، Django 73/73 و Node 5/5 معتبرند. نتیجهٔ اجرای اولیهٔ فایل‌ها پیش از FIX-01 تاریخی است. این اصلاح فقط harness مرورگر را تغییر داد. UI جدید ندارد و تکرار گروه‌های موفق یا پذیرش دستی لازم نیست.

در اجرای مالک، LiveServer شروع شد. Chrome با Node.js v24.17.0 پس از دو POST به `/order/quick_packing_datatable/` در `/order/quick_packing/1/`، با مودال بسته، در `checkOtherPending` خط ۱۹۸ و `scenario` خط ۲۸۳ متوقف شد. خطای اصلی `Error: pending breakdown did not open` بود. شروع سرور به‌تنهایی نتیجهٔ آزمون LiveServer را تعیین نمی‌کند. [علت و معیارهای بررسی](TEST_MATRIX.md#ph1b-final-qa-01-fix-02)

**برنامهٔ تاریخی اجرای FIX-02.** پس از بازبینی سرپرست و [preflight](#ph1b-preflight)، در ترمینال اول LiveServer تازه را با دادهٔ مصنوعی و media موقت شروع کنید. هنگام انتظار سرور، در ترمینال دوم از ریشهٔ مخزن روی میزبان دارای Node و google-chrome فرمان مرورگر را اجرا کنید. لاگ حاوی نشست آزمایشی است و باید خصوصی بماند.

```bash
umask 077
dc top web && ph1b_preflight &&
  dc exec -T web sh -c 'PACKING_UX03_SMOKE_HOST=$(hostname -i | cut -d" " -f1) python -m order.tests_js.packing_ux03_live' > /tmp/packing-ux05-live.log 2>&1
```

```bash
node order/tests_js/packing_ux03_browser.mjs /tmp/packing-ux05-live.log
```

انتظار یک PASS LiveServer و PASS انگلیسی LTR با عرض ۱۴۴۰ و فارسی RTL با عرض ۳۷۵ است. شمارش، زمان، SHA، وضعیت worktree، محیط، DB، نتیجهٔ هر بسته و مقایسهٔ keepdb و clean ثبت شوند. آزمون‌های مشترک دو حالت باید نتیجهٔ یکسان داشته باشند. نتیجهٔ مکمل فقط در clean ثبت می‌شود. در صورت اختلاف هیچ نتیجه‌ای برای پذیرش انتخاب نشود. flatpickr تا اثبات اثر عملکردی معوق است.

اگر اجرا شکست خورد، پیام اصلی، زبان و اولین assertion ناموفق را ثبت کنید. دریافت نتیجهٔ هر دو فرایند، بازبینی سرپرست و تکمیل مستندات پیش از درخواست مجوز صریح مالک برای commit و checkpoint لازم است.

### پذیرش دستی UX-05

محیط فقط `http://127.0.0.1:1000` روی `portal_test` ایزوله با دادهٔ مصنوعی و 0150 است. از سفارش‌های تازه بدون سابقهٔ واقعی و نقش ویرایشگر فعال `packing_user_p` دارای scope سفارش استفاده کنید. نام و شناسهٔ هر نمونه، نقش، عرض، زبان، تاریخ و مشاهدهٔ PASS/FAIL/BLOCKED/NOT RUN را ثبت کنید. از ارسال بیرونی استفاده نکنید.

#### U21 — پیشنهادهای سایر اسناد قابل مشاهده، PASS طبق گزارش مالک

1. در `http://127.0.0.1:1000/order/quick_packing/` چهار پیش‌نویس Air با شمارهٔ A، QA-125، QA-132 و QA-138 بسازید. یک سفارش مصنوعی با کل مؤثر ۱۵۰۰، GIO برابر ۴۵۰ و تخصیص واقعی فعال ۵۰ در سند جدا آماده کنید. در سه سند اخیر از جدول Orders و دکمهٔ Propose مقدارهای ۴۰۰، ۳۵۰ و ۲۰۰ را با Save Packing ثبت کنید. در سند جدا برای سفارش دیگری با همان SKU و پارت، پیشنهاد ۷۰ ثبت کنید.
2. در سند A همان سفارش اول را جست‌وجو و Propose را بزنید. زیر شناسه در Selected Items مرحله، کل ۱۵۰۰، مانده ۱۴۵۰، ظرفیت واقعی ۴۰۰ و مجموع پیشنهادهای در انتظار سایر پکینگ‌های قابل مشاهده ۹۵۰ دیده شوند. روی عنوان مجموع به‌وسیلهٔ کلیک یا Tab و Enter جزئیات را باز کنید. شماره‌های QA-125، QA-132 و QA-138 با مقادیر ۴۰۰، ۳۵۰ و ۲۰۰ دیده شوند. مبلغ ۷۰، نام کاربر، یادداشت و اطلاعات سند دیگر نباید در breakdown باشند. در صورت خالی بودن شماره، شناسهٔ سند طبق قرارداد پرتال نمایش داده می‌شود.
3. مقدار پیشنهادی A را ۱۲۵٫۱۲۵۱ وارد کنید. مجموع باید مستقل بماند. یک بار Save و بازخوانی در `http://127.0.0.1:1000/order/quick_packing/<packing_id>/` انجام دهید. جمع واقعی A صفر است. در سند QA-125 تأیید ۴۰۰ را ذخیره کنید و A را دوباره باز کنید. مانده ۱۰۵۰، ظرفیت صفر، مجموع ۵۵۰ و فقط دو سند باقی‌مانده دیده شوند. QA-132 را رد و ذخیره کنید. پس از refresh انتظار ۲۰۰ و تنها QA-138 است. آن را نیز رد کنید. مجموع صفر و فهرست بدون سند باشد. در اسناد جدا، مقادیر ۱۲۳۴٫۵۰۰۱ و ۲۰۰٫۴۹۹۹ باید به `1,435` برسند.
4. روی نمونهٔ دیگر، حساب ویرایشگر را فقط به A و یک سند دارای همان سفارش اختصاص دهید. سند دیگر به ویرایشگر دیگری تعلق داشته باشد. در ردیف و پاسخ JSON جدول فقط مقدار و شمارهٔ سند مجاز دیده شوند. با `packing_viewer` دارای scope سفارش هر دو سند در تاریخچهٔ قابل مشاهده باشند و دکمهٔ تغییر عرضه نشود. کاربر MAC با سفارش خارج از scope نباید ردیف یا جزئیات آن را دریافت کند. حذف‌شده‌ها را فقط در fixture مصنوعی خودکار بررسی کنید. Overview و `http://127.0.0.1:1000/order/quick_packing/<packing_id>/?export_excel=1` باید فقط اثر تخصیص واقعی را نشان دهند.

#### U22 — چیدمان فشردهٔ شناسه، PASS طبق گزارش مالک

1. در تب Packing details و Selected Items همان URL، یک پیشنهاد تازه و یک پیشنهاد ذخیره‌شده با شمارهٔ سفارش، SKU کوتاه و پارت کوتاه باز کنید. انگلیسی LTR و فارسی RTL در ۱۴۴۰ باید هر سه را در یک خط و در ترتیب منطقی نشان دهند. برچسب SKU، عنوان‌های کامل، نشان وضعیت و اطلاعات مرحله حفظ شوند. در ۳۷۵ با پارت بلند بدون فاصله و شمارهٔ بلند، شکست طبیعی خطوط مجاز است. برش، هم‌پوشانی یا اسکرول افقی جدید در ردیف شکست است.
2. عنوان مجموع را باز و بسته کنید. در چند سند، فهرست باید محدود به ارتفاع و قابل پیمایش باشد. فیلد مقدار، یادداشت، تأیید، رد و Undo را بررسی کنید. گروه تصمیم و کامنت در دو انتهای منطقی باقی بمانند. تغییر موقت مقدار و یادداشت و Undo باید متن و مقدار را حفظ کند. ثبت کامنت دارای دو فایل، Save اصلی را اجرا نکند.
3. پس از Save و refresh، مقدار خام و نمایشی، شمارش و آیکن‌های مستقل، تاریخچهٔ پیوست، آکاردیون ردشده‌ها و جزئیات ثبت و تصمیم را بررسی کنید. پیشنهاد تأییدشده باید روی ردیف واقعی با دو مسیر کامنت مستقل دیده شود. جدول باید جست‌وجو، فیلتر، صفحه‌بندی و افزودن را بدون ستون پنهان جدید حفظ کند. پذیرش فاز فقط با گیت کامل و تأیید صریح مالک انجام می‌شود.
