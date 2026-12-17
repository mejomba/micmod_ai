# پذیرش عملی پرتال — A1.3a اتصال نسخه مرکزی تقویم

[استاندارد سراسری پذیرش](../PORTAL_ACCEPTANCE_STANDARD.md) | [ماتریس تست](TEST_MATRIX.md) | [عملیات](OPERATIONS.md) | [معماری A1.3](REVIEW_A1_3_ENGINE_INTEGRATION.md)

**وضعیت 2026-12-17:** پس از رفع خطای `wf_sched_calendar_link_pair`، کاربر موفقیت تست‌های اصلاحی و کل Regression را گزارش کرد؛ شمارش دقیق PASS/FAIL/SKIP اجرای نهایی به‌صورت لاگ مستقل دریافت نشده است. اجرای clean-DB طبق گزارش کاربر **PASS** است؛ اجرای مرورگر به‌دلیل نبود Policy در portal_test تا آماده‌سازی fixture آزمایشی **BLOCKED** است؛ A1.3a هنوز accepted نیست.

## دامنه واقعی قابل مشاهده

A1.3a **فقط سرویس/مدل/Guard اتصال نسخه Published تقویم مرکزی به Draft policy و materialization** را پیاده کرده است؛ در این فاز **صفحه/دکمه/فیلد تازه برای انتخاب نسخه تقویم مرکزی در UI وجود ندارد**. نه فیلد `central_calendar_version` و نه snapshot در فرم `CalendarForm` نمایش داده نمی‌شوند. این وضعیت آگاهانه است، نه PASS از منظر UI اتصال؛ اعتبارسنجی link/repin/clone/snapshot و SQL guard از طریق تست‌های `workflow.test_policy_calendar_link` انجام می‌شود. در مراحل UI بعدی باید سناریوهای انتخاب نسخه/نمایش Coverage/منشأ جدا تعریف شوند؛ در A1.3a نباید ادعای وجود آن‌ها یا قابلیت عملیاتی linked policy داشت.

**محیط امن:** پرتال Docker تست در همان ماشین با base URL `http://127.0.0.1:1000` (یا `http://localhost:1000`)؛ localhost از روی سیستم میزبان Windows الزاماً همان محیط Ubuntu نیست. فقط داده مصنوعی در `portal_test` ایزوله و فقط Draft آزمایشی؛ نه محیط production، نه policy منتشرشده جدید، نه refresh/queue/سرویس بیرونی. `<draft_id>` شناسه واقعی Draft و `<published_id>` شناسه Published خود آن محیط است؛ URLها از `_keenthemes/urls.py` و `workflow/scheduling/urls.py` تأیید شده‌اند. در صورت نبود Policy/Draft، طبق دستور ایزوله و idempotent همین سند یک Draft غیرفعال با کد مستقل QA بسازید؛ قبل از انجام آن سناریوها BLOCKED هستند و هیچ IDای حدس زده نشود.

## رفع مانع داده: فهرست Policy خالی است — 2026-12-17

**گزارش واقعی کاربر:** `/workflow/scheduling/` در دیتابیس `portal_test` هیچ Policy ندارد و بنابراین UI-02 تا UI-07 برای `<draft_id>` قابل اجرا نبوده‌اند؛ وضعیت فعلی **BLOCKED (no draft fixture)**، نه PASS. در Django، اجرای `manage.py test` داده‌های خود را در `test_portal_test` جداگانه ایجاد می‌کند؛ عدم وجود Policy در `portal_test` نتیجه شکست Unit Test نیست. هرگز `test_portal_test` را به UI عملیاتی وصل یا داده‌های آن را کپی نکنید.

**گام ایمن آماده‌سازی یک پیش‌نویس تست، بدون اجرای Seed عملیاتی/انتشار/Forecast/Queue** (فقط در Ubuntu با Compose `portal-test`، و پس از تأیید `portal_test` / `db` و محیط ایزوله):

```bash
dc exec -T web python manage.py shell <<'PY'
import os
from django.db import connection, transaction
from workflow.scheduling.models import WorkflowSchedulePolicy

db = connection.settings_dict
if (db['ENGINE'] != 'django.db.backends.postgresql'
    or db['NAME'] != 'portal_test'
    or db['HOST'] != 'db'
    or db['USER'] != 'portal_test'
    or os.environ.get('WORKFLOW_SCHEDULING_AUTO_ENABLED') != '0'):
    raise RuntimeError('Refusing to seed outside isolated portal_test Docker configuration.')

with transaction.atomic():
    policy, created = WorkflowSchedulePolicy.objects.get_or_create(
        workflow_key='order',
        code='qa-a13a-ui-20261217',
        version=1,
        defaults={
            'name': 'QA A1.3a Portal',
            'description': 'Isolated manual UI acceptance draft; never publish or refresh.',
            'status': 'draft',
            'is_active': False,
        },
    )
    if policy.status != 'draft' or policy.is_active:
        raise RuntimeError('QA policy is not an inactive draft; stop.')
print('Created:', created, '| Draft ID:', policy.pk)
print('Index: http://127.0.0.1:1000/workflow/scheduling/')
print(f'Detail: http://127.0.0.1:1000/workflow/scheduling/{policy.pk}/')
print(f'Calendar: http://127.0.0.1:1000/workflow/scheduling/{policy.pk}/edit/calendar/')
print(f'Exception: http://127.0.0.1:1000/workflow/scheduling/{policy.pk}/edit/exception/')
PY
```

این فرمان **مستقیم Django ORM، فقط یک ردیف Draft جدید یا همان ردیف موجود با همان کلید** را می‌سازد و اجرای تکراری آن نباید ردیف تکراری بسازد. `seed_policy('order')` عمداً استفاده نشود زیرا خانواده `central-arrival` عملیاتی را هدف می‌گیرد. دکمه Publish، Apply-to-open یا Refresh را نزنید. هیچ داده customer/order واقعی در این سناریو لازم نیست. برای نقش دارای permission (ترجیحاً superuser ایزوله) صفحه فهرست را دوباره بارگذاری کنید، روی `QA A1.3a Portal` کلیک و شناسه واقعی چاپ‌شده را در سناریوهای زیر جایگزین کنید.

**سیاست Published:** اگر `portal_test` نمونه Published از قبل ندارد، سناریوهای Published در UI-02 و UI-06 به‌صورت **BLOCKED / NOT RUN** باقی می‌مانند؛ برای سبز کردن این سناریوها Published خیالی نسازید، داده Production منتقل نکنید و Policy عملیاتی منتشر نکنید. تست‌های دسترسی/guard آن در Regression جداگانه اجرا شده‌اند؛ برای تأیید بصری Published، طرح مستقل fixture مصنوعی ایزوله و مجوز صریح لازم است.

**پذیرش Clean Test DB:** هنگام اجرای همان Regression بدون `--keepdb`، اگر Django برای حذف دیتابیس تست قدیمی سؤال پرسید و **هدف دقیقاً `test_portal_test`** و اتصال `db` بود، وارد کردن `yes` مجاز است. این کار `portal_test` را حذف نمی‌کند. برای هر نام دیگر، محیط نامشخص، یا اجرای هم‌زمان Runner دیگر، `no` وارد کنید و بررسی کنید. از `dc down -v` و پاک کردن `postgres_data` استفاده نشود. پس از اجرای تست Clean، وضعیت و شمارش PASS/FAIL/SKIP و نتیجه سناریوهای UI جداگانه گزارش شوند. 

## مراحل کاربر و مواردی که باید دقیقاً مشاهده کند

### UI-01 — فهرست سیاست‌های زمان‌بندی
- نشانی: `http://127.0.0.1:1000/workflow/scheduling/`
- نقش: superuser تست یا دارای `workflow.view_workflowschedulepolicy`.
- گام‌ها: ورود؛ بازکردن لینک؛ بررسی جدول؛ انتخاب `Order` از فیلتر Workflow و اعمال؛ بازگشت به «همه گردش کارها»؛ کلیک نام یکی از policyها.
- انتظار: جدول دارای «سیاست / گردش کار / نسخه / وضعیت / اعتبار از» و فیلتر Workflow و صفحه‌بندی در صورت وجود بیش از یک صفحه؛ انتخاب فیلتر نتایج را محدود می‌کند؛ لینک policy وارد صفحه جزئیات همان رکورد می‌شود. در محیط بدون policy فقط وضعیت بی‌داده گزارش شود، نه PASS کاذب.
- ظاهر: ستون‌ها خوانا، دکمه فیلتر هم‌تراز، متن‌های فارسی بدون به‌هم‌ریختگی، عناصر روی عرض کوچک بدون پوشاندن اقدامات؛ هیچ تغییر ظاهری جدیدی در A1.3a انتظار نمی‌رود.
- نتیجه: NOT RUN.

### UI-02 — جزئیات Policy و تفکیک Draft/Published
- نشانی: `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/` و `http://127.0.0.1:1000/workflow/scheduling/<published_id>/`.
- نقش: superuser تست با permissionهای مربوط به Policy.
- گام‌ها: بازکردن هر دو URL؛ بررسی سرصفحه `name · vN`، workflow/code/status، لینک نسخه‌ها؛ مرور بخش‌های «تقویم‌ها»، «تعطیلات و استثناها»، «مدت مراحل»، «قوانین شرطی» و «مسیرها».
- انتظار: Draft برای نقش مجاز دکمه افزودن/ویرایش دارد؛ Published برچسب فقط‌خواندنی دارد و نمی‌توان وارد فرم ویرایشش شد (درخواست مستقیم GET باید 403 بدهد). هیچ حذف خودکار calendar/rule/stage و هیچ UI جدیدی برای Central link در این فاز نیست.
- ظاهر: بخش‌ها به‌صورت کارت، عنوان و اقدامات در یک ردیف قابل‌خواندن، جدول‌ها بدون هم‌پوشانی، وضعیت نسخه روشن؛ لینک نسخه‌ها کار می‌کند.
- **عملیات ممنوع در این پذیرش:** «اعتبارسنجی و انتشار» و «اعمال نسخه به اسناد باز» را نزنید؛ Preview سند واقعی فقط در صورت داشتن داده ساختگی و مجوز مربوطه و به‌عنوان آزمون read-only مجزا.
- نتیجه: NOT RUN.

### UI-03 — افزودن تقویم مستقل Legacy (مسیر مثبت و اصلاح Regression)
- نشانی: `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/edit/calendar/`
- نقش: superuser تست یا دارای `workflow.add_workflowcalendar` و مجوز مشاهده Policy.
- داده: یک Draft تست؛ نام `QA Weekend`، code یکتای `qa_weekend_20261217`، timezone `Asia/Tehran`، انتخاب روزهای 0,5,6 (دوشنبه، شنبه، یکشنبه؛ اندیس 0=دوشنبه)، فعال.
- گام‌ها: از جزئیات Draft در کارت «تقویم‌ها» روی «+ افزودن» بزنید؛ وجود فیلدهای «عنوان، شناسه تقویم، منطقه زمانی، روزهای کاری هفته، فعال» را بررسی کنید؛ مقادیر بالا را وارد و «ذخیره پیش‌نویس» بزنید؛ صفحه جزئیات را reload کنید.
- انتظار: هدایت به `/workflow/scheduling/<draft_id>/` (HTTP 302)، وجود یک ردیف با همان نام، code، timezone، روزها و وضعیت فعال؛ پس از Refresh مقادیر حفظ شوند؛ پیام `Constraint wf_sched_calendar_link_pair is violated` ظاهر نشود. تقویم‌های دیگر تغییر نکنند.
- ظاهر: صفحه ویرایش Metronic، عنوان «ویرایش پیش‌نویس»، برچسب هر فیلد، checkboxهای روزهای هفته قابل انتخاب، چینش responsive (`col-12 / col-md-6 / col-xl-4`)، دکمه‌های «ذخیره پیش‌نویس» و «بازگشت»، بدون فیلد اضافه مرکزی.
- نتیجه: NOT RUN.

### UI-04 — خطاهای تقویم و نبود duplicate
- نشانی: `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/edit/calendar/`
- گام‌ها: در فرم Draft با `code` موجود همان policy تقویم دیگری بسازید؛ همچنین timezone نامعتبر و انتخاب بدون هیچ روز کاری را در ارسال‌های مجزا امتحان کنید؛ در پایان «بازگشت» بزنید.
- انتظار: برای داده نامعتبر فرم در همان صفحه باقی بماند، خطای قابل‌خواندن زیر فیلد یا بالای فرم دیده شود، ردیف جدید ساخته نشود و هیچ تقویم قبلی تغییر نکند؛ هیچ 500/traceback. پس از خطا، فرم با ورودی صحیح امکان ذخیره داشته باشد.
- ظاهر: خطای فرم قابل رؤیت و در فیلد مربوطه، دکمه‌ها و فاصله‌ها سالم باشند.
- نتیجه: NOT RUN.

### UI-05 — افزودن استثنای تقویم و عدم تکرار
- نشانی: `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/edit/exception/`
- نقش: مجوز `workflow.add_workflowcalendarexception` و مشاهده Policy.
- گام‌ها: از کارت «تعطیلات و استثناها» روی «+ افزودن» بزنید؛ فیلد `calendar` را روی همان `QA Weekend` تنظیم کنید؛ تاریخ میلادی مثلاً `2027-07-14`، «روز کاری است» روشن، توضیح `QA exception`؛ ذخیره کنید و ردیف را بررسی کنید. همان `calendar/date` را دوباره ثبت کنید. Calendar متعلق به Policy دیگر نباید در انتخاب‌ها باشد.
- انتظار: ثبت اول با HTTP 302 و یک ردیف تاریخ/تقویم/کاری/توضیح در جزئیات؛ ثبت تکراری رد شود، ردیف تکراری ساخته نشود، هیچ 500؛ انتخاب تقویم فقط از همان Draft. تاریخ و متن بعد از refresh حفظ شوند.
- ظاهر: date input واضح، عنوان و برچسب «تاریخ میلادی / تقویم / روز کاری است / توضیحات»، دکمه ذخیره و بازگشت، بدون هم‌پوشانی.
- نتیجه: NOT RUN.

### UI-06 — دسترسی و عدم تغییر Published
- نشانی‌ها: `/workflow/scheduling/`، `/workflow/scheduling/<published_id>/`، `/workflow/scheduling/<published_id>/edit/calendar/` و `/workflow/scheduling/<draft_id>/edit/calendar/`.
- نقش‌ها: کاربر فقط مشاهده‌کننده با `workflow.view_workflowschedulepolicy`، بدون add/change؛ کاربر فاقد مشاهده؛ superuser تست.
- گام‌ها: با مشاهده‌کننده فهرست/جزئیات را باز کنید؛ فرم افزودن را مستقیم در آدرس وارد کنید؛ با کاربر فاقد مجوز فهرست را باز کنید؛ با superuser فرم ویرایش نسخه Published را مستقیم درخواست کنید.
- انتظار: مشاهده‌کننده فقط read-only؛ درخواست تغییر بدون permission=403، فهرست برای فاقد view=403، تغییر Published حتی برای superuser=403؛ هیچ mutation. وضعیت‌های واقعی HTTP را ثبت کنید.
- ظاهر: دکمه‌های افزودن/ویرایش برای مشاهده‌کننده نمایش داده نشوند، پیام read-only برای Published نمایش داده شود. تغییر layout بدون مجوز مجاز نیست.
- نتیجه: NOT RUN.

### UI-07 — سلامت بصری و نبود رگرسیون
- نشانی‌ها: فهرست، جزئیات Draft/Published، افزودن تقویم و استثنا در همین سند.
- گام‌ها: اندازه‌های رایج دسکتاپ و موبایل، فارسی (در صورت امکان انگلیسی)، نوار و breadcrumb، دکمه‌ها، placeholder، checkbox و پیام‌های خطا را بررسی کنید؛ بارگذاری مجدد و پیمایش با Tab را امتحان کنید؛ کنسول مرورگر را برای خطای JS ناشی از تغییر بررسی کنید.
- انتظار: عدم خروج عناصر از صفحه، فرم قابل‌استفاده با صفحه‌کلید، ترتیب خوانا و نمایش برچسب/خطای درست، باقی‌ماندن تمام امکانات قدیمی. A1.3a هیچ redesign یا حذف UI را مجاز نمی‌کند.
- نتیجه: NOT RUN.

## موارد فنی مکمل و Gate

- **فنی گزارش‌شده توسط کاربر:** ۱۳ تست اصلاحی موفق، Regression کامل `--keepdb` موفق؛ شمارش دقیق/skip و سند log نهایی دریافت نشده. این نتایج **user-reported** هستند، نه اجرا توسط دستیار.
- **فنیِ باقی‌مانده:** `check`، `makemigrations workflow --check --dry-run`، `migrate --plan` و اعمال واقعی Migration `0016_policy_calendar_link` **روی `portal_test` آزمایشی**؛ Regression بدون `--keepdb` به گزارش کاربر PASS شده است. از `dc down -v` یا پاک‌کردن `portal_test` استفاده نشود.
- **پذیرش link/materialization مرکزی:** تست‌های `workflow.test_policy_calendar_link` شامل exact Published version، repin، clone، provenance، override/makeup، SQL guard، race و rollback؛ **هیچ UI برای انجام آن در A1.3a وجود ندارد.** وضعیت آزمون دستی این قابلیت: N/A (بدون UI در دامنه). UI موجودِ تقویم Legacy باید توسط کاربر طبق UI-01 تا UI-07 تأیید شود.
- **شرط عبور:** clean suite موفق، Migration تأییدشده در `portal_test`، بررسی/تأیید عملی سناریوهای مرتبط توسط کاربر، ثبت نتایج PASS/FAIL/NOT RUN و تأیید صریح Gate. تا آن زمان A1.3b آغاز نشود؛ هیچ publish linked policy، refresh/queue، seed عملیاتی یا ادعای UI مرکزی نداشته باشیم.


## مانع جدید گزارش‌شده در 2026-12-17
- کاربر موفقیت Regression بدون `--keepdb` را تأیید کرد؛ خروجی خام تعداد تست و skip ارائه نشده است. وضعیت Clean test gate: PASS by user، مستقل از portal DB.
- Migration `0016_policy_calendar_link` در DB `portal_test` هنوز `[ ]` بوده و فرم‌های ویرایش خطای دیتابیس می‌دهند. سناریوهای UI-02 تا UI-07 فعلاً BLOCKED هستند؛ حتی در صورت وجود Draft، قبل از اعمال Migration نباید اجرا شوند.
- ترتیب رفع در Ubuntu: با `dc exec web python manage.py shell` نام/میزبان/کاربر دیتابیس را تطبیق دهید؛ `showmigrations workflow` و `migrate workflow 0016_policy_calendar_link --plan`؛ فقط در DB ایزوله آزمایشی و با برنامه مورد انتظار، migrate هدف را اجرا کنید. پس از `[X] 0016_policy_calendar_link` و `manage.py check`، Draft مصنوعی دستور بالا و آزمون UI را پیگیری کنید. هیچ Migration واقعی در GitHub یا VM توسط دستیار اجرا نشده است.

## پذیرش عملی بسته اصلاحات خوانایی و فرم‌های زمان‌بندی — 2026-12-17

**وضعیت:** کد/تست‌های جدید ثبت شدند ولی اجرای Django/PostgreSQL و مرورگر در محیط دستیار ممکن نبود؛ این بسته هنوز **NOT RUN / pending** است. Regression قبلی کاربر مربوط به SHA قبل از این بسته بوده و جایگزین تست مجدد نیست.

Base URL تست در Ubuntu: \`http://127.0.0.1:1000\`. باید Schema روی \`portal_test\` تا \`0016_policy_calendar_link\` اعمال شده باشد؛ اجرای موفق clean tests روی \`test_portal_test\` جایگزین این پیش‌نیاز نمی‌شود. نقش تست superuser ایزوله و Draft آزمایشی غیرفعال (مانند \`qa-a13a-ui-20261217\`) است. \`<draft_id>\` فقط با ID واقعی جایگزین شود، انتشار/Refresh ممنوع.

| شناسه | صفحه/آدرس واقعی | گام عملی و انتظار PASS | وضعیت |
|---|---|---|---|
| UI-R01 | \`/workflow/scheduling/\` | فهرست سیاست‌ها را باز کنید؛ سربرگ و مقادیر پنج ستون باید وسط‌چین، لینک و فیلتر Workflow، صفحه‌بندی و نمای موبایل بدون اختلال باشند. | NOT RUN |
| UI-R02 | \`/workflow/scheduling/<draft_id>/edit/calendar/\` | «منطقه زمانی» باید \`select\` باشد نه textbox؛ Asia/Tehran، UTC، Asia/Shanghai و سایر مناطق IANA به‌همراه offset امروز UTC دیده شوند؛ timezone نامعتبر با POST دستکاری‌شده رد شود. offset مناطق دارای DST با فصل ممکن است تفاوت داشته باشد. | NOT RUN |
| UI-R03 | همان | راهنمای هر فیلد دیده شود؛ «شناسه تقویم» دستی، یکتای همان نسخه و مورد ارجاع مراحل/قوانین است. یک نام/کد آزمایشی یکتا، zone و روزهای کاری وارد و ذخیره کنید، Redirect و ماندگاری بعد از Refresh را بررسی کنید؛ کد تکراری رد شود. | NOT RUN |
| UI-R04 | \`/workflow/scheduling/<draft_id>/edit/exception/\` | تاریخ میلادی را با انتخابگر شمسی باز کنید؛ ماه قبل/بعد و روز شمسی قابل کلیک، معادل میلادی داخل input، معادل شمسی کنار دکمه و بعد از ذخیره تاریخ میلادی همان روز نمایش داده شود. تغییر مستقیم ورودی میلادی نیز باید معادل شمسی را تازه کند؛ JS خاموش، ورودی میلادی کار کند. | NOT RUN |
| UI-R05 | همان | تیک «روز کاری است (بدون تیک = تعطیل)» و راهنما واضح‌اند؛ ثبت همان تاریخ یک‌بار با تیک و بار دیگر بدون تیک در داده‌های جداگانه، نمایش «کاری» و «تعطیل»، جلوگیری از تکرار همان تاریخ/تقویم، اعتبارسنجی/مجوز مناسب. | NOT RUN |
| UI-R06 | \`/workflow/scheduling/<draft_id>/\` | در بلوک «تعطیلات و استثناها» ۳ تاریخ آزمایشی به ترتیب درج نامرتب بسازید؛ پس از Refresh نمایش باید بر اساس تاریخ میلادی مؤثر صعودی باشد، نه PK. | NOT RUN |
| UI-R07 | \`/workflow/scheduling/<draft_id>/edit/stage/\` | توضیح کنار هر فیلد و بخش مثال‌های \`elapsed\` (۵-۲=۳ روز کاری)، \`restart\` (۵ روز کامل از اکنون)، overdue فقط برای مرحله جاری واجدشرایط خوانا باشد؛ اعتبارسنجی و ذخیره فرم موجود تغییری نکند. | NOT RUN |
| UI-R08 | \`/workflow/scheduling/<draft_id>/\` | تمام پنج بخش «تقویم‌ها»، «تعطیلات و استثناها»، «مدت مراحل»، «قوانین شرطی» و «مسیرها» باید header مشخص با ستون عملیات داشته باشند. در مدت مراحل «مدت استاندارد» و «مدت اضافه در تأخیر» جداگانه خوانده شوند؛ کارت خالی colspan مناسب و روی موبایل جدول قابل پیمایش باشد. | NOT RUN |
| UI-R09 | \`/workflow/scheduling/<published_id>/\` و صفحات ویرایش آن | اگر Published آزمایشی مجاز موجود است، خواندن ممکن ولی ویرایش 403؛ نقش فاقد permission افزودن/ویرایش نبیند؛ هیچ publish یا ارتقای عملیاتی برای تست ایجاد نشود. در نبود fixture ایمن BLOCKED. | NOT RUN |

**موارد عدم‌رگرسیون:** همه فیلدها و ویجت‌های قدیمی، فرم‌های قانون شرطی و مسیر، فیلتر/صفحه‌بندی/نسخه‌ها، محدودیت‌ها، عدم تغییر engine/calculation/fingerprint/queue، تاریخ ذخیره‌شده Gregorian و تاریخ‌های موجود بدون تبدیل خودکار. آزمون نمای فارسی/انگلیسی، دسکتاپ/موبایل، پیام خطا و keyboard/Tab نیز لازم است. JSِ تقویم شمسی فقط نمایشگر و converter سمت کلاینت است؛ API و DB فقط ISO Gregorian ذخیره می‌کنند. نبود پشتیبانی \`Intl Persian calendar\` باید input میلادی را قابل‌استفاده باقی بگذارد.

**تست فنی مستقیم پس از pull:** \`dc exec web python manage.py test order.test_scheduling_portal workflow.test_policy_calendar_link --keepdb -v 2\`؛ سپس ۱۶ ماژول Regression ثبت‌شده در \`OPERATIONS.md\` روی keepdb و clean؛ \`manage.py check\` و \`makemigrations workflow --check --dry-run\`، بدون تخریب دیتابیس عملیاتی/volume. Browser واقعی برای تایید انتخابگر شمسی ضروری است.

## سناریوهای مکمل پس از بازخورد 2026-12-17

| شناسه | نشانی | مراحل آزمایش و معیار قبولی | وضعیت |
|---|---|---|---|
| UI-R10 | `http://127.0.0.1:1000/workflow/scheduling/` | صفحه را پس از دریافت کامیت تازه با Refresh اجباری باز کنید؛ در نسخه فارسی/انگلیسی و دسکتاپ/موبایل، نوشته‌های **سربرگ پنج ستون** و مقدارهای ردیف دقیقاً در مرکز هر ستون باشند. در DevTools computed style روی همه `th`ها `text-align: center` باشد؛ فیلتر و لینک سیاست حفظ شوند. | NOT RUN |
| UI-R11 | `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/` | همه پنج جدول «تقویم‌ها / تعطیلات و استثناها / مدت مراحل / قوانین شرطی / مسیرها» را بررسی کنید؛ `th` و `td` در مرکز ستون باشند و برچسب/عملیات/سربرگ با هر داده هم‌تراز بماند. نسخه فارسی/انگلیسی و نمایش موبایل بدون هم‌پوشانی. | NOT RUN |
| UI-R12 | `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/`، بخش «مسیرها» | متن راهنما باید قبل از جدول و به همان زبان UI نمایش داده شود: مبدأ/مقصد، شرط، اولویت، فقط مسیرهای فعال، `alternatives` (چند مسیر معتبر بدون تاریخ یکتا)، `parallel` (دیرترین زمان پایان)، مثال حمل هوایی، هشدار عدم تغییر وضعیت واقعی سفارش. هیچ مسیر یا Policy برای خواندن این راهنما لازم نیست؛ در جدول خالی هم دیده شود. | NOT RUN |

تست کد مستقیم: `dc exec web python manage.py test order.test_scheduling_portal.SchedulingPortalTests.test_scheduling_table_header_alignment_and_route_help --keepdb -v 2`؛ سپس `order.test_scheduling_portal` و Regression کامل فاز. بررسی Chrome واقعی برای CSS ضروری است؛ صرف markup PASS ظاهری نیست.
