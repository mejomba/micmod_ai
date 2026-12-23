# روند اجباری توسعه و نگهداری

[مرجع اصلی](README.md) | [معماری](ARCHITECTURE.md) | [ماتریس آزمون](TEST_MATRIX.md) | [دفتر تغییرات](ROADMAP.md)

## Definition of Done — برای هر مرحله و هر نوع توسعه

**تغییر کد بدون اصلاح مستندات مرتبط کامل نیست.** این قاعده شامل توسعه قابلیت، رفع خطا، تغییر تست، بهبود ظاهر/کارایی، تغییر پیکربندی، دسترسی، Migration، Seed و رفتار عملیاتی است. این الزام برای هر پروژه/ماژول در همین مخزن طبق AGENTS.md برقرار است. ثبت در چت، توضیح کامیت به‌تنهایی یا وعده اصلاح بعدی جایگزین سند دائمی نیست.

1. محدوده و پذیرش: کار خواسته‌شده، وضعیت فعلی، قابلیت‌های موجود که باید حفظ شوند، تست‌های مرتبط، محدودیت‌ها و تصمیماتی را که هنوز تأیید نشده‌اند مشخص کنید. کار بعدی را بدون عبور از Gate شروع نکنید.
2. مبنا: حساب GitHub موردنظر `mejomba`، مخزن `mejomba/micmod_ai`، HEAD واقعی `feature/workflow-scheduling-engine` و آخرین نسخه تأییدشده را بررسی کنید. اگر مبنا متفاوت یا نامعلوم است، تغییر ندهید تا اختلاف روشن شود. از SHA واقعی برنچ `backup/pre-<phase>-<YYYYMMDD>-<shortsha>` بسازید و برابری آن را مستقل بررسی کنید.
3. مطالعه کد: مسیرهای مرتبط، تست‌ها، مدل/مدیریت دسترسی، schema و مستندات موجود را بخوانید. از کد واقعی به‌عنوان مرجع نهایی استفاده کنید؛ یک گفتگوی قدیمی یا مستند تاریخی کافی نیست.
4. طراحی: استفاده مجدد از سرویس‌های قبلی، allowlist، کنترل object scope، SQL/batch و عدم ایجاد side effect در گزارش. تغییر قراردادهای عملیاتی یا تصمیم کسب‌وکار خارج از دامنه را به‌عنوان مسئله مشخص مطرح کنید.
5. پیاده‌سازی: فقط برنچ توسعه؛ تغییرهای محدود، قابل بازگشت، بدون دستکاری unrelated. در صورت امکان چند فایل مرتبط را در یک commit منسجم (atomic) ثبت کنید. تست‌ها را برای مسیر مثبت، منفی، عدم دسترسی، خطا، مرز، تکرار، داده ناقص و Regression بنویسید. داده fixture ساختگی و بدون اطلاعات واقعی مشتریان باشد.
6. بررسی: دستورات متناسب با [TEST_MATRIX.md](TEST_MATRIX.md)، check، makemigrations --check --dry-run و در صورت تغییر schema، migrate --plan و تست migration روی دیتابیس آزمایشی. PostgreSQL برای trigger/concurrency ضروری است؛ SQLite جایگزین اثبات این رفتار نیست. تست UI در مرورگر واقعی و کارایی روی دیتای نماینده محیط عملیاتی جداگانه ثبت شوند.
7. مستندسازی همان مرحله: قبل از commit/PR، جدول وضعیت/مبنای README، بخش معماری و محدودیت در صورت تغییر، دستور/انتظار تست و Regression، دفتر ROADMAP، و فایل تخصصی مرتبط را به‌روز کنید. در تغییر عملیاتی OPERATIONS را نیز اصلاح کنید. در ماژول‌های مستقل، سند همان ماژول و فهرست راهنمای آن را به‌روز کنید. تصمیم جدید، ناسازگاری، حذف رفتار، قابلیت برنامه‌ریزی‌شده ولی انجام‌نشده و Migration لازم را صریح بنویسید. اگر سندی نیازمند تغییر محتوایی نیست، در log بنویسید بررسی شد و قرارداد آن تغییری نکرد؛ از تغییر صوری متن اجتناب کنید.
8. بازبینی: diff واقعی نسبت به مبنا، scope، Migration ناخواسته، query/write/permission، قرارداد UI/Excel و diff مستندات را بررسی کنید. commit message روشن. پس از push، HEAD جدید را مستقل با SHA و فهرست فایل‌ها تطبیق دهید؛ force push ممنوع در این روند.
9. گزارش و Gate: نتیجه اجرای واقعی تست‌ها یا عدم امکان اجرا، فرمان دقیق دریافت و تست محلی، SHA، Backup، فایل‌های تغییرکرده، محدودیت‌ها و اقدام بعدی را ثبت کنید. اگر تست را کاربر اجرا کرده، آن را «تأیید کاربر» بنویسید، نه «اجرای دستیار». خطای تست را ابتدا رفع کنید. وضعیت مرحله بعد را بدون تأیید تست و پذیرش لازم به completed تغییر ندهید.
10. انتشار: فاز 14 و Release Gate جدا هستند؛ Merge به mejomba_dev پس از تأیید نهایی صریح و بررسی diff/conflict/migration. تغییر main، انتشار production، backfill واقعی یا ثبت Sepidar در این روند مجاز نیست.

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

## Portal completion Phase 1B — Architecture gate

The owner approved the independent `PackingProposal` model and D1–D6 on 2026-12-23. See the [approved Phase 1B design and business decisions](DESIGN_PORTAL_PHASE1B.md). Before implementation, create the owner-authorized local Phase 1A checkpoint commit with the approved design, and verify a local backup branch at the same actual SHA. No push or active-branch switch is authorized; exclude environment files, Docker changes, SQL backups and unrelated scripts. Codex reported read-only `.git/index.lock` before staging, so the checkpoint is still blocked and no implementation or migration has started. The implementation must test the writer and transition paths identified by the audit using isolated PostgreSQL, including concurrency, and obtain separate owner portal acceptance. Policy activation, external integrations and Phase 1B commits remain separately gated.
