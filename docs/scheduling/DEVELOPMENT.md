# روند اجباری توسعه و نگهداری

[مرجع اصلی](README.md) | [معماری](ARCHITECTURE.md) | [ماتریس آزمون](TEST_MATRIX.md) | [دفتر تغییرات](ROADMAP.md)

## Definition of Done — برای هر مرحله و هر نوع توسعه

**تغییر کد بدون اصلاح مستندات مرتبط کامل نیست.** این قاعده شامل توسعه قابلیت، رفع خطا، تغییر تست، بهبود ظاهر/کارایی، تغییر پیکربندی، دسترسی، Migration، Seed و رفتار عملیاتی است. این الزام برای هر پروژه/ماژول در همین مخزن طبق AGENTS.md برقرار است. ثبت در چت، توضیح کامیت به‌تنهایی یا وعده اصلاح بعدی جایگزین سند دائمی نیست.

1. محدوده و پذیرش: کار خواسته‌شده، وضعیت فعلی، قابلیت‌های موجود که باید حفظ شوند، تست‌های مرتبط، محدودیت‌ها و تصمیماتی را که هنوز تأیید نشده‌اند مشخص کنید. مرحلهٔ بعدی همان مسیر را بدون عبور از Gate شروع نکنید. انتظار برای پذیرش Shop مانع توسعهٔ مستقل بخش‌های دیگر پرتال نیست.
2. مبنا را طبق [سیاست الزامی Git نسخهٔ ۱٫۰](../GIT_WORKFLOW.md) بررسی کنید. حساب GitHub باید `mejomba` و مخزن توسعه `mejomba/micmod_ai` باشد. پیش از ویرایش، شاخهٔ کار، HEAD، تغییرات محلی، آخرین `mejomba_dev` روی GitHub و نسخهٔ بازگشتی و تأییدشدهٔ `micmod_ai/main` را تطبیق دهید. اگر مبنا نامشخص یا مغایر است توقف کنید. از SHA واقعی برنچ `backup/pre-<phase>-<YYYYMMDD>-<shortsha>` بسازید و برابری آن را مستقل بررسی کنید.
3. مطالعه کد: مسیرهای مرتبط، تست‌ها، مدل/مدیریت دسترسی، schema و مستندات موجود را بخوانید. از کد واقعی به‌عنوان مرجع نهایی استفاده کنید؛ یک گفتگوی قدیمی یا مستند تاریخی کافی نیست.
4. طراحی: استفاده مجدد از سرویس‌های قبلی، allowlist، کنترل object scope، SQL/batch و عدم ایجاد side effect در گزارش. تغییر قراردادهای عملیاتی یا تصمیم کسب‌وکار خارج از دامنه را به‌عنوان مسئله مشخص مطرح کنید.
5. پیاده‌سازی: فقط برنچ توسعه؛ تغییرهای محدود، قابل بازگشت، بدون دستکاری unrelated. در صورت امکان چند فایل مرتبط را در یک commit منسجم (atomic) ثبت کنید. تست‌ها را برای مسیر مثبت، منفی، عدم دسترسی، خطا، مرز، تکرار، داده ناقص و Regression بنویسید. داده fixture ساختگی و بدون اطلاعات واقعی مشتریان باشد.
6. بررسی: دستورات متناسب با [TEST_MATRIX.md](TEST_MATRIX.md)، check، makemigrations --check --dry-run و در صورت تغییر schema، migrate --plan و تست migration روی دیتابیس آزمایشی. PostgreSQL برای trigger/concurrency ضروری است؛ SQLite جایگزین اثبات این رفتار نیست. تست UI در مرورگر واقعی و کارایی روی دیتای نماینده محیط عملیاتی جداگانه ثبت شوند.
7. مستندسازی همان مرحله: قبل از commit/PR، جدول وضعیت/مبنای README، بخش معماری و محدودیت در صورت تغییر، دستور/انتظار تست و Regression، دفتر ROADMAP، و فایل تخصصی مرتبط را به‌روز کنید. در تغییر عملیاتی OPERATIONS را نیز اصلاح کنید. در ماژول‌های مستقل، سند همان ماژول و فهرست راهنمای آن را به‌روز کنید. تصمیم جدید، ناسازگاری، حذف رفتار، قابلیت برنامه‌ریزی‌شده ولی انجام‌نشده و Migration لازم را صریح بنویسید. اگر سندی نیازمند تغییر محتوایی نیست، در log بنویسید بررسی شد و قرارداد آن تغییری نکرد؛ از تغییر صوری متن اجتناب کنید.
8. بازبینی: diff واقعی نسبت به مبنا، scope، Migration ناخواسته، query/write/permission، قرارداد UI/Excel و diff مستندات را بررسی کنید. commit message روشن. پس از push، HEAD جدید را مستقل با SHA و فهرست فایل‌ها تطبیق دهید؛ force push ممنوع در این روند.
9. گزارش و Gate: نتیجه اجرای واقعی تست‌ها یا عدم امکان اجرا، فرمان دقیق دریافت و تست محلی، SHA، Backup، فایل‌های تغییرکرده، محدودیت‌ها و اقدام بعدی را ثبت کنید. اگر تست را کاربر اجرا کرده، آن را «تأیید کاربر» بنویسید، نه «اجرای دستیار». خطای تست را ابتدا رفع کنید. وضعیت مرحله بعد را بدون تأیید تست و پذیرش لازم به completed تغییر ندهید.
10. [گردش کار رسمی](../GIT_WORKFLOW.md#official-development-and-release-flow) جایگزین الزام شاخهٔ ثابت و مسیر کوتاه PH1C-RELEASE-01 شده است. پس از بررسی diff، تعارض، migration، گیت فنی، پذیرش عملی و مجوز صریح مالک، هوش مصنوعی تغییرات پذیرفته‌شده را فقط در آخرین `micmod_ai/mejomba_dev` ادغام می‌کند. شاخهٔ `feature/shop-supply-tracking-api` تا پذیرش و مجوز ادغام خود مستقل می‌ماند. هر دو انتقال بین مخازن و ایجاد و ادغام PR تولید با مالک است. دسترسی هوش مصنوعی به `micmod_metronic` فقط خواندنی است و تنها استثنا [رفع تعارض با هر هفت شرط](../GIT_WORKFLOW.md#sole-production-repository-exception) است. استقرار بدون build تصمیم جداگانهٔ مالک است. backfill واقعی و ثبت Sepidar مجوز جداگانه می‌خواهند. این گیت انتشار از ادامهٔ Phase 1C مستقل است.

## Gate مستقل پذیرش عملی UI — الزام سراسری جدید (2026-12-17)

علاوه بر تست‌های خودکار، **برای تک‌تک فازها، رفع خطاها و تغییرات** باید یک راهنمای پذیرش عملی متناسب با همان تغییر نوشته و در پاسخ نهایی به کاربر ارائه شود. آدرس صفحه دقیق و واقعی (بر اساس URLconf)، نقش/مجوز، داده نمونه و پیش‌نیاز، مسیر کلیک، نام و مکان فیلد/ستون/دکمه، مقدار مورد انتظار قبل/بعد، refresh، ظاهر/RTL/موبایل، اعتبارسنجی خطا، امنیت/عدم دسترسی، قابلیت‌های قدیمی حفظ‌شده، و PASS/FAIL/NOT RUN هر سناریو مشخص شوند. **موفقیت Regression به‌تنهایی Gate فاز را نمی‌بندد.** مشاهده و تأیید کاربر مستقل ثبت شود. جزئیات و الگوی سراسری: [PORTAL_ACCEPTANCE_STANDARD](../PORTAL_ACCEPTANCE_STANDARD.md). چک‌لیست جاری: [A1.3a پذیرش عملی](ACCEPTANCE_A1_3A_PORTAL.md).

پیش از کدنویسی مسیرهای واقعی و موارد UI را تعیین کن؛ در همان commit سند پذیرش مرحله/ماتریس/دفتر تغییرات را ثبت کن؛ بعد از اجرای تست‌های خودکار **خود دستورهای آزمایش صفحه‌به‌صفحه** را به کاربر بگو (نه صرفاً لینک سند)؛ نتایج را مرحله‌به‌مرحله ثبت کن و تنها پس از تأیید فنی و عملی به مرحله بعد برو. اگر تغییر backend-only باشد، صریحاً «UI جدید ندارد» و علت آن را بیان کن؛ مسیرهای UI موجودِ متأثر را برای عدم‌رگرسیون، و contract سرویس را با آزمون غیر UI پوشش بده. وجود تست خودکار یا نوشته‌شدن چک‌لیست به معنای اجرای دستی آن نیست.

## سیاست تغییر تست

- تست باید رفتار مورد انتظار را اثبات کند، نه صرفاً عدم Exception. Scope، کارت/جدول/Excel، محاسبه مقادیر، null، حد بالا/پایین، history append-only و read-only بودن را در صورت مرتبط بودن assert کنید.
- تست‌های موجود را برای عبور ظاهری حذف یا ضعیف نکنید. اگر fixture با constraint واقعی ناسازگار است، fixture را اصلاح و علت را ثبت کنید؛ constraint کسب‌وکار را حذف نکنید. نمونه: unique_fi_order اجازه دو claim روی همان fi/order را نمی‌دهد؛ تست چند رابطه باید از دو ردیف مجاز استفاده کند.
- در query tests شمارش ردیف واقعی و رفتار Paginator را بررسی کنید. page.object_list ممکن است list باشد؛ وابسته به متد QuerySet در تست نباشید.
- تست pure، Django/PostgreSQL، concurrency، Migration، mock external، browser و performance را جدا گزارش کنید. Syntax JavaScript اثبات عملکرد مرورگر نیست. تست GET باید نبود نوشتن forecast/queue/سند و عدم افشای اطلاعات را بررسی کند.
- داده prod و توکن/API secret را در fixture یا گزارش وارد نکنید. پیش از full suite مطمئن شوید ارتباط‌های خارجی mock/isolated هستند.

## الگوی ثبت هر تغییر (در ROADMAP یا دفتر ماژول)

```markdown
### YYYY-MM-DD — فاز / شناسه تغییر — عنوان
- وضعیت: planned / implemented / tested-by-developer / user-confirmed / released / blocked
- مبنا: SHA قبل از تغییر؛ برنچ؛ Backup و تأیید آن
- هدف و معیار پذیرش:
- رفتار قبل / بعد:
- فایل‌ها و قراردادهای تحت تأثیر:
- قواعد، مجوزها، حدود و تصمیمات:
- Migration / Seed / Worker / Backfill / Sepidar: لازم یا ندارد، با علت
- تست‌های جدید و رگرسیون: module / command / سناریو و نتیجه مورد انتظار
- نتیجه واقعی: تاریخ، محیط، تعداد pass/fail/skip در صورت معلوم، اجراکننده
- بررسی مرورگر / امنیت / کارایی: نتیجه یا هنوز انجام نشده
- مستندات اصلاح‌شده (لینک):
- موارد باقی‌مانده / تصمیم نیازمند تأیید:
- SHA کامیت اجرایی (در گزارش بعدی یا PR پس از ایجاد): ...
- مرحله بعد و شرط ورود:
```

SHA همان کامیتی که سند در آن است را نمی‌توان پیشاپیش به شکل self-reference ثبت کرد؛ SHA مبنا و لینک commit پس از ایجاد در گزارش/PR یا log مرحله بعد کافی است. از اضافه کردن تاریخ یا نتیجه ساختگی خودداری کنید.

## کنترل نگهداری اسناد در Review

برای هر PR، reviewer بررسی کند: رفتار مستند با کد و تست همخوان است؛ نسخه و تاریخ واقعی است؛ تصمیم و محدودیت قابل ردیابی است؛ لینک‌ها و دستورات موجودند؛ هیچ مسئله‌ای بی‌دلیل «تکمیل» معرفی نشده؛ و مستندات همراه همان تغییر ثبت شده‌اند. این فایل و AGENTS.md الزام فرایندی هستند، نه ادعای CI/branch protection اجباری؛ اگر اجرای خودکار این کنترل بعداً اضافه شد، سازوکار و تست آن نیز مستند شود.

## سیاست استفاده مجدد از دیتابیس تست (2026-12-15؛ مصوب کاربر)
- اجرای روزمره `python manage.py test <labels> --keepdb -v 2` روی test DB اختصاصی؛ اولین اجرا schema را می‌سازد و اجرای بعدی migrationهای اعمال‌نشده را اجرا می‌کند. این گزینه صرفاً بهینه‌سازی زمان setup/teardown است؛ نباید هیچ اثر قابل قبول بر نتیجه، assertion، fixture، isolation، rollback/flush، permission، trigger یا coverage داشته باشد. داده و sequence قبلی پیش‌شرط تست نیستند.
- Migrationها فعال بمانند؛ `TEST.MIGRATE=False`، fake، حذف guard، skip اجباری PG یا تضعیف تست ممنوع. دو runner مستقل همزمان از یک test DB محفوظ استفاده نکنند.
- پذیرش نهایی فاز/Release، نصب/rollback migration، تغییر ناسازگار branch/history، drift یا توقف غیرمنتظره DDL/cleanup: همان suite بدون `--keepdb` روی DB تست تمیز، با تأیید نام DB اختصاصی پیش از recreation. هیچ حذف portal_test/main یا volume مجاز نیست.
- اختلاف نتیجه warm/clean یا وابستگی به داده مانده blocker است؛ همان labels/settings/backend/commit را روی DB تمیز تکرار و علت را رفع کنید. انتخاب نتیجه مطلوب ممنوع. ثبت mode، SHA، محیط، تعداد pass/fail/skip و زمان؛ بدون ادعای parity تا مشاهده شواهد. [OPERATIONS](OPERATIONS.md)، [TEST_MATRIX](TEST_MATRIX.md).

## Gate A1.3a (2026-12-16)
معماری ده‌قاعده‌ای تصویب شده؛ فقط persistence/link/materialization/clone/validation/guard. پذیرش با suite جدید و regression یکسان روی keepdb و clean PostgreSQL؛ skip یا اختلاف نتیجه blocker. Migration 0016 بدون backfill، reversal فقط بدون linked row. A1.3b به نتیجه و تأیید مستقل نیاز دارد؛ A1.3c برای Forecast history و propagation، هیچ استفاده عملیاتی از linked Policy قبل از پذیرش کامل. [جزئیات](REVIEW_A1_3_ENGINE_INTEGRATION.md).

## Gate A1.3b (2026-12-19)
A1.3a به تأیید کلی کاربر عبور کرد؛ raw logs و تک‌تک شواهد مرورگر مستقل نیست. A1.3b pure coverage اکنون پیاده‌سازی شده ولی پذیرش باز است. ابتدا pure و integration، سپس Regression keepdb/clean روی PG و check/schema plan؛ [چک‌لیست A1.3b](ACCEPTANCE_A1_3B_PORTAL.md) عدم‌رگرسیون UI موجود و contract بدون UI جدید. A1.3c فقط پس از گزارش نتایج و تأیید کاربر؛ عملیات linked policy همچنان ممنوع.

## Gate A1.3c (2026-12-19)
A1.3b tests و practical به دو تأیید جداگانه کاربر رسید. A1.3c پذیرش باز؛ 53 pure PASS توسط دستیار؛ Django/PG و مرورگر باز. [چک‌لیست مرحله](ACCEPTANCE_A1_3C_PORTAL.md)؛ همان labels keepdb/clean و check/schema plan. داده linked fixture تنها در test DB، عدم publish/refresh عملیاتی. A1.4 پس از user gate و طراحی مستقل؛ pin پایدار A5.


## Portal completion Phase 1A

Baseline `99f984cbbccae203461f59c479312c59222aa973` matches the owner-verified backup `backup/pre-portal-completion-phase1-20261222-99f984cb`. Phase 1A centralized current-state GIO registration and retained independent actual Packing capacity and stage validation. On 2026-12-23 the owner accepted the phase after reporting both suites passed with keepdb and on a clean PostgreSQL test DB, T01–T09 passed, and the preview and weight issues were resolved. Manual zero and automatic reset passed per owner report. The original sales item accounting contract remains. No fresh Django or migration checks were made at closure. [Final acceptance and historical evidence](ACCEPTANCE_PORTAL_PHASE1A.md).

## Portal completion Phase 1B — verified checkpoint

The owner created the Phase 1A checkpoint. Codex rechecked `feature/workflow-scheduling-engine`, all 17 checkpoint paths, and the equality of HEAD and `backup/pre-portal-completion-phase1b-20261223-aeb74313` at `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`. The earlier read-only checkpoint blocker is historical. Phase 1B changes stay in the local worktree until explicit authorization to commit. Run the existing Phase 1A suites and the new writer, migration and PostgreSQL race tests on the dedicated database. Owner portal acceptance is separate. [Implementation and acceptance](ACCEPTANCE_PORTAL_PHASE1B.md).

### PH1B-UX-01

روی worktree دارای ۱B و FIX-01، مدارک مبنا و گام بعد در [ACTIVE_TASK](ACTIVE_TASK.md) ثبت می‌شوند. هیچ تغییر مدل یا migration تازه‌ای برای یکپارچگی لازم نیست. هنگام افزودن فرمان Save، ترتیب والد Packing، proposalهای متعلق به همان والد با PK صعودی و سپس مجموعهٔ کامل Orderها با PK صعودی رعایت شود. ویرایشگر و draft معتبر لازم‌اند. قرارداد خواندن DataTable قدیمی، مسیرهای تکی و parser عملیاتی حفظ می‌شوند. گیت آزمون شامل suite فاز ۱B، رقابت‌ها و migration، focused و regression فاز ۱A و همهٔ `test_quick_packing_*` است. اجرای مرورگر روی قیدهای U01–U06 و نتیجهٔ مستقل مالک ثبت می‌شود. [دستورهای آزمون و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md)

### PH1B-UX-02-FIX-01

هنگام حذف یا جابه‌جایی ستون‌های Quick Packing باید شکل پاسخ JSON واقعی آزمون شود. حالت unified شناسه و metadata را مستقل از schema ستون‌ها می‌فرستد. تست از پاسخ HTTP و رندر مرورگر استفاده می‌کند و دو حالت DB گیت پذیرش مستقل دارند. [فرمان‌ها و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02-fix-01)

### PH1B-UX-03 — توقف پیش از پیاده‌سازی

PASSهای U01–U10 طبق گزارش مالک به PH1B-UX-02-FIX-01 تعلق دارند. UX-03 به علت اختلاف دامنهٔ شناسهٔ هدف و کامنت در بررسی معماری متوقف است. تصمیم مالک دربارهٔ ذخیره‌سازی مستقل پیش‌نیاز ادامهٔ این increment است. ثبت این نتیجه هیچ تغییری در کد یا schema ندارد. [طرح](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-03) · [وضعیت آزمون‌ها](TEST_MATRIX.md)

#### ادامهٔ مصوب UX-03

پیشنهاد موجود از ابتدا قابل ویرایش است. معادل عددی با note بدون تغییر فرمان edit و revision جدید ایجاد نمی‌کند. شرط نسخه پیش از no-op سرویس بررسی می‌شود. کنترل عددیِ دارای name و قیود native تنها منبع محاسبه و POST می‌ماند. کنترل نمایشی بدون name، انتخاب/نشانگر و جداکننده را مدیریت می‌کند و مانع ثبت ورودی نامعتبر می‌شود. عدد در هنگام Save گرد یا clamp نمی‌شود. آزمون 0150 و آزمون قدیمی rollback 0149 همهٔ leafها را در پایان بازمی‌گردانند.

## PH1B-UX-04 — اجرای آزمون توسط مالک

از این مرحله به بعد و تا مجوز جداگانه، سرپرست تحلیل، طرح آزمون و بازبینی را انجام می‌دهد. Codex کد، آزمون و مستندات را آماده و ایستا بازبینی می‌کند. مالک تمام آزمون‌های خودکار، بررسی محیط، migration و پذیرش عملی را اجرا می‌کند. دستورات اجرایی در بخش‌های قبلی، سابقهٔ گیت‌اند. این تغییر مسئول اجرا، الزامات پوشش، clean DB، رگرسیون، جداسازی، مجوز و تأیید مستقل مالک را تغییر نمی‌دهد.

گزارش هر increment شامل فایل، دلیل، تست، فرمان، پیش‌نیاز، نتیجهٔ مورد انتظار، وضعیت واقعی و چک‌لیست عملی است. آزمون اجرا‌نشده با **NOT RUN — OWNER EXECUTION REQUIRED** ثبت می‌شود. بدون دستور جداگانه هیچ اجرای Django، Node، مرورگر، benchmark، migration، seed یا provisioning توسط Codex انجام نمی‌شود. گزارش نتایج به‌تنهایی مجوز ادامه نیست. [گیت UX-04](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04)

الزام انتشار پرتال، سازگاری با image فعلی و بدون build است. افزودن dependency، ابزار ساخت static، تغییر Dockerfile، requirements، کانتینر، بستهٔ سیستم، volume یا تنظیمات production در این مرحله مجاز نیست. مالک پیش از انتشار باید mount و نسخه‌های نصب‌شده و مسیرهای واقعی static و media را تأیید کند. آزمون فایل فقط با media موقت و دادهٔ مصنوعی انجام می‌شود.

## PH1B-UX-05

مالک نتیجهٔ UX-04-FIX-01 و U17–U20 را PASS گزارش کرد. برای UX-05 کنترل دسترسی گروهی باید با مجوز نمونهٔ تک‌سند مطابقت داشته باشد. تست‌ها شامل صاحب فعلی، تغییر مسئول، مدیر، گروه‌های مشاهده و scope MAC هستند. تنها اطلاعات نمایشی مجاز در قرارداد D2 منتشر می‌شود. مالک U21 و U22، نخستین گروه keepdb و Node را در UX-05 تأیید کرد. این وضعیت سابقهٔ UX-05 است. [گیت نهایی و نتیجهٔ مالک](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) · [نقطهٔ ادامه](ACTIVE_TASK.md#ph1b-closeout-01)
