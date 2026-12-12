# Phase 6R-1 — Legacy Feature Preservation & Functional Parity Audit

تاریخ: 2026-12-09 | حساب: ranadanesh | برنچ: feature/unified-filter-system

## ۱. محدوده و وضعیت

کاربر هر دو مجموعه تست قبلی را OK اعلام کرد و ادامه فاز بعد را درخواست کرد. تعداد، زمان و خروجی کامل اجرای جدید ارائه نشده است؛ آن‌ها را حدس نمی‌زنیم. نتیجه قبلی 107/107 (10.714s) همچنان سابقه مستقل است. تأیید ظاهر فاکتور و پیش‌فاکتور برقرار است؛ گزارش نبودن فیلترها و ویجت‌ها هنوز به معنی پذیرش عملکرد نیست.

مرجع عملکرد هر چهار صفحه در این ممیزی: [Base commit](https://github.com/mejomba/micmod_ai/commit/3e845028f552c3c58c904d5310fa9b89cd5a3b5c)، مبنای ثبت‌شده پروژه. مرجع نسخه فعلی: [Audit candidate](https://github.com/mejomba/micmod_ai/commit/344a1c4c67fa1a1a7c7fc1315f14d7085b6ca720). GitHub compare: merge base دقیقاً SHA مبنا، وضعیت ahead، 140 commit و 92 فایل تغییر یافته در زمان ممیزی. هر چهار قالب و Viewهای متناظر در مبنا وجود دارند و compare تغییرات مستقیم مرتبط با مهاجرت را نشان می‌دهد. بنابراین از main متغیر یا برنچ توسعه دیگر به عنوان مرجع حدسی استفاده نشده است. هنگام اصلاح هر صفحه، تغییرات مشروع بعد از مبنا و نسخه واقعاً نصب‌شده کاربر نیز بررسی شوند؛ اگر با این مرجع متفاوت‌اند، ماتریس تکمیل شود. مرجع طراحی مستقل: صفحه Order List تأییدشده فاز 2 و `UNIFIED_FILTER_PHASE_2_UI_UX_SPEC.md`.

این سند ممیزی استاتیک سورس و برنامه اصلاح است؛ هیچ کد اجرایی، مدل، تست، Migration یا داده‌ای در 6R-1 تغییر نکرده است. اجرای مرورگر پرتال، نقش‌های واقعی، APIهای ویجت و مقایسه شناسه رکوردهای دیتابیس هنوز انجام نشده‌اند. برای تمام ردیف‌ها که نتیجه runtime صریح ذکر نشده، وضعیت «PENDING» است. وجود سورس یک قابلیت به معنی عملکرد تأییدشده نیست.

### روش خواندن ماتریس‌ها

- **Present:** کد/قالب در نسخه جدید وجود دارد؛ اجرای واقعی نیاز به تست دارد.
- **Gap:** اختلاف قطعی ساختار/رفتار در سورس، نه لزوماً خطای runtime.
- **Reported:** کاربر اختلال را مشاهده کرده؛ علت runtime هنوز احراز نشده.
- **Risk:** اختلاف یا نقص احتمالی/قدیمی که باید آزمایش و تعیین تکلیف شود.
- **New:** قابلیت جدید مکمل، باید حفظ شود.
- **PENDING:** پذیرش عملکردی باز. **PASS** تنها بعد از اجرای تست مربوط و پذیرش کاربر.

در ستون شواهد، مسیر و نام کلاس/تابع/شناسه به هر دو SHA بالا اشاره دارند. تمام شرط‌های تجاری باید با مجموعه رکورد واقعی و نقش متناظر مقایسه شوند. هیچ شناسه یا نام کاربر واقعی برای تست لازم نیست؛ از fixture و داده ساختگی یا محیط تست کاربر استفاده شود.

## ۲. صفحه اصلی سفارشات — 6R-2

مسیر: `/order/list/`؛ DataTable: `/order/list/datatable/`. منابع: `order/views.py::OrderListView, OrderDataTableListView`، `order/order_list_access.py`، `order/templates/order/list.html`، `order/templates/order/partial/unified_order_filters.html`، `order/unified_order_filters.py`، `assets/js/local/unified-order-filters.js`.

`order/order_list_access.py` در دو SHA یکسان است. فهرست دقیق گزینه‌های قدیمی قابل مشاهده:
- trade: all, active, is_force_order, cancel_request, gio_complete, gio_incomplete, packing_complete, packing_incomplete, payment_complete, payment_incomplete, has_customer_prepaid.
- sales: all, quantity_difference, need_sale_admin_confirmation, has_error, pcb_item, back, is_sample, is_force_order, cancel_denied, cancel, has_customer_prepaid, duplicated_codes, my_orders.
- superuser: اجتماع کامل 22 گزینه در ORDER_FILTER_LABELS، شامل commitment_date_difference.
- سایر نقش‌ها: همان تابع قدیمی فهرست q خالی می‌دهد. لینک‌های تاریخی dependent, bazar_user, not_complete, is_wh, is_trade, has_delay در Registry فعلی پذیرفته شده‌اند؛ نباید به عنوان گزینه جدید برای نقش نامجاز نمایش داده شوند.

| شناسه/قابلیت | شواهد مبنا و فعلی | نقش/شرط نمایش | رفتار قبلی | وضعیت جدید | اقدام لازم | معیار پذیرش | نتیجه |
|---|---|---|---|---|---|---|---|
| O-01 پیش‌فرض و q | order_list_access.py; OrderDataTableListView._apply_order_preset | طبق فهرست بالا | انتخاب حالت و محدودیت نقش، q URL | Present؛ همان فهرست، شاخه‌های queryset منتقل شده‌اند | تطبیق هر q و حالت بدون q | شناسه رکورد، شمارش، انتخاب و clear، URL قدیمی در هر نقش | PENDING |
| O-02 فیلتر کارشناس | list.html filterType/expertSelect/stageSelect؛ unified_order_filters.py | همه کاربران صفحه؛ کارشناسان فعال trade از expert_list_api | همه، تخصیص‌یافته به من، کارشناس خاص، مرحله اختیاری | Present | حفظ API، تمایز q=my_orders با filter_type=my_orders؛ بررسی مرحله قدیمی تایید نهایی بازرگانیelled که هنوز در Registry است | هر حالت، مرحله اختیاری، خطا/بازیابی، عدم اعمال draft | PENDING |
| O-03 مراحل کارشناس | STAGES و انتخابگر پنل | هنگام specific_expert | پیش‌نویس، مدیر فروش، بازرگانی، مهندس، ارسال/تأیید تأمین‌کننده، تأیید نهایی بازرگانی، پرداخت/PACKING/GIO، نهایی | Present؛ گزینه typo قدیمی برای سازگاری wire | مقایسه نتایج لینک تاریخی و نام درست بدون بازتعریف | شناسه‌ها و انتخاب معتبر | PENDING |
| O-04 وضعیت پیش‌بینی | forecast-status; forecast_presentation.py | base_group != bazar | estimated, provisional, incomplete, declared, actual, cancelled, missing؛ همه | Present؛ چندانتخابی/وجود تاریخ اضافه | حفظ همه مقادیر و محدودیت نقش | مقایسه تک‌تک وضعیت‌ها و رکورد بدون پیش‌بینی | PENDING |
| O-05 بازه پیش‌بینی | forecast-from/to; filter_order_forecasts | غیر bazar | بازه میلادی، Apply و Clear | Present؛ تقویم و preset جدید | حفظ مرزها و تاریخ‌های خالی؛ forecast_presentation.py تغییر کرده | بازه یک‌طرفه/دوطرفه و مرز تاریخ، شمارش | PENDING |
| O-06 وضعیت پرداخت | trade_payment_filters.html; PAYMENT_FILTERS | trade یا superuser | scheduled, overdue, today, due_until, date_range | Present؛ unified_order_payment_controls.html | تطبیق پنج حالت و مبنای شمارش Order نه PaymentItem | مبلغ و رکورد و تاریخ برابر | PENDING |
| O-07 تاریخ پرداخت | tradePaymentStart/End و TradePaymentCalendar | همان O-06 | شمسی/میلادی، Apply، Clear، تاریخ سررسید | Present | حفظ تاریخ ثابت/مرزها و حالت‌ها | تقویم واحد، انتخاب تاریخ، ترکیب شروط | PENDING |
| O-08 ویجت سفارش‌های من | order/partial/my_orders.html; order/views.py::my_orders | trade یا superuser | شمارش و لینک سفارش‌های تخصیص‌یافته در تایید بازرگانی، refresh دستی/خودکار 2 دقیقه، loading/empty/error | Present؛ partial و API یکسان، محل از قبل فیلتر به بعد فیلتر منتقل شده | محل نسبی قبلی را مطابق مصوبه بررسی/بازگردان؛ بدون تغییر طراحی ویجت | لینک‌ها، count، refresh، خطا، نقش، موقعیت | PENDING |
| O-09 خلاصه پرداخت | trade_payment_summary.html; response payment_summary | trade یا superuser | تمام نتایج منطبق مستقل از صفحه، مجموع به تفکیک ارز paid/overdue/today/scheduled، بدون تاریخ | Present؛ partial یکسان؛ view پاسخ بازآرایی شده | تطبیق مقادیر و همگامی با draw پذیرفته‌شده | چند ارز، شرط تاریخ، رکورد خارج صفحه، خطای درخواست | PENDING |
| O-10 اکسل اختصاصی | trade_order_export.html; trade_order_excel | trade یا superuser | انتخاب ستون‌های سفارش/پرداخت/حمل، all/default/none، شیت جزئیات پرداخت، همه نتایج | Present؛ partial یکسان، endpoint تغییر کرده | مقایسه export واقعی و scope؛ حفظ گزینه‌ها | شناسه‌ها، ستون‌ها، نوع مبلغ/تاریخ، عدم خروج رکورد غیرمجاز | PENDING |
| O-11 جدول و جستجو | OrderDataTableListView.get_column_defs, customize_row* | نقش فروش/بازرگانی/MAC/بازار/سایر و superuser | ستون‌های نقش‌محور، جستجوی ستون/عمومی، sort، 10/20/50/all، row tools، modal، لینک‌ها، copy/excel/csv/pdf | Present/Risk؛ render و query refactor؛ des/dsc به desc تصحیح شده | snapshot تعریف واقعی ستون هر نقش و مقایسه خروجی HTML/داده؛ تست رگرسیون عملکرد | تعداد/ترتیب/جستجوپذیری ستون‌ها، کلیدهای row، ترتیب، export، کلیک | PENDING |
| O-12 وضعیت‌های نمایش ردیف | forecast cells، payment، GIO، packing، وزن/تعداد، مشتری، کالا، وضعیت و لینک سفارش | طبق column_defs | نمایش مقادیر و جزئیات با منطق نقش | Present/Risk؛ order_list_render.py و order_list_query.py جدید، customize_row_trade/mac تغییر کرده‌اند | عدم تغییر معنای مقادیر و عدم N+1 | مقایسه row payload و مقادیر تجمیعی روی fixture | PENDING |
| O-13 قابلیت‌های جدید | saved API، facet، URL، chips و native search | مطابق Registry و نقش | در مبنا نبود | New | حفظ کامل قابلیت‌ها و تست cross-page ownership | ذخیره/بازیابی/اشتراک/clear و شمارش بدون درخواست اضافه | PENDING |

یادداشت: `my_orders.html`، `trade_payment_summary.html`، `trade_order_export.html` در دو نسخه byte-for-byte یکسان هستند. توابع my_orders و expert_list_api نیز یکسان‌اند. برابری نتیجه export/summary و همه نمایش‌های ردیف با وجود refactor هنوز ثابت نشده است. در 6R-2 از طراحی workspace فعلی به عنوان مرجع استفاده شود؛ تغییر ظاهر پذیرفته‌شده سفارشات ممنوع است.

## ۳. سفارشات بازار — 6R-3

مسیر: `/order/bazar/list/` و `/order/bazar/list/datatable/`. منابع: `order/templates/order/bazar_list.html`، `order/views.py::BazarOrderListView, BazarOrderDataTableListView`، `order/unified_bazar_filters.py`. توجه: View قالب model=Order دارد ولی DataTable model=OrderBazar؛ این تفاوت از مبنا وجود دارد.

| شناسه/قابلیت | شواهد | نقش/شرط قبلی | رفتار قبلی | وضعیت جدید | اقدام لازم | معیار پذیرش | نتیجه |
|---|---|---|---|---|---|---|---|
| B-01 بدون شرط/all | bazar_list.html select#filter-orders | همه | گزینه خالی و همه خارجی/داخلی/رزرو؛ تغییر q و reload صفحه | Gap؛ select حذف، q ارسال می‌شود ولی no-op | ثبت mode و سازگاری تاریخی، تعیین تکلیف معنا | نمایش همان گزینه و لینک، no-op مستند یا تعریف تأییدشده | PENDING DECISION |
| B-02 not_complete | همان select | همه | تأمین ناقص؛ تغییر q | Gap؛ گزینه حذف | با purchase_coverage جدید یکسان فرض نشود؛ بررسی و تصویب نگاشت | نتایج واقعی و نقش | PENDING DECISION |
| B-03 sales_admin/dependent | همان select | superuser یا گروه sales_admin | نیاز به بررسی مدیر فروش/سفارش وابسته | Gap؛ گزینه‌ها حذف | مدل و روابط معتبر بررسی؛ نگاشت حدسی ممنوع | حفظ سازگاری URL و رفتار تصویب‌شده | PENDING DECISION |
| B-04 bazar_user | همان select | superuser یا bazar_user/sales_user | بازار | Gap؛ گزینه حذف | تفکیک Order و OrderBazar؛ تعیین معنای معتبر | نقش و نتیجه تأییدشده | PENDING DECISION |
| B-05 is_wh | همان select | superuser یا sales_user/wh_user | رزرو انبار | Gap؛ گزینه حذف | با receipt_in_wh یا موجودی آزاد یکسان فرض نشود | نقش و نتیجه تأییدشده | PENDING DECISION |
| B-06 is_trade | همان select | superuser یا trade_user/sales_user | سفارش خارج | Gap؛ گزینه حذف | نوع مدل و نگاشت واقعی بررسی | نقش و نتیجه تأییدشده | PENDING DECISION |
| B-07 جدول و جزئیات | BazarOrderDataTableListView.column_defs/customize_row | همان scope مبنا | id، SKU، item__sepidar_id_0 (d-none)، part number، quantity، buy_factor_quantity_in_sepidar، order_bazar_fis__fi__factor__id، creator_user، created_date، description، is_over؛ row tools، لینک bazar view، modal، global/column search، sort، 10/25/50/all و چهار export | Present؛ customize_row یکسان، desc اصلاح شده | حفظ تمام ستون‌ها و عملیات | شناسه‌ها، ستون‌ها، export و جزئیات | PENDING |
| B-08 شروط جدید | unified_bazar_filters.PAGE | active authenticated | در مبنا نبود | New؛ completion/cancellation/purchase_coverage/warehouse_receipt و تاریخ ایجاد | حفظ، تفکیک covered از eligibility خرید | نتیجه و facet، تاریخ، ذخیره/بازیابی | PENDING |
| B-09 مسیرهای انتخاب خرید | order/urls.py::bazar.order.for.buyfactor.list.datatable و مدل‌های مرتبط | نقش عملیات خرید | لیست انتخاب خرید جدا از standalone | خارج از تغییر فعلی | عدم تغییر در 6R-3؛ regression smoke | ثبت/انتخاب خرید بدون اثر مهاجرت | PENDING |

**اختلاف قطعی:** در SHA مبنا، `BazarOrderDataTableListView.get_initial_queryset` فقط `self.model.objects.all()` برمی‌گرداند؛ هیچ خواندن q وجود ندارد. پس هر هفت گزینه قدیمی (به علاوه حالت خالی) قبلاً در UI وجود داشتند ولی در این endpoint اثر فیلتر واقعی نداشتند. در نسخه جدید صراحتاً no-op بودن q حفظ شده اما UI حذف شده است. این یک از دست رفتن کنترل قدیمی است، نه از دست رفتن هفت predicate عملیاتی. در 6R-3 باید با کاربر تصمیم بگیریم که گزینه‌های no-op به صورت compatibility شفاف برگردند یا برای هر کدام تعریف تجاری واقعی و تست‌شده تصویب شود. نباید ادعا کنیم فیلترهای ظاهراً مشابه (مثلاً not_complete و remaining) همان معنی را دارند.

## ۴. فاکتورها — 6R-4

مسیر: `/factor/list/` و `/factor/factor/list/datatable/`. منابع: `factor/views.py::FactorsList, FactorListDatatable, factor_bulk_print`، `factor/models.py::Factor.get_qs`، `factor/templates/factor/partial/list_datatable.html`، `factor/unified_factor_filters.py`، `factor/factor_facets.py`.

### ۴.۱ فیلترهای legacy و کنترل‌های جدول

| شناسه/قابلیت | شواهد | نقش/شرط | رفتار قبلی | وضعیت جدید | اقدام لازم | معیار پذیرش | نتیجه |
|---|---|---|---|---|---|---|---|
| F-01 active | q=active; Factor.get_qs/BaseManager | sales | در جریان مطابق scope/تخصیص کاربر | Present/Reported؛ anchor + legacy_mode | اتصال واقعی quick preset به State واحد، عدم reload ناخواسته | برابری رکوردها و URL/draft | PENDING |
| F-02 all | q=all | sales؛ accounting نیز | scope فروش و direct access؛ accounting legacy همه | Present/Reported | حفظ معنای متفاوت نقش؛ security review برای اختلاف scope | مقایسه q-only/ترکیبی و دسترسی | PENDING |
| F-03 today | q=today | sales؛ sales_admin vs sales_user | تاریخ ایجاد مطابق timezone.now؛ مدیر فروش همه، فروش creator | Present/Reported | بدون خلط با ویجت جمع فروش امروز | مرز تاریخ و نقش | PENDING |
| F-04 include_bazar | q=include_bazar | sales | حداقل FactorItem با is_bazar | Present/Reported؛ legacy query جدا | انتقال کنترل بدون بازنویسی معنی | اقلام چندگانه، distinct، scope | PENDING |
| F-05 include_trade | q=include_trade | sales | supply_locations غیر bazar و غیر wh | Present/Reported | حفظ AND روی روابط؛ عدم حدس نوع تأمین | فاکتور ترکیبی و چند ردیفی | PENDING |
| F-06 all_wh | q=all_wh | sales | دارای قلم، مرحله نهایی/تایید تحویل، exclude sepidar_wh_code null طبق query اصلی | Present/Reported | همان queryset، نه فیلتر موجودی آزاد | مراحل و ردیف‌های ترکیبی | PENDING |
| F-07 without_accounting_confirm | q=without_accounting_confirm | sales | accounting_confirm=False و WH_FACTOR_STATES | Present/Reported | با flag ساده financial_confirmed=no جایگزین نشود | وضعیت مالی + مرحله | PENDING |
| F-08 not_delivered | q=not_delivered | sales | accounting_confirm=True و تخصیص/جمع‌آوری/چک نهایی/ارسال یا تحویل | Present/Reported | حفظ منطق مرحله؛ نه حدس بر اساس رسید | مقایسه رکوردها | PENDING |
| F-09 پیش‌فرض در جریان حسابداری | q خالی؛ tooltip | accounting | need_financial_approval=True، accounting_confirm=False، سه مرحله انبار + scope حسابداری | Present/Reported؛ anchor خالی؛ mode default | گزینه واضح در quick و پنل، tooltip/معنا حفظ | تمایز default و all؛ clear | PENDING |
| F-10 not_delivered_items | q=not_delivered_items | accounting | is_official=True، چک نهایی، official_factor_for_this_factor null | Present/Reported | با not_delivered ادغام نشود | نتیجه متفاوت دو حالت | PENDING |
| F-11 native table | get_column_defs/base_cols و چهار role methods | wh/sales/office/accounting و fallback | جستجوی عمومی/ستون، sort، 15/25/50/all، row tools، چهار export | Present؛ تمام methodهای تعریف ستون و customize_row یکسان | مقایسه allowlist Saved/Facet با جستجوی واقعی (نه محدودکردن native)؛ حفظ ستون hidden pk جدا از visible id | هر نقش، ستون‌ها و header search، خروجی | PENDING |
| F-12 عملیات ردیف | customize_row | مطابق دسترسی | لینک safe factor یا factor، پیش‌فاکتور/مشتری، ارز، روش پرداخت، کاربران انبار/مالی، مبلغ، تاریخ و توضیحات عدم تأیید | Present؛ کد یکسان | حفظ لینک‌ها و مقادیر | کلیک/برابری مقدار | PENDING |
| F-13 چاپ گروهی | factor-bulk-toolbar; factor_bulk_print | کاربر مجاز | انتخاب صفحه، counter، clear، چاپ حداکثر 30، q، تقاطع scope | Present؛ API یکسان؛ رویداد mode-accepted جدید انتخاب را پاک می‌کند | تست clear روی تغییر q پذیرفته‌شده، حفظ انتخاب روی paging/additive | ارسال ids/q درست و رد غیرمجاز، چاپ واقعی | PENDING |
| F-14 شروط و قابلیت‌های جدید | factor_page; factor_facets; saved API | role-visible | در مبنا نبود | New؛ 5 flag، تاریخ ایجاد، quick/facet، saved/native/URL | حفظ و ادغام همه qها؛ عدم حذف قابلیت جدید | roundtrip و شمارش و draft | PENDING |

**یافته سورس:** هر هشت لینک فروش و هر سه حالت حسابداری همچنان در قالب جدید هستند. `factor_page` حالت‌های فروش/حسابداری را در legacy_mode دارد؛ اما لینک‌ها هنوز anchor با navigation جدا هستند، به صورت DOM پس از شروع JS به host منتقل می‌شوند و همزمان یک select جدا در پنل وجود دارد. لینک‌های استثنایی خارج از allowlist role، saved/facets را غیرفعال می‌کنند. این ساختار همگامی کامل همه کنترل‌ها و fail-safe بودن در خطای mount را تضمین نمی‌کند. گزارش کاربر درباره در دسترس نبودن فیلترها باید با render و event واقعی بازتولید شود؛ صرف وجود anchor کافی نیست.

### ۴.۲ ویجت‌ها و امکانات مستقل

همه پنج partial زیر در دو SHA byte-for-byte برابرند. شرط‌های include نیز عیناً حفظ شده‌اند. پنج تابع API متناظر در `factor/views.py` در بخش‌های مقایسه‌شده برابرند؛ هیچ حذف سورسی برای این پنج partial پیدا نشد. در نتیجه نباید ویجت را دوباره از صفر طراحی یا صرفاً کپی کنیم؛ باید مسیر render، نقش، JS، پاسخ API، محل/دیدپذیری واقعی و وابستگی‌ها را بررسی کنیم.

| شناسه/قابلیت | شواهد | نقش/شرط نمایش | رفتار قبلی | وضعیت جدید | اقدام لازم | معیار پذیرش | نتیجه |
|---|---|---|---|---|---|---|---|
| F-W1 جمع امروز | factor_today_total_price.html؛ ajax/factor_today_total_price/ | sales_user یا user.pk=52 | دکمه محاسبه و نمایش تاریخ/مبلغ؛ q=my_today_factor_price؛ اولین تأیید مدیر فروش امروز، دامنه API نقش‌محور | Present/Reported؛ partial و تابع برابر | حفظ محاسبه تأیید امروز نه تاریخ ایجاد q=today؛ بررسی پاسخ و نمایش | دکمه/حالت loading، مقدار برابر و نقش، محل قبلی | PENDING |
| F-W2 فوری | force_factor.html؛ show_force_factor | include گروه wh_user؛ API base_group wh یا superuser | شمارش و لینک فاکتور فوری در WH_FACTOR_STATES، refresh دستی/خودکار | Present/Reported؛ فایل و تابع برابر | بررسی API/DOM و زمان‌بندی؛ بازگردانی نمایش نه redesign | داده/empty/error، لینک، refresh، موقعیت | PENDING |
| F-W3 تأمین‌شده | supplied_factor.html؛ show_all_supplied_factor | wh_user؛ API wh/superuser | تخصیص کارشناس انبار و is_all_supplied، count، لینک، timer | Present/Reported؛ فایل و تابع برابر | حفظ predicate موجود نه فیلتر رزرو | count/refresh/لینک و داده واقعی | PENDING |
| F-W4 تأیید مالی | accounting_confirm_factor.html؛ show_accounting_confirm_factor | wh_user؛ API wh/superuser | accounting_confirm=True و sepidar_number null، count و لینک و refresh | Present/Reported؛ فایل و تابع برابر | حفظ شرط سپیدار | نتیجه و تعامل برابر | PENDING |
| F-W5 بدون کارشناس حسابداری | empty_accounting_user.html؛ empty_checker | accounting_user؛ API accounting/superuser | checker null و ACCOUNTING_FACTOR_STATES، مرتب id نزولی، لینک، refresh | Present/Reported؛ فایل برابر و بخش تابع برابر | بررسی نقش و پاسخ و timer | نتیجه و تعامل برابر | PENDING |
| F-W6 کادر forceFactorBox | list_datatable.html | wh_admin | کادر sticky؛ اسکریپت fetchForceFactor در مبنا کامنت‌شده | Present؛ کادر حفظ، کامنت همچنان قدیمی | رفتار نسخه واقعی را بررسی؛ فعال‌سازی حدسی ممنوع | اگر در نسخه کاربر فعال بوده، مسیر واقعی آن شناسایی شود | PENDING |
| F-W7 جمع مبالغ جدول | total-price-dt، init.dt/draw.dt/updateTotal | بدون شرط template | جمع متن td.eq(25) ردیف‌های در دسترس با search applied | Present/Risk؛ کد دقیقاً یکسان؛ index ثابت، debugger و ثبت handler پس از initialize از مبنا وجود دارد | قبل از اصلاح، معنای جمع و ستون واقعی بر اساس نقش احراز شود؛ خطای index یا init را با fixture/browser بازتولید کن؛ بدون تصویب جمع کل صفحات جایگزین نشود | مبلغ/واحد، نقش، sort/filter/draw، صفحه، ستون درست | PENDING |

### ۴.۳ اختلاف scope و مسیر تشخیص

`Factor.get_qs` در مدل دو SHA یکسان است. wh بر اساس WH_FACTOR_STATES یا wh_user، sales از BaseManager با q، accounting از ACCOUNTING_FACTOR_STATES یا checker به همراه need_financial_approval، trade/bazar/office/superuser دامنه گسترده‌تر قدیمی دارند. بسیاری از شاخه‌های q قبلی از Factor.objects شروع می‌کنند؛ q-only فعلی همان مسیر legacy است. درخواست marked فعلی تقاطع scope با legacy را اعمال می‌کند (مشابه print)، بنابراین شمارش و نتیجه حالت قدیمی/ترکیبی ممکن است متفاوت باشد. این تفاوت ساختاری اثبات شده، اما به معنی اثبات رخداد امنیتی نیست. مقایسه داده واقعی و تصمیم جداگانه درباره policy لازم است؛ حذف تقاطع یا گسترش دسترسی ممنوع.

در 6R-4 مسیر عیب‌یابی گزارش کاربر: با SHA نصب‌شده و نقش دقیق، پاسخ HTML و includeهای شرطی، console اولین exception، computed style و ancestorهای ویجت، Network درخواست saved/جدول و پنج API، eventهای init/draw، refresh دستی/خودکار و لینک‌های رکورد را در همان صفحه واقعی ثبت کن. `await PortalSavedFilters.prepare` و mount پیش از initialize_table هستند؛ خطای init یا درخواست state می‌تواند جدول/handlerهای بعدی را مختل کند، ولی علت قطعی نبود ویجت‌ها فعلاً نیست. وضعیت موجودی/رزرو/قیمت/گردش کار را تغییر نده. Legacy quickها را به action مشترک متصل کن و href قدیمی برای سازگاری و مسیر fallback نگه دار؛ نقش‌ها و tooltip و اطلاعات مستقل حفظ شوند.

## ۵. پیش‌فاکتورها — 6R-5

مسیرهای named: `micmod_base:quotations.list` و `micmod_base:quotation.list.datatable` (quotation/list/datatable). منابع `micmod_base/views.py::QuotationsList, QuotationListDatatable, quotation_bulk_print, sale_user_report`، `micmod_base/models.py::Quotation.get_qs`، `core/models.py::BaseManager.get_access_object`، `micmod_base/templates/micmod-base/quotation/list_datatable.html`، `micmod_base/unified_quotation_filters.py`.

| شناسه/قابلیت | شواهد | نقش/شرط | رفتار قبلی | وضعیت جدید | اقدام لازم | معیار پذیرش | نتیجه |
|---|---|---|---|---|---|---|---|
| Q-01 active | q=active؛ BaseManager.get_access_object | لینک برای کاربران صفحه؛ scope نقش/manager | تخصیص آخرین workflow به کاربر و شرایط quotation؛ direct access early return طبق مبنا | Present/Reported؛ anchor و q خارج از state | انتقال به Registry و quick، حفظ q | شناسه‌ها، active/default و direct access | PENDING |
| Q-02 sales_user | q=sales_user | همه لینک؛ نقش تعیین‌کننده scope | همه در دامنه گروه/کاربر و direct access | Present/Reported؛ anchor | نام قابل فهم «همه»، همان q و scope | نتیجه، URL و draft | PENDING |
| Q-03 is_inquiry | Quotation.get_qs | همه لینک؛ scope نقش | cancel=False، مرحله استعلام قیمت، دست‌کم یک قلم فعال نیازمند استعلام، هیچ قلم فعال نیازمند و بدون پاسخ (داخلی/خارجی) | Present/Reported؛ anchor | حفظ Exists و عدم تغییر به flag ساده | fixture داخلی/خارجی/حذف‌شده و pending | PENDING |
| Q-04 not_over | BaseManager.get_access_object | همه لینک؛ scope و early return نقش | تایید کارشناس/نهایی و مجموع quantity بیشتر از factor item quantity؛ aggregate legacy | Present/Reported؛ anchor | حفظ materialization و semantics؛ تست join و تکرار | aggregate parity و scope | PENDING |
| Q-05 URL modes غیر toolbar | sales_admin_confirm, all, pay, delivery و حالت خالی در manager | مطابق access manager | لینک‌های تاریخی؛ sales_admin_confirm در قالب مبنا کامنت شده | Present؛ allowlist marked | حفظ URL بدون اضافه کردن گزینه غیرمجاز؛ تصمیم جدا برای UI قبلاً کامنت‌شده | old deep links/role | PENDING |
| Q-06 Trade special list | QuotationListDatatable._legacy_list_scope | base_group trade | cancelled، غیرحذف، قلم نیازمند استعلام خارجی و پاسخ داده‌شده؛ q نادیده گرفته می‌شود | Present/Risk؛ marked تقاطع Quotation.get_qs | تفاوت scope و q بدون تغییر پنهانی تعیین تکلیف شود | trade/sales/direct، رکورد is_direct و duplicate | PENDING |
| Q-07 نمای تایید | quotation_item_approve | گروه sales_admin | لینک صفحه تأیید | Present/Reported؛ در نوار عملیاتی جدا | حفظ جای قبلی و دسترسی | کلیک نقش مجاز و نبود لینک برای غیرمجاز | PENDING |
| Q-08 ایجاد پیش‌فاکتور | quotations.create | لینک موجود برای کاربران صفحه | آیکون ایجاد، target blank و tooltip | Present/Reported؛ نوار عملیاتی جدا | حفظ ظاهر/مکان و مقصد | کلیک و فرم | PENDING |
| Q-09 گزارش کار | id_sale_user_report; time_form.from_time/to_time; sale_user_report | مطابق قالب و endpoint مبنا؛ شرط sales_admin گزارش در مبنا کامنت‌شده | انتخاب از/تا، GET و درج JSON res در id-empty-modal-body-lg، مراحل گزارش | Present/Reported؛ JS گزارش و تابع API برابر | همان فرم، تاریخ، مودال، ترتیب، نتیجه؛ مستقل از فیلتر جدول | تاریخ‌ها، report data، modal و empty/error | PENDING |
| Q-10 ستون‌ها/آمار ردیف | column_defs/customize_row | scope نقش | inquiry_status داخلی/خارجی، inquiry_duration، not_over، comment، cancel و زمان‌ها، لینک عنوان/مشتری | Present؛ customize_row یکسان؛ annotation باقی | حفظ معنی و نمایش، تست source data | تعداد پاسخ‌ها، استهلاک، زمان، comment و لینک | PENDING |
| Q-11 تعامل استعلام | foreign_inquiry_not_responded/local_inquiry_not_responded | مطابق کنترل ردیف | پنهان/آشکار کردن جزئیات همان ردیف | Present؛ توابع JS یکسان | تست کلیک، عدم تداخل compact select/modal | رفتار چند ردیف | PENDING |
| Q-12 ساخت فاکتور | row factor_create | مطابق دسترسی واقعی عملیات | لینک factor:view?q_id=<id> | Present؛ customize_row یکسان | حفظ مقصد و عدم تغییر قیمت/گردش کار | کلیک و فرم مقصد | PENDING |
| Q-13 جدول و export | QuotationListDatatable, table options | scope نقش | ستون‌های searchable، global/column search، sort pk desc، 6/10/15/50/all، row detail، copy/excel/csv/pdf | Present؛ ستون visible pk و hidden id متفاوت از Factor | حفظ جستجو و native mapping واقعی | مقایسه ستون‌ها، شناسه، sort، paging، export | PENDING |
| Q-14 چاپ گروهی | quotation-bulk-toolbar, quotation_bulk_print | کاربر مجاز | انتخاب صفحه، count/clear، حداکثر 30، print_style customer/expert، scope | Present؛ API برابر | حفظ ids/q/print_style و چاپ واقعی | انتخاب، تغییر q، رد غیرمجاز و چاپ | PENDING |
| Q-15 فیلترهای جدید | unified_quotation_filters.PAGE | active authenticated | نبود | New؛ cancellation، sales_confirmation، Sepidar presence، expiration presence | حفظ؛ ورود کامل تاریخ/saved/facets در 6C-2 پس از 6R | حفظ چهار شرط و عدم خلط presence با اعتبار/تبدیل | PENDING |

**اختلاف قطعی:** چهار لینک q قبلی در قالب باقی مانده‌اند، ولی `quotation_list` PageSpec فقط چهار شرط جدید دارد و `PortalSimpleListFilters.mount` هیچ `legacyModeField` ندارد. q جداگانه و ثابت از URL به DataTables extra_data داده می‌شود. در نتیجه q در Draft/Applied، active chip/count و Clear all مشترک مدیریت نمی‌شود؛ لینک‌ها هنوز reload کامل دارند. این انتقال ناقص، مطابق مصوبه جدید باید در 6R-5 اصلاح شود. لازم نیست قبل از 6C-2 تمام Saved Filter/Facet/date جدید اضافه شوند؛ اما قرارداد state و q باید آماده باشد. در نسخه مبنا و فعلی کد گزارش، modal، create و row actions وجود دارند؛ محل نوار عملیاتی و فیلترها نسبت به هم تغییر کرده است. گزارش کاربر از نبود امکانات باید در مرورگر واقعی و نقش صحیح بررسی شود، نه با ادعای حذف سورس.

## ۶. شواهد تکمیلی و حدود ممیزی

- `core/models.py::BaseManager.get_access_object` (بخش مقایسه‌شده) و `factor/models.py`، `micmod_base/models.py` در دو SHA برابرند؛ معنی legacy از همین کد استخراج شود، نه از نام دکمه.
- `FactorListDatatable`: تمام methodهای column definitions، base_cols، customize_row و __init__ یکسان‌اند. `get_initial_queryset` بازآرایی شده و مسیر marked و get_response_dict اضافه شده‌اند. `QuotationListDatatable.customize_row` و `BazarOrderDataTableListView.customize_row` نیز برابرند.
- `OrderDataTableListView`: _order_scope/_apply_order_preset/_apply_order_expert/_apply_order_payment و آماده‌سازی row/query جدیدند. get_column_defs و rendering چند نقش تغییر کرده‌اند؛ تطبیق دقیق dynamic column definitions و payload در 6R-2 ضروری است.
- `factor/urls.py` و `order/urls.py` دارای تغییرات مربوط به facet؛ مسیرهای قدیمی گزارش/ویجت/print در سورس بررسی‌شده حاضرند. `micmod_base/urls.py` برابر است. مسیرهای عملیات سایر صفحات در 6R-1 تغییر نمی‌کنند.
- اسکریپت‌های workspace فعلی، shared slots و compact-select بررسی شدند. آزمون ایزوله JS یا حضور کد include، تضمین عدم خطا در صفحه واقعی نیست. اختلاف قطعی از حذف Bazar select و مهاجرت ناقص q پیش‌فاکتور و تغییر جای برخی کنترل‌ها متمایز از مشکل گزارش‌شده ویجت‌هاست.
- فهرست ستون‌های Factor بر اساس methodهای واقعی: base (pk/id/created_date/q__customer_party_id/last_work_flow__to_user/request_cancel) و bulk_select؛ office (q, wh_user, checker, creator_user, last_work_flow, cancel, description, is_official, accounting_confirm, comments)؛ wh (q, wh_user, checker, accounting_confirm, creator_user, last_work_flow, sepidar_number, sepidar_inventory_delivery_number, cancel, description)؛ sales (is_reserve, wh_user, checker, creator_user, accounting_confirm, comments, q__currency_ref, last_work_flow, sepidar_number, cancel, description, q, q__payment_method, sale_type, self_discount, delivery_time, is_official, official_value, official_factor_for_this_factor, official_factor_send_with_this_factor)؛ accounting (total_price, wh_user, checker, creator_user, accounting_confirm, comments, q__currency_ref, last_work_flow, sepidar_number, cancel, description, q, q__payment_method, sale_type, self_discount, is_official, official_value, official_factor_for_this_factor, official_factor_send_with_this_factor)؛ fallback بر اساس get_column_defs. flags searchable/orderable/visible دقیق از method تولیدشده در تست هر نقش استخراج شوند. عدم مجاز بودن ستون در saved state به معنی حذف native column search نیست؛ mismatch مجاز باید صریح گزارش شود.
- ستون‌های Quotation در کلاس: bulk_select, factor_create, pk, id, title, customer_party_id, created_date, expiration_date, creator_user, last_work_flow__to_user, description, inquiry_status, not_over, last_work_flow, inquiry_duration, sepidar_number, cancel, comment, description_sales, quotation__goods_code_fk, sales_admin_confirm. تست column defs واقعی شامل flags و rendered header لازم است.
- برای Order همه شاخه‌های ستون (sales/trade/mac/bazar و default) و فیلدهای محاسباتی مثل forecast_source_code, forecast_status_code, forecast_delay, payment/future_payments/past_payments, gio/packing, gio_quantity/packing_quantity, co_conf, commitment_date_difference, is_kasri, is_force_order, وزن، قیمت، SKUهای فروش/بازرگانی، سفارش/پیش‌فاکتور/مشتری و ستون‌های PO/شرح خطا باید در snapshot تفکیکی role ثبت شوند؛ این سند فهرست ثابت جایگزین تعریف dynamic و native allowlist نیست. نتیجه دقیق dynamic column parity و API middleware/runtime در محیط کاربر هنوز pending است.

## ۷. طرح اجرایی و معیار پذیرش

ترتیب مصوب بدون تغییر:
1. 6R-2: snapshot و مقایسه نقش‌محور Order، حفظ workspace تأییدشده، بازگردانی محل نسبی ویجت در صورت اختلاف، مقایسه q/کارشناس/پیش‌بینی/پرداخت/خلاصه/Excel و row payload. هیچ توسعه جدیدی همزمان انجام نشود.
2. 6R-3: تصمیم صریح درباره qهای Bazar که در مبنا no-op بودند؛ سازگاری و کنترل‌های قدیمی بدون ساخت predicate حدسی. حفظ شروط جدید و مسیرهای انتخاب خرید.
3. 6R-4: بازتولید مشکل واقعی فاکتورها، رفع علت از mount/render/role/API، حفظ پنج partial، کنترل‌های مستقل و مبلغ جدول، یکپارچه‌سازی qهای فروش/حسابداری در quick/state. بررسی اختلاف scope با کاربر؛ امنیت را شل نکن.
4. 6R-5: بازتولید مشکل پیش‌فاکتورها، ادغام واقعی q در state/quick، حفظ فرم گزارش و UI عملیاتی، چاپ و جزئیات. حفظ not_over و is_inquiry بدون بازتعریف.
5. 6R-6: اجرای regression و پذیرش هر صفحه. 6R-7: ثبت نتیجه ماتریس و اجباری بودن gate؛ سپس 6C-2.

**Gate هر صفحه:** مقایسه شناسه‌های فیلتر و رکوردهای غیرمجاز با dataset/role یکسان و هر حالت قبلی؛ پیش‌فرض و URL قدیمی؛ ترکیب با شروط جدید و Saved/Facet موجود؛ جستجوی native و sort/page/export/print؛ نمایش و عملکرد ویجت در همان محل و شرط نقش؛ گزارش/مودال/عملیات؛ حالت باز/بسته، draft/apply/discard/clear، خطای API، refresh، RTL/LTR، موبایل/دسکتاپ، روشن/تاریک. نتایج واقعی هر ردیف ماتریس ثبت شوند. پیش از ورود به صفحه بعد، تأیید کاربر الزامی است. هیچ تشخیص علت runtime بدون بازتولید اعلام نشود.

### مجموعه رگرسیون موجود (برای اجرای بعد از هر اصلاح)

```bash
python manage.py test micmod_base.test_unified_quotation_filters micmod_base.test_legal_profile_print factor.test_unified_factor_filters factor.test_legal_profile_print core.test_saved_factor_filters core.test_unified_filters core.test_saved_filters core.test_saved_bazar_filters order.test_unified_order_filters order.test_unified_bazar_filters order.test_order_facets order.test_bazar_facets
```

برای 6R-2 همچنین تست‌های اختصاصی موجود order.test_order_list_access, order.test_order_list_access_orm, order.test_unified_order_experts_orm, order.test_unified_forecast_filters_orm, order.test_trade_payment_filters, order.test_trade_payment_schedule, order.test_trade_payment_schedule_orm, order.test_trade_order_excel, order.test_trade_order_excel_orm, order.test_order_query_architecture و order.test_order_list_render_performance در صورت وجود در head اجرا شوند (مسیرها پیش از دستور نهایی بررسی شوند). Browser fixtures: tools/test_unified_order_filters_browser.html، tools/test_unified_simple_list_filters_browser.html (15 انتظار قبلی)، tools/test_unified_factor_filters_browser.html (8 انتظار قبلی)، tools/test_saved_filters_browser.html، tools/test_order_facets_controller.html. اعداد fixture صرفاً expected هستند، نه نتیجه اجرای جدید. تست واقعی صفحه پرتال ضروری است. HTTP benchmark رسمی Phase 5 همچنان معوق است.

## ۸. وضعیت

ممیزی استاتیک اولیه چهار صفحه و ماتریس برنامه اصلاح ثبت شد. 6R-1 آماده بررسی کاربر است، اما شواهد runtime و جزئیات dynamic role/column/deployment در زیرمرحله‌های مربوطه تکمیل می‌شوند. گزارش کاربر درباره حذف/اختلال ویجت‌ها رفع نشده است. هیچ تغییر اجرایی انجام نشده و 6R-2 هنوز شروع نشده است.

## ۹. Phase 6R-2 — اجرای اصلاح صفحه اصلی سفارشات

مرجع: base 3e845028f552c3c58c904d5310fa9b89cd5a3b5c؛ parent f93aa11e91ce6588241f55333e767f74bef75025. کاربر ورود به 6R-2 را تأیید کرد. گزارش پیشرفت تکمیلی ردیف‌های O-01 تا O-13 (نتیجه تست واقعی هنوز PENDING):

| ردیف ممیزی | تغییر/شواهد جدید | معیار اجرایی | وضعیت |
|---|---|---|---|
| O-01 | 28 حالت legacy q از سورس مبنا مستقل از Registry فعلی استخراج شد؛ مرجع ثابت QuerySet و تست مقایسه شناسه‌ها در marked/unmarked و role | test_every_legacy_preset_and_default_across_roles | TEST ADDED / PENDING |
| O-02–03 | فیلترهای my_orders و specific_expert، کارشناس و مرحله اختیاری؛ نام تاریخی مرحله نیز محفوظ | test_original_expert_and_forecast_filters و test_unified_order_experts_orm | TEST ADDED / PENDING |
| O-04–05 | فیلتر scalar پیش‌بینی مبنا freeze شد؛ 7 وضعیت و بازه یک‌طرفه/دوطرفه و شروط جدید در تست‌های قبلی | test_original_expert_and_forecast_filters و test_unified_forecast_filters_orm | TEST ADDED / PENDING |
| O-06–07 | 5 حالت پرداخت و ترکیب با q/کارشناس/پیش‌بینی، همان predicate قبلی | test_all_payment_modes_and_combined_scope و test_trade_payment_filters | TEST ADDED / PENDING |
| O-08 | محل ویجت My Orders قبل از workspace به حالت مبنا بازگشت؛ فایل و API ویجت بدون تغییر؛ scope مستقل از جدول | test_widget_order_and_visibility_in_rendered_content_block و test_my_orders_widget_keeps_independent_legacy_scope؛ refresh دستی/خودکار و لینک در مرورگر | FIXED IN SOURCE / PENDING LIVE |
| O-09 | پاسخ واقعی جدول یک‌ردیفی با خلاصه کل جمعیت legacy مقایسه می‌شود؛ پرداخت‌های خارج شرط تاریخ نیز در جمع | test_summary_and_excel_match_legacy_population_beyond_first_page | TEST ADDED / PENDING |
| O-10 | Excel همه نتایج و شیت Payment details با خروجی مرجع، نه صفحه فعلی | همان تست؛ مجموعه trade_order_excel_orm و query_architecture | TEST ADDED / PENDING |
| O-11 | مقایسه کامل raw column definitions از نسخه مبنا برای sales/trade/mac/bazar/accounting/office/wh/store/بدون گروه، superuser و fa/en، با حفظ اصلاح قبلی work_day. ترتیب، flags، lookup و عنوان‌ها و row tools؛ sort معتبر desc قبلی حفظ | test_role_column_definitions_match_pinned_baseline + native/initialized/export tests موجود | TEST ADDED / PENDING |
| O-12 | مرجع formatters قبلی (فقط اصلاح مسیر packing) در اجرای واقعی DataTable با current render مقایسه می‌شود؛ fixture چند ردیفی و نقش‌ها | test_row_rendering_matches_original_formatters_on_real_table_dispatch + render_performance | TEST ADDED / PENDING |
| O-13 | هیچ تغییر جدید در state/saved/facets/workspace یا طراحی | تست‌های فعلی core/order و browser fixtures | UNCHANGED / PENDING REGRESSION |

### دستور اجرای محلی 6R-2

```bash
python manage.py test order.test_order_legacy_parity
python manage.py test order.test_order_list_access order.test_order_list_access_orm order.test_unified_order_experts_orm order.test_unified_forecast_filters_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_trade_order_excel order.test_trade_order_excel_orm order.test_order_query_architecture order.test_order_list_render_performance order.test_order_legacy_parity core.test_unified_filters core.test_saved_filters core.test_saved_bazar_filters core.test_saved_factor_filters order.test_unified_order_filters order.test_unified_bazar_filters order.test_order_facets order.test_bazar_facets factor.test_unified_factor_filters factor.test_legal_profile_print micmod_base.test_unified_quotation_filters micmod_base.test_legal_profile_print
```

هشت تست اختصاصی جدید expected؛ تعداد مجموعه کامل باید از اجرای واقعی خوانده شود. تمام ماژول‌های بالا در درخت فعلی یا در مراحل قبل تأیید شده‌اند. تست browser: tools/test_unified_order_filters_browser.html، tools/test_saved_filters_browser.html، tools/test_order_facets_controller.html. تست live: نقش trade و superuser ویجت سفارش‌های من در بالای فیلتر (داده و refresh و لینک)، خلاصه پرداخت در پایین فیلتر و اکسل اختصاصی قبل جدول؛ نقش sales/mac/bazar و دیگران همان visibility قبلی؛ همه quick filters، کارشناس، تاریخ و پرداخت مجاز، انتخاب‌ها و URL، ستون‌ها، چاپ/خروجی‌های موجود و modal. طراحی فاز دو در حالت باز/بسته، RTL/LTR، روشن/تاریک و عرض‌های مختلف بدون تغییر باشد. نتیجه واقعی هر ردیف ثبت شود؛ عدم دسترسی به runtime فعلی مانع تأیید است. 6R-3 شروع نشده است.


## ۱۰. Phase 6R-3 — Bazar compatibility implementation

6R-2: user reports 217 tests in 37.432s, OK; explicit request to begin 6R-3. Separate browser/live acceptance not supplied. Baseline 3e845028f552c3c58c904d5310fa9b89cd5a3b5c; parent a0e2845fe131729cb432f440459308b18c274a75.

| ردیف | تغییر / شواهد | وضعیت |
|---|---|---|
| B-01–06 | حالت‌های قدیمی all, not_complete, sales_admin, dependent, bazar_user, is_wh, is_trade با همان اجتماع گروه‌های سابق و بدون گزینه تکراری، در state جدید؛ برچسب و توضیح دو زبانه بدون اثر بر نتایج. q-only قدیمی بدون تغییر؛ انتخاب جدید اعتبارسنجی و پیش از ORM حذف می‌شود | IMPLEMENTED AS NO-OP / USER DECISION AND RUNTIME PENDING |
| B-07 | جدول، تعریف ستون، رندر، صفحه‌بندی، مودال و export بدون تغییر | SOURCE UNCHANGED / LIVE PENDING |
| B-08 | شروط جدید، تاریخ، saved و facet حفظ؛ legacy metadata ذخیره می‌شود، شمارش آن را پس از اعتبارسنجی حذف می‌کند | TEST ADDED / PENDING |
| B-09 | مسیرهای انتخاب و ثبت خرید بدون تغییر | REGRESSION PENDING |

تصمیم محافظه‌کارانه: چون مبنا هیچ predicate برای q نداشت، حالت‌های compatibility بدون اثر روی نتایج بازگردانده شدند؛ تأیید صریح کاربر برای این انتخاب هنوز لازم است. به هیچ عنوان نگاشت حدسی به coverage یا مدل Order انجام نشده است. در صورت درخواست عملکرد واقعی، تعریف تجاری مستقل تصویب شود. تست مرورگر و Django اجرا نشده‌اند.

```bash
python manage.py test order.test_unified_bazar_filters core.test_saved_bazar_filters order.test_bazar_facets
python manage.py test order.test_order_list_access order.test_order_list_access_orm order.test_unified_order_experts_orm order.test_unified_forecast_filters_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_trade_order_excel order.test_trade_order_excel_orm order.test_order_query_architecture order.test_order_list_render_performance order.test_order_legacy_parity core.test_unified_filters core.test_saved_filters core.test_saved_bazar_filters core.test_saved_factor_filters order.test_unified_order_filters order.test_unified_bazar_filters order.test_order_facets order.test_bazar_facets factor.test_unified_factor_filters factor.test_legal_profile_print micmod_base.test_unified_quotation_filters micmod_base.test_legal_profile_print
```

Browser: tools/test_unified_simple_list_filters_browser.html؛ نقش‌های گروهی، لینک q مجاز و غیرمجاز، apply/discard/clear، refresh، saved و facet، تاریخ، native search، export/modal، RTL/LTR، تم و mobile. مسیر انتخاب خرید smoke test. 6R-4 شروع نشده است.


### 6R-3 corrective follow-up — saved policy snapshot

User-reported 22 tests / 6 errors (1.146s), 222 tests / 8 errors (33.888s). Shared root cause: saved-filter SimpleNamespace had no groups. Immutable exact group_names added at policy creation; Bazar recognizes snapshot and ORM users, with common modes only if membership metadata absent. No permission expansion or changes to query semantics. Two regression methods added; expected 24/224 tests on rerun. Runtime pending; 6R-4 remains blocked.


## ۱۱. Phase 6R-4 — Factor list corrective parity

User confirms all 6R-3 tests OK; actual time/count not provided, 24/224 expected from prior command. Parent 8cf12d516cbc583d3654aaf78431f40daf550b75. No separate live Bazar/no-op signoff recorded; explicit continuation accepted.

| ردیف | تغییر | وضعیت |
|---|---|---|
| F-01–10 | لینک‌های فروش و حسابداری به commitFields حالت legacy متصل شدند؛ یک draw، حفظ draft مستقل و q قدیمی، default حسابداری واضح، href و tooltip برای fallback؛ هیچ تغییر predicate یا scope | IMPLEMENTED / TEST PENDING |
| F-11–14 | جدول/رندر/چاپ/خروجی، saved/native/date/facet و دامنه marked بدون تغییر؛ انتخاب چاپ فقط پس از q پذیرفته‌شده | SOURCE PRESERVED / LIVE PENDING |
| F-W1–5 | هر پنج partial و شرط نقش عین مبنا، مستقل از workspace در همان موقعیت نسبی؛ wrapper مستقل، تست render واقعی content block | SOURCE VERIFIED / LIVE PENDING |
| F-W6 | forceFactorBox و اسکریپت کامنت‌شده مبنا حفظ | UNCHANGED |
| F-W7 | handler جمع قبل از initialize ثبت شد و debugger حذف؛ منطق قبلی index ثابت/صفحه جاری عمداً عوض نشده | TIMING FIX / AMOUNT SEMANTICS PENDING |

Scope difference q-only vs marked remains as before; no authorization expansion. Reported live widget disappearance not reproduced: verify installed SHA, role, computed layout, network and console. Browser fixture tools/test_unified_factor_filters_browser.html. Dedicated Django: python manage.py test factor.test_unified_factor_filters core.test_saved_factor_filters factor.test_legal_profile_print. Full regression same as 6R-3 with two new methods (expected 226). No Django/browser runtime executed here. 6R-5 not started.


### 6R-4 corrective follow-up — superuser visibility expectation (2026-12-12)

User reports dedicated 42 tests / 1 failure (2.541s) and full 226 tests / 1 failure (27.997s), same uf6b-admin subtest. Pinned and current accounts_tag.has_group implementation matches: superuser passes every group check. Correct test expectation for five widgets plus forceFactorBox, preserving explicit group and user.pk=52 exception; toolbar still uses base_group. Diagnostic identifies failing widget. Production templates, APIs and permissions unchanged. Await rerun (42/226) and live acceptance before 6R-5.


## ۱۲. Phase 6R-5 — Quotation corrective parity

User confirms all 6R-4 tests OK and requests 6R-5. Parent 03543da506e29403fb946984295dc84518726bb1; prior expected 42/226, actual count/time and live UI signoff not separately supplied.

| ردیف | تغییر / شواهد | وضعیت |
|---|---|---|
| Q-01–04 | چهار q اصلی در state مشترک، quick و select یکپارچه، حفظ draft، URL و clear؛ metadata اعتبارسنجی شده و قبل از ORM حذف می‌شود | IMPLEMENTED / TEST PENDING |
| Q-05–06 | لینک‌های تاریخی خارج از منو، q ثابت و fallback navigation؛ trade q-only بدون تغییر و marked همچنان تقاطع مجاز | SOURCE PRESERVED / SCOPE REVIEW OPEN |
| Q-07–09 | نمای تأیید، ایجاد، گزارش کار و فرم تاریخ در نوار مستقل بعد از فیلترها؛ کد گزارش و modal/API دست‌نخورده | RENDER TEST ADDED / LIVE PENDING |
| Q-10–13 | تعریف ستون‌ها، رندر، استعلام، لینک ایجاد فاکتور، export و جستجو بدون تغییر | SOURCE PRESERVED / LIVE PENDING |
| Q-14 | q پذیرفته‌شده برای چاپ، پاک‌کردن انتخاب فقط بعد از تغییر موفق mode؛ backend بدون تغییر | BROWSER ACCEPTANCE PENDING |
| Q-15 | چهار شرط جدید حفظ؛ تاریخ جدید/saved/facets به 6C-2 موکول شده | PRESERVED |

Django: python manage.py test micmod_base.test_unified_quotation_filters micmod_base.test_legal_profile_print; full regression previous suite + 3 methods (expected 229). Browser fixture tools/test_unified_quotation_filters_browser.html served locally over HTTP, plus real role/RTL/LTR/report modal/row inquiry/create/approval/print/export smoke checks. No runtime execution here. 6R-6 remains gated.


### 6R-5 corrective follow-up — legacy not_over expression typing (2026-12-12)

User reports dedicated 33 tests / 1 error (0.549s), full 229 / 1 error (33.617s). Existing manager not_over Coalesce mixes FloatField and IntegerField; verified unchanged from pinned source. Correct output types only (FloatField / BigIntegerField with corresponding zero fallback), preserve exact SUM paths, joins, scope, workflow states and strict >. Frozen list reference and failing test retained. Added one boundary regression method for fractional, equal, over, null/zero and missing-invoice quantities through both request paths. Historical join multiplicity not redesigned. Expected rerun 34/230; no migration; no other page code modified; shared manager branch change disclosed. 6R-6 remains gated.


## ۱۳. Phase 6R-6 — Regression package

User confirms all 6R-5 tests OK after 59b40f02d7cd3ca5e1ccec01899a499872fb2c14 (expected 34/230; no actual count/time). Source comparison at pinned baseline confirms Bazar/Factor/Quotation column definitions and customize_row unchanged, except earlier Bazar initial sort direction typo des corrected to desc. Five cross-page Django tests and six-fixture runner added. All earlier tests retained; expected 235. Evidence matrix and unresolved policy decisions: [live acceptance record](UNIFIED_FILTER_PHASE_6R_ACCEPTANCE.md). No production source changed. Django and real portal browser acceptance not executed here; 6R-7 pending. Historical matrix status lines describe their original phase, not fresh execution results.


### Phase 6R-6 — browser evidence correction (2026-12-12)
User-provided reports for 61bfe6eacd3be6f476105e7745f8cb4d3ca2f80a: Django 235/235 PASS (32.818s), dedicated 5/5 PASS (0.683s). Playwright installed; bundled Chromium download returned CDN location restriction HTTP 403; initial browser run BLOCKED. Existing Chrome executable successfully launched, completing all six fixtures. Results: Order 27/0, Bazar/simple 14/2, Factor 7/2, Quotation 5/0, Saved 6/0 (passed/failed), facet controller PASS; no page errors. Order and Saved runner FAIL were incorrect expected counts (30 and 7 instead of 27 and 6). Order's optional expert deep-link branch is not included in default URL count. Bazar and Factor fixture assertions used .uof-workspace rather than actual .uf-workspace, stopping the initial toggle sequence and making a later collapse check dependent on that failed sequence. Correct the selectors and independently establish a collapsed starting state; assert summary visibility before and after clear, no extra draw, and preserve all existing scenarios. Runner keeps exact count and zero-failure requirements, adds explicit count-mismatch diagnostics. Expected 63 individual scenarios plus facet-controller suite. Only test harness/docs changed, no production JS/CSS/Django logic. Browser rerun on installed Chrome and live portal acceptance still required; no fresh PASS claimed. 6R-7 remains gated.


### Phase 6R-6 — successful browser rerun (2026-12-12)
User-provided browser-only report at SHA 941f50d1ac046f3cdaa84d89683c7ac9b5cf4344, timestamp 2026-12-12T13:30:50.976246+00:00: browser PASS, all six fixtures PASS, Order 27/0, Bazar/simple 16/0, Factor 9/0, Quotation 5/0, Saved 6/0 (passed/failed), facet controller PASS; errors arrays empty throughout. Total 63/63 named scenarios plus the independent facet suite. Installed Chrome executable used; no live portal acceptance. Django NOT_RUN in this browser report; the earlier 235/235 and dedicated 5/5 PASS at 61bfe6eacd3be6f476105e7745f8cb4d3ca2f80a remain the recorded evidence, as only fixtures/runner/docs changed. Automated 6R-6 gate passed; live acceptance for all four pages and outstanding decisions remain open, not inferred from fixtures. 6R-7 not started. Documentation-only evidence update.


### Phase 6R-7 — explicit acceptance and permanent rollout gate (2026-12-12)
User explicitly confirmed all 14 items in the Phase 6R-6 practical acceptance checklist and requested Phase 6R-7. The signoff covers the four pages and shared controls, as enumerated in the acceptance record. Prior evidence: 235/235 Django (32.818s), 5/5 dedicated (0.683s) at 61bfe6e; 63/63 browser plus facet suite at 941f50d. No independent live session, deployed SHA, per-role sample IDs or granular device/theme test log was supplied; do not infer them. Record acceptance as user-reported, not independently reproduced. Historical Bazar q no-op preserved and accepted in the existing UI as presented, not authorization for new predicates; Factor/Quotation scope differences, historical aggregate multiplicity, fixed-index amount calculation and formal HTTP benchmark remain separately tracked. No new business-rule or security policy approval inferred. Permanent workflow: [rollout gate](UNIFIED_FILTER_ROLLOUT_GATE.md), [record template](UNIFIED_FILTER_PAGE_ACCEPTANCE_TEMPLATE.json), tools/check_unified_filter_acceptance.py. Future pages require inventory before coding, both automated reports at same candidate revision and explicit live signoff, no silent exceptions. 6R-7 implementation is policy/test tooling only; no application, dependency, migration or main changes. The new checker has dedicated stdlib tests; execution in user checkout is pending. Next development step 6C-2 after confirmation of this tooling; not implemented here.
