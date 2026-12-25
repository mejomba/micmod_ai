# Quick Packing scheduling (Phase 11B)

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

- The existing picker remains the only way to select orders. Planning is a separate GET-only fragment on editable draft/create pages, with order/forecast permissions and existing Packing creation permission.
- Real quantities are calculated from active GIO and Packing children and active parents. Selection is capped by the legacy validator quantities, and anomalies (packed > GIO, GIO > required, packed > required) block new selection. Existing row edits keep existing rules. Scope follows the Phase 11A order access/MAC rules.
- Future quantity = remaining unpacked quantity minus currently selectable quantity. Fully packed orders are hidden except discrepancies. For partial capacity, use the stored full-readiness date for distance and filters; otherwise use first readiness, falling back to full readiness. Fully ready rows are dated today. Unknown dates stay visible without date filtering.
- Forecasts never grant selection. Earlier ready-now observations cannot serve as a future forecast after a return or allocation change. GIO stage entry is a different milestone. The display uses current stored revisions, not a recalculation.
- Weight is kg, using the final item's same weight source as the existing picker; calculated weight is for unpacked quantity. Missing weight is not zero.
- No migrations, seed, queue processing, backfill or external calls needed. Date input remains Gregorian; displayed dates follow portal language. Counts overlap. Tests: python manage.py test order.test_packing_planning -v 2.
- Layout: planning is a full-width sibling after the existing flex split, within the details tab wrapper; Overview hides both. The DataTable integration test initializes the real endpoint before requesting rows, and forecast-delay fixtures preserve append-only history.


## Phase 1A operational gate

Early GIO registration does not make an order selectable for actual Packing. Actual selection/increased quantity still requires payment/PACKING/GIO state, active GIO capacity and access; legacy row writes enforce the same conditions. Existing allocations are not automatically removed by workflow return. Proposed draft rows without actual readiness are a subsequent phase, not part of Phase 1A.

## فاز ۱B — انتخاب و ذخیرهٔ یکپارچه در Quick Packing

[پذیرش U01–U22 و وضعیت بستن فاز](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) مرجع جاری است. مراحل UX زیر سابقهٔ تغییر رفتارند. برای کار روزمره از [راهنمای یکپارچه](#ph1b-closeout-01) استفاده کنید.

PH1B-UX-01 پنل و جست‌وجوی جداگانهٔ پیشنهادی پیشین را جایگزین می‌کند. DataTable فعلی در حالت `mode=unified` از دامنهٔ سفارش و سند استفاده می‌کند. Add برای ظرفیت واقعی به ردیف واقعی و در حالت فقط پیشنهاد به پیشنهاد منتهی می‌شود. در هم‌پوشانی دکمهٔ پیشنهاد صریح در همان ردیف جدول است. در حالت معمول API، انتخابگر قبلی حقیقی سازگار است. سقف واقعی از GIO فعال و ماندهٔ سفارش می‌آید. سقف پیشنهاد، ماندهٔ سفارش به همراه محدودیت اعشار و مقدار D4 است.

در Selected Items پس از ردیف‌های واقعی، ابتدا پیشنهادهای باز و سپس سوابق بسته می‌آیند. ردیف واقعیِ تأییدشده نشان وضعیت دارد و نتیجهٔ حذف‌شده در تاریخچه دیده می‌شود. ثبت پکینگ، فرم واقعی و آرایهٔ `proposal_commands` را در یک تراکنش با قفل Packing → Proposal (PK) → Order (PK) ذخیره می‌کند. تأیید و رد از همان Save اجرا می‌شوند و مقدار ویرایش‌شده می‌تواند هم‌زمان تأیید شود. مدل مستقل، محدودیت ظرفیت، نگهبان خروج و حذف، Excel، رسید و Sepidar به قراردادهای عملیاتی خود متکی‌اند.

[پذیرش، نمونهٔ مصنوعی و دستورات اجرای آزمون](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md)

## PH1B-UX-02 — نمایش و خوانایی

- ردیف واقعی تأییدشده همان ردیف اصلی است؛ pending و تاریخچه تأیید بدون ردیف فعال در جریان قبلی‌اند. فقط `cancelled` در آکاردیون بستهٔ انتهایی با تعداد پیشنهاد و مجموع مقادیر تاریخی رد نمایش داده می‌شود. مجموع تاریخی ممکن است شامل چند پیشنهاد برای یک Order باشد و ظرفیت/جمع Packing نیست.
- جزئیات بازشوندهٔ ثبت و تصمیم نام ثبت‌کننده و زمان ایجاد و در صورت خاتمه نام تأیید/ردکننده و زمان تصمیم را از فیلدهای موجود نشان می‌دهد. تاریخ از تنظیم مشترک شمسی/میلادی با زمان تهران پیروی می‌کند. خواندن در scope قبلی و با join کاربران/پروفایل انجام می‌شود.
- تعداد کل سفارش از `effective_quantity` (اولویت MAC، بازرگانی، اولیه) مستقل از مانده و ظرفیت واقعی در ردیف پیشنهاد تازه و ذخیره‌شده نشان داده می‌شود.
- در unified، هفت ستون d-none حذف شدند؛ اطلاعات ضروری برند/وزن/ارز/قیمت/شناسه از JSON همان ردیف DataTable خوانده می‌شوند؛ مجوز قیمت و قرارداد non-unified ثابت است. جست‌وجو، فیلتر، مرتب‌سازی و صفحه‌بندی برقرارند.
- اعداد در حالت نمایش و ورودیِ خارج از focus با جداکننده هزارگان و حذف صفرهای اعشاری غیرلازم خوانا می‌شوند. هنگام ورود مستقیم به فیلد، مقدار خام و اعتبارسنجی native، precision، min/max/step و payload حفظ می‌شود. اندازه‌های چندبعدی، شناسه و شماره سفارش قالب عددی عمومی ندارند. هیچ migration/seed/worker/API بیرونی لازم نیست. [گیت و پذیرش UX-02](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02).

### PH1B-UX-02-FIX-01

JSON انتخابگر unified کلید رشته‌ای `pk` را مستقل از ستون و در کنار `DT_RowId` دارد. Render جدول ستون metadata ندارد. تعداد کل مؤثر، سقف GIO و ظرفیت زنده جدا هستند. ورودی‌ها فیلد قابل ویرایش بومی و مقدار خام واحد دارند و فرمت فقط به نمایش blur/read-only مربوط است. [آزمون و چک‌لیست](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02-fix-01)

### PH1B-UX-03

ویرایش مستقیم پیشنهاد و قالب‌بندی عدد هنگام تایپ درخواست شده‌اند. کامنت‌های مجزای سند، ردیف واقعی و پیشنهاد نیز در دامنهٔ این مرحله‌اند. بررسی پیش از پیاده‌سازی اختلاف دامنهٔ `Comments.object_id` و کلیدهای ۶۴ بیتی Packing را ثبت کرد. رفتار قابل پذیرش در پرتال در این checkpoint همان نسخهٔ FIX-01 با U01–U10 پذیرفته‌شده توسط مالک است. [وضعیت مرحله و تصمیم تاریخی](../docs/scheduling/ACTIVE_TASK.md#ph1b-ux-03)

#### ادامهٔ مصوب UX-03

پیشنهاد pending در scope ویرایشگر مستقیم قابل ویرایش است و تصمیم‌ها با Save موجود ارسال می‌شوند. ورودی نمایشی عددی جداکننده را هنگام تایپ درج می‌کند و کنترل native دارای نام، payload و اعتبارسنجی را حفظ می‌کند. کامنت‌های سند، ردیف واقعی و پیشنهاد سه هدف مستقل و در مودال on demand هستند. ثبت کامنت Save عملیاتی را اجرا نمی‌کند. پیشنهاد تأییدشده کامنت‌های خودش را حفظ می‌کند؛ آیکن آن از کامنت‌های تخصیص واقعی جدا است. مدل global و دادهٔ قدیمی کامنت تغییر نکرده‌اند. [راهنمای پذیرش](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md)

### PH1B-UX-04

در ردیف پیشنهاد، کل مؤثر، ماندهٔ سفارش پس از تخصیص‌های واقعی فعال و ظرفیت واقعی در کنار مرحله و جدا از ورودی پیشنهاد دیده می‌شوند. همان `remaining_quantity_in_order` از جدول به ردیف منتقل و در بازخوانی از `remaining_packing` گروهی تازه می‌شود. تأیید و رد یک گروه و کامنت در انتهای منطقی است. حباب واقعی primary و حباب دوخطی پیشنهاد warning است. شمارش، دسترسی و تاریخچه مستقل‌اند.

در مودال سه هدف، متن ساده الزامی است. انتخاب تجمعی تا ۵ فایل، ۵ MiB برای هر فایل و ۱۰ MiB مجموع با یک ارسال ثبت می‌شود. هر پیوست متعلق به `PackingComment` است و در تأیید/رد به تخصیص منتقل نمی‌شود. سقف شناسهٔ کامنت برای پیوست ۲٬۱۴۷٬۴۸۳٬۶۴۷ است. مالک دریافت مستقیم URL رسانه را پذیرفت. [طرح و محدودیت‌ها](../docs/scheduling/DESIGN_PORTAL_PHASE1B.md#ph1b-ux-04) · [گیت مالک و چک‌لیست](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04)

#### PH1B-UX-04-FIX-01

نام پیوست پیش از عادی‌سازی Django کنترل می‌شود. کنترل‌های جهت رد و نیم‌فاصلهٔ فارسی حفظ می‌شود. حذف عمومی پیوست از POST یا DELETE پاسخ ۴۰۴ می‌دهد. دریافت مستقیم رسانه همچنان طبق تصمیم مالک است. [گزارش و آزمون مالک](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04-fix-01)

### PH1B-UX-05

ردیف پیشنهادی تازه یا pending مقدار مجموع سایر پیشنهادهای pending همان Order را در پکینگ‌های قابل مشاهده و فهرست شماره و مقدار هر سند نشان می‌دهد. شناسهٔ سند فقط جایگزین شمارهٔ خالی است. این مقدار صرفاً اطلاع‌رسانی بوده و از ظرفیت و مانده مستقل است. شمارهٔ سفارش، SKU و پارت در یک ردیف با wrap طبیعی قرار دارند. [گیت و پذیرش مالک](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-05)

## PH1B-CLOSEOUT-01

۱. در `/order/quick_packing/` یا سند موجود، در Packing details از جدول Orders استفاده کنید. Add برای ردیف واقعی به ظرفیت و مرحلهٔ مجاز نیاز دارد. Propose برای پیشنهاد در پیش‌نویس است. در حالت صرفاً پیشنهادی Add پیشنهاد می‌سازد. در Selected Items ردیف‌های واقعی، سپس پیشنهادهای باز و سوابق را ببینید.

۲. شمارهٔ سفارش، SKU و پارت در یک ردیف با شکست طبیعی در عرض کم نمایش داده می‌شوند. کل مؤثر سفارش، مانده پس از تخصیص واقعی و ظرفیت قابل استفاده سه مقدار مستقل‌اند. عنوان مجموع سایر پیشنهادهای در انتظار را با کلیک یا Enter باز کنید. شمارهٔ پکینگ و مقدار هر سند قابل مشاهده برای همان سفارش نشان داده می‌شود. در نبود شماره، شناسهٔ سند نمایش داده می‌شود. این جمع ظرفیت را رزرو نمی‌کند.

۳. مقدار و یادداشت پیشنهاد باز را مستقیم تغییر دهید. جداکنندهٔ هزارگان هنگام تایپ نمایش داده می‌شود و مقدار خام با حداکثر چهار رقم اعشار حفظ می‌شود. تأیید، رد یا Undo را انتخاب کنید. Save Packing تغییرهای عملیاتی و تصمیم‌ها را با هم ثبت می‌کند. در تعارض نسخه یا ظرفیت، ثبت برگشت می‌خورد. پس از بازخوانی، تأیید روی ردیف واقعی و رد در آکاردیون تاریخچه دیده می‌شود. جزئیات نام عامل و زمان ثبت و تصمیم را نشان می‌دهند.

۴. آیکن کامنت هر هدف تاریخچهٔ مستقل دارد. متن الزامی است. تا پنج فایل، هرکدام تا ۵ MiB و مجموع ۱۰ MiB را با همان کامنت ارسال کنید. شناسهٔ کامنت بزرگ‌تر از ۲٬۱۴۷٬۴۸۳٬۶۴۷ فقط متن می‌پذیرد. لینک رسانه مستقیم است و دارندهٔ آن ممکن است بدون دسترسی پرتال فایل را دریافت کند. ثبت کامنت Save Packing را اجرا نمی‌کند.

## PH1C-RELEASE-01

ستون «آمادگی پکینگ» در جدول unified برای کاربر فعال دارای `order.view_order` و `workflow.view_workflowforecast` در کنار مجوزهای قبلی سند و سفارش نمایش دارد. مبنای «اکنون قابل استفاده» ظرفیت زنده است. اولین بخش و کل مانده از دو milestone مستقل با event=entry خوانده می‌شوند. در مسیر داخلی، ورود به مرحله برای مقدار GIO موجود و خروج از مرحله برای مقدار ثبت‌نشده فقط برآورد مشروط است. تاریخ اولین بخش به مقدار مشخص یا کل تعمیم داده نمی‌شود. در آمادگی جزئی مرتب‌سازی با کل مانده، در نبود ظرفیت با اولین بخش و در آمادگی کامل با امروز است. تاریخ نامعلوم در هر دو جهت آخر و تساوی با PK صعودی است.

`packing_picker_forecast.py` snapshot و تاریخ مؤثر جاری را با مرحله، آخرین تغییر سفارش و گردش‌کار، رخداد تخصیص بعدی، مقدارهای زنده، queue و ترتیب اولین و کامل تطبیق می‌دهد. شواهد ناقص، مشاهدهٔ `ready_now`، تاریخ گذشته و ناسازگاری، تاریخ آینده تولید نمی‌کنند. کنترل محافظه‌کارانه ممکن است پس از تغییر عادی سند یا مسئول هم نیاز به refresh نشان دهد. مسیر عمومی refresh و writer مورد استفادهٔ Save مستقل‌اند. [وضعیت و گیت مالک](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1C.md)

فیلتر بالای جدول فقط برای همان دسترسی گزارش است. طبق تصمیم سرپرست، کنترل بومی `id_estimated_shipping_start_date` تنها منبع تاریخ است. تقویم شمسی همان ورودی میلادی را تغییر می‌دهد. تاریخ خروج واقعی مستقل است. هنگام فعال بودن، تغییر تاریخ، هدف و گزینهٔ GIO جدول را با حفظ جست‌وجو از صفحهٔ اول تازه می‌کند. خاموش کردن یا فقدان تاریخ معتبر، حالت جزئی و گزینهٔ GIO خاموش را برمی‌گرداند. تاریخ گذشته در تهران فیلتر را غیرفعال می‌کند. تغییرها به Save، ردیف‌های انتخاب‌شده، تصمیم‌ها و جمع‌های سند وارد نمی‌شوند.

`packing_ready_by` روز میلادی معتبر ۱۹۰۰ تا ۲۱۰۰ و از امروز به بعد است. `packing_ready_mode` مقدار `partial` پیش‌فرض یا `full` دارد. `packing_include_gio` برابر `0` پیش‌فرض یا `1` است. در حالت فعال، شرط روز شامل مرز است. در جزئی هر ظرفیت زندهٔ مثبت یا اولین تاریخ معتبر و در کامل پوشش کل مانده یا تاریخ معتبر کامل لازم است. تاریخ ورود به مرحله با GIO موجود حتی اگر provisional باشد مجاز است. proxy پایان مرحله نیازمند ثبت بیشتر GIO فقط با انتخاب کاربر مجاز است. ظرفیت اختلاف‌دار و پیش‌بینی منقضی یا نامعتبر از فیلتر خارج‌اند. ترتیب از همان تاریخ مبنا و سپس PK استفاده می‌کند. درخواست نامعتبر ۴۰۰ و درخواست فیلتر بدون مجوز ۴۰۳ است. `recordsTotal` پیش از جست‌وجو و فیلتر و `recordsFiltered` پس از هر دو محاسبه می‌شود.

### PH1C-RELEASE-CLOSEOUT-01

مالک ستون و فیلتر بالا را با C01–C05 و گیت فنی پذیرفت. دامنهٔ این افزایش ثابت است. [نتیجهٔ مالک](../docs/scheduling/ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-closeout-01) · [برنامهٔ ادغام](../docs/scheduling/INTEGRATION_PORTAL_PHASE1C.md)
