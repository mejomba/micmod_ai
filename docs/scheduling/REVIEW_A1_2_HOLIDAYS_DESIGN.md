# A1.2 — طراحی تفصیلی تعطیلات، استثناها و پوشش تقویم مرکزی

تاریخ: 2026-12-14؛ برنچ feature/workflow-scheduling-engine.
مبنا 60e0b52d80bc4bfb0f0a734c32930a40e09df91a؛ حساب mejomba و HEAD و backup/pre-a1-2-design-20261214-60e0b52d مستقلاً تأیید شد.
وضعیت: **A1.1 user-confirmed; A1.2 proposed rules awaiting approval; not implemented**.
کاربر اعلام کرد «تست ها و مایگریشن ها مطابق انتظار بودند» و درخواست مرحله بعد کرد. پذیرش A1.1 بر مبنای گزارش کاربر است؛ log خام، تعداد pass/fail/skip و شواهد مستقل هر فرمان دریافت نشده‌اند. این سند مدعی اجرای دوباره تست یا پذیرش production نیست.
مرجع مصوبات A1 و ارتقای انتخابی سفارش‌ها: [REVIEW_A1_CALENDAR_DESIGN.md](REVIEW_A1_CALENDAR_DESIGN.md). Gate مستقل قواعد هر زیرمرحله قبل از کدنویسی و تأیید نتیجه پس از تست برقرار است.

## ۱. وضع موجود و محدوده
- calendar_models.py و calendars.py در مبنای فوق: CalendarDefinition و CalendarVersion دارای high-water mark، holiday_mode=official/none، Draft/Published، FK audit PROTECT، full_clean، services، قفل Definition سپس Version. 0014 دو جدول و دو guard مرکزی دارد. clone فقط تنظیمات ساختاری را کپی می‌کند؛ publish فقط ساختار را اعتبارسنجی می‌کند؛ هیچ تعطیلات، پوشش، provenance و استثنای مرکزی هنوز وجود ندارد.
- A1.2: schema جدید، service import/preview/override/resolve، توسعه clone و publish مرکزی، حفاظت DB، provisioning صریح چهار تقویم اولیه، tests/docs. موتور engine، WorkflowCalendar/Exception وابسته به Policy، Policy seed/publish، Forecast، سفارش، queue، worker، UI، Sepidar، 14B/14C، release و merge خارج scope هستند. A1.3 اتصال به موتور و A1.4 UI؛ A1.5 پذیرش یکپارچه. ارتقای انتخابی سفارش‌ها در A1.3/A5 باقی است.
- هیچ Migration قدیمی تغییر نکند؛ شماره پیشنهادی بعدی 0015 پس از تأیید HEAD. هیچ data migration خودکار یا اجرای provisioning روی DB واقعی بدون تأیید.

## ۲. تقویم‌های اولیه (پیشنهاد برای تأیید)
| code | timezone | working weekdays (Python Monday=0) | holiday_mode |
|---|---|---|---|
| iran_working | Asia/Tehran | شنبه تا چهارشنبه [0,1,2,5,6] | official |
| china_working | Asia/Shanghai | دوشنبه تا جمعه [0,1,2,3,4] | official |
| customs_working | Asia/Tehran | شنبه تا چهارشنبه [0,1,2,5,6] فقط پیش‌فرض پیشنهادی، نیازمند تأیید کسب‌وکار | official مستقل |
| continuous | Asia/Tehran | همه روزها [0,1,2,3,4,5,6] | none |

- نام/هفته/تقویم‌های دیگر قابل توسعه. گمرک الزاماً برابر برنامه ایران نیست و تعطیلات آن نباید بی‌دلیل از ایران کپی شود؛ در صورت تصویب منبع مشترک، مجموعه داده با provenance مستقل import شود.
- فرمان مدیریتی provisioning صریح، permission-checked، transactional و idempotent؛ preview پیش‌فرض بدون write، apply صریح؛ ایجاد Definition و Draft اولیه فقط در صورت نبود، عدم overwrite حتی در اجرای دوم و گزارش اختلاف؛ هیچ auto-publish. تعارض code/settings با داده موجود صریح گزارش شود. این فرمان پس از پیاده‌سازی روی محیط آزمایشی و با تأیید کاربر اجرا شود.
- تعطیلات پیش‌فرض به شکل فایل محلیِ مستند و تأییدشده برای بازه انتخابی قابل ورود باشد. اولویت منبع رسمی منتشرشده تقویم ایران، اعلامیه رسمی چین شامل روزهای جبرانی، و منبع عملیاتی معتبر گمرک است. هیچ فایل واقعی، تاریخ رسمی یا افق پوشش سال‌های خاص در این طراحی تأیید نشده است. هنگام پیاده‌سازی در صورت وجود منبع معتبر، dataset پیش‌فرض همراه metadata و شواهد تهیه شود؛ در غیر این صورت Draft با پوشش نامعلوم و import قابل اجرا تحویل داده شود، نه تعطیلات ساختگی یا ادعای پوشش قطعی. اتصال اینترنتی از مسیر محاسبه ممنوع.

## ۳. مدل داده پیشنهادی
سه مدل مفهومی جدید، وابسته به CalendarVersion، با نام/قیود نهایی در implementation:
- CalendarImportBatch: نسخه، منبع/شناسه یا مرجع انتشار، بازه شروع/پایان شامل دو سر به تاریخ محلی میلادی، completeness صریح (complete/partial)، digest محتوای canonical، timestamp و actor import، تعداد رکورد، وضعیت active/superseded و دلیل replacement. بازه پوشش از ادعای مستند completeness، نه min/max تاریخ تعطیلات، حاصل می‌شود. در یک نسخه بازه‌های batch فعال هم‌پوشان نباشند؛ چند بازه ناپیوسته مجاز، gap پوشش نامعلوم. batch خالی با completeness و منبع معتبر می‌تواند بازه بدون تعطیلی را ثبت کند؛ فایل خالی به‌خودی‌خود پوشش نیست.
- CalendarHoliday: FK batch (و تعلق به نسخه از batch)، date، is_working_day، عنوان/توضیح؛ unique batch/date، تاریخ داخل بازه، داده رسمی تعطیل یا روز جبرانی. نسخه و provenance از batch؛ فقط batch فعال در resolve. جایگزینی batch در Draft باعث حفظ رکوردهای batch superseded برای مشاهده سابقه تا زمان حذف مجاز Draft می‌شود، نه شمارش دوگانه.
- CalendarOverride: FK نسخه، date، is_working_day، علت غیرخالی، actor و زمان ثبت/آخرین اصلاح؛ unique version/date. تغییر/حذف فقط Draft؛ حذف به لایه پایین‌تر برمی‌گردد. audit تغییرات Draft در این مرحله current metadata است، نه ادعای ledger کامل هر edit؛ تاریخچه نسخه‌های منتشرشده کامل و immutable است.
- FK/audit با حفاظت مشابه A1.1 و امکان حذف Draft با childهای خودش در transaction، اما حذف نسخه منتشرشده یا انتقال child به نسخه دیگر ممنوع؛ در طراحی FK و ترتیب حذف، عدم orphan و حفظ provenance بررسی شود. داده provenance نسخه جدید باید مستقل از حذف مجاز Draft مبدأ قابل خواندن باشد.

## ۴. ورود گروهی و تصحیح
- CSV UTF-8 (پذیرش BOM) و JSON با schema صریح: date=YYYY-MM-DD میلادی، is_working_day boolean با parser strict، description. metadata صریح source/reference، بازه و complete/partial جدا از ردیف‌ها. تاریخ شمسی در UI A1.4 تبدیل شود؛ importer حدس نزند. محدودیت پیشنهادی 1 MiB فایل، 5000 ردیف و بازه حداکثر 10 سال؛ reject فایل معیوب، تاریخ خارج بازه، duplicate حتی متضاد، boolean/ستون ناشناخته و ورودی بیش از حد. هیچ HTTP fetch خودکار.
- preview خواندنی: تعداد، ردیف‌های جدید/تغییریافته/حذف‌شده، تعارض‌ها، gapها و digest/token ورودی و وضعیت Draft؛ apply صریح با قفل و اعتبارسنجی دوباره، اگر Draft از preview تغییر کرده reject و preview جدید. تمام batch اتمیک؛ خطا هیچ write ناقص نگذارد. تکرار همان داده/metadata فعال no-op؛ تعارض بازه رد مگر جایگزینی صریح همان بازه با preview/دلیل؛ supersede batch قدیمی و فعال‌سازی batch جدید با حفظ provenance. هم‌پوشانی جزئی reject (تغییر مرز با تصمیم بعدی/ایجاد بازه‌های غیرهم‌پوشان). تغییر تقویم رسمی از مسیر import، استثنای سازمانی از override؛ هیچ overwrite خاموش.
- none تقویم وابسته به dataset رسمی نیست؛ import رسمی برای آن رد شود، override مجاز. تغییر mode/timezone پس از داشتن dataset/override نیازمند کنترل صریح و اعتبارسنجی دوباره؛ پیشنهاد جلوگیری از تغییر mode/timezone در Draft دارای داده فعال و ساخت نسخه مناسب یا حذف/جایگزینی صریح داده‌ها قبل از تغییر.

## ۵. قرارداد resolve و پوشش
برای تاریخ محلی CalendarVersion: manual override > official active event (تعطیل یا جبرانی) > working_weekdays. خروجی ساختاری پیشنهادی: date، is_working_day، source_kind، calendar code/version ID، timezone، description، provenance/source/batch در صورت وجود، coverage_status و warning. وضعیت روز با پوشش یکی نیست: override و رخداد رسمی معلوم معتبرند، اما پوشش ناقص بازه مستقل گزارش شود. شنبه تعطیل چین می‌تواند با official compensatory work کاری شود؛ override دستی همچنان اولویت بالاتر دارد. دو تقویم مستقل حتی در یک تاریخ می‌توانند نتیجه مختلف داشته باشند.
- official: فقط تاریخ داخل بازه complete فعال پوشش قطعی دارد؛ بازه partial یا gap/outside فاقد پوشش کامل است. وضعیت روزهای نامعلوم با هفته کاری/شواهد معلوم محاسبه و warning برگردد. A1.3 این هشدارها را به Forecast provisional وصل می‌کند؛ A1.2 resolver مستقل است، نه تغییر موتور فعلی.
- none: نیازمند پوشش تعطیلات نیست؛ هفته کاری + override، coverage not_required. continuous پیش‌فرض 7 روز؛ استثنای دستی همچنان ممکن است.
- پیشنهاد Publish جدید: برای official دست‌کم یک بازه کامل معتبر لازم است؛ خارج آن همچنان provisional، بازه partial می‌تواند کنار بازه کامل ثبت شود. اگر هیچ بازه کامل ندارد Draft باقی بماند. نسخه published قدیمی A1.1 بدون dataset تغییر یا حذف نشود؛ به‌عنوان structural-only/legacy با پوشش نامعلوم شناسایی و قبل از استفاده عملیاتی در A1.3 نسخه جدید آماده شود. هیچ migration اصلاحی روی تاریخچه.
- clone همه batchهای فعال، metadata منبع و actor/time اصلی، پوشش و holiday/override فعلی را به Draft مستقل منتقل کند؛ created_by/created_at نسخه جدید مربوط به clone است و provenance قدیمی جعل نشود. batchهای superseded نسخه مبدأ در همان نسخه باقی بمانند؛ کپی آن‌ها برای محاسبه لازم نیست. هنگام clone از legacy، داده نامعلوم را کامل فرض نکنید.

## ۶. دسترسی، تراکنش و guard
- مجوز مستقل پیشنهادی workflow.import_calendar_holidays و workflow.manage_calendar_overrides علاوه بر change_calendarversion و مجوز publish موجود؛ view/preview با مجوز مناسب، هیچ grant خودکار به گروه‌های فعلی. actor فعال و authenticated، fail closed. clone حق add نسخه را حفظ می‌کند؛ کپی داده‌ها جزئی از clone مجاز است.
- همه writeها Definition سپس Version را lock و وضعیت Draft را دوباره بررسی کنند. constraints یکتایی و integrity، guardهای جدید روی childهای batch/holiday/override برای INSERT/UPDATE/DELETE و reparenting؛ lock parent Version در DB برای رقابت با publish، عدم دور زدن با bulk/raw SQL عادی. در صورت race rollback یا serialize، هرگز تغییر منتشرشده؛ 0013 و 0014 دست‌نخورده، guard جدید در migration مستقل. publish کل داده فعال را در قفل validate کند؛ محدودیت DB privileged مشابه قبل.
- هیچ network، queue، policy/forecast write، UI یا deployment در A1.2. این سند پیشنهاد فنی است؛ کد یا schema جدید نوشته نشده و هیچ داده رسمی import نشده است.

## ۷. معیار پذیرش بعد از تصویب
- چهار Definition/Draft با defaults مصوب، preview بدون write، provisioning دوباره بدون overwrite/نسخه تکراری، تعارض تنظیمات و مجوز ناکافی؛ تعداد واقعی پس از اجرا گزارش شود.
- precedence برای weekday/official holiday/compensatory work/override در هر ترکیب، حذف override، چند تقویم مستقل، none، تاریخ کبیسه/مرز سال، partial/gap/complete/empty verified و outside coverage.
- CSV/JSON معتبر و ناسالم، duplicate/overlap/invalid date/strict boolean/out-of-range/size limit، idempotent replay، explicit replace و حفظ provenance، stale preview، atomic rollback و permissions؛ هیچ publish رسمی بدون پوشش کامل مصوب.
- clone مستقل با metadata واقعی، انتشار و حفاظت همه childها از ORM/bulk/raw SQL، تغییر mode/timezone ناسازگار، حذف draft/حفظ published، رقابت import/override/clone/publish، migration guard roundtrip و regression A1.1/0013. تست‌های A1.1 با fixture معتبر مطابق قرارداد publish تکمیل شوند بدون تضعیف assertهای protection/permission/concurrency؛ تغییر انتظارِ structural publish صریح مستند شود.
- check، makemigrations --check --dry-run، migrate --plan و PostgreSQL واقعی محیط ایزوله، عدم skip تست‌های PG، ثبت تعداد واقعی و نتیجه کاربر. No writes به Order/Policy/Forecast/queue/Sepidar. تست و Migration A1.2 هنوز نوشته یا اجرا نشده‌اند.
- Gate: تأیید قواعد دقیق فوق (خصوصاً هفته کاری گمرک، پوشش اولیه و publish) سپس implementation، تست، نتیجه و تأیید کاربر؛ نه ورود مستقیم به A1.3.
