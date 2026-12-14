# Phase 6D-1 — ممیزی اولیه محصولات و موجودی کالا

تاریخ: 2026-12-14 | وضعیت: INITIAL SOURCE AUDIT / INCOMPLETE INVENTORY / NO IMPLEMENTATION.

## ۱. مرجع و محدوده
- مرجع واقعی پیش از مهاجرت صفحه در شاخه feature/unified-filter-system: `e7b22278db1e06578f03435b580a184aa4d0b235`. این SHA قبل از هر تغییر 6D ثابت شده است. در صورت تفاوت نسخه نصب‌شده یا main با این مرجع، قبل از پیاده‌سازی تغییرات مشروع بعدی را بررسی و اضافه کنید.
- مرجع regression پذیرفته‌شده چهار صفحه: `df3df6b0ab4faf3e96b7a8f59528b9929b739919`. 6UX و UX-29 با 4/4 CLI محلی بسته شده‌اند.
- مرجع طراحی مستقل: [Phase 2](UNIFIED_FILTER_PHASE_2_UI_UX_SPEC.md) + [6UX/UX-29](UNIFIED_FILTER_PHASE_6UX_SPEC.md).
- فاز اولیه از لیست اصلی کالا شروع می‌شود: extra_data:sku.list → extra_data.views.SkuListView (LoginRequiredMixin) → extra_data/templates/extra_data/sku_list.html → inquiry:sku.list.datatable → inquiry.views.SkuListDataTableView (CustomAjaxDataTable). مدل Item در extra_data/models.py. این صفحه از پیش موجودی سپیدار و آزاد به تفکیک انبار را نمایش می‌دهد.
- inventory/urls.py مسیرهای receipt.list، receipt_detail.list، receipt.create/update و receipt_list.json را نشان می‌دهد. این مسیرها مستقل‌اند؛ هنوز از نظر قابلیت و UI ممیزی نشده‌اند. فعلاً تغییر در آن‌ها، فرم‌های کالا، ItemViewSet، فرآیند رزرو، استعلام یا حسابداری مجاز نیست. 6D-1 باید محدوده دقیق صفحات موجودی را پیش از کدنویسی نهایی کند.

## ۲. Inventory اولیه از سورس ثابت

همه ردیف‌ها PENDING (static findings, not runtime). این فهرست اولیه است؛ نقش‌های API/manager، فایل‌های مشترک، رفتار baseline با داده یکسان و موارد دیگر باید تکمیل شوند. قالب، مسیر و شماره خطوط نسبت به SHA مبناست.

| ID | قابلیت فعلی / قبل | سورس و شرط | هدف حفظ / آزمون |
|---|---|---|---|
| P-01 | حالت همه (q خالی)، scope Item.objects.get_access_object(user) | inquiry/views.py:226–286؛ SkuListView login required | همان شناسه‌ها در هر نقش، بدون گسترش scope |
| P-02 | کارشناس فروش q=sales_user | sku_list.html:27–41 technical_admin؛ فیلتر creator_user__groups__name | حفظ معنای q و URL و نقش |
| P-03 | تأیید نشده q=not_confirm | همان template؛ technical_confirm=False | همان رکوردها |
| P-04 | اختلاف وزن q=weight_percentage | SQL موجود برای وزن trade/wh، property weight_percentage >10، سپس queryset و order موجود | مرز 10، null، چند وزن، حذف‌شده، ترتیب واقعی؛ بدون بازتعریف |
| P-05 | اختلاف وزن پکیج q=package_weight_percentage | get_column_defs/customize_row؛ سه ستون اضافه، میانگین package2 و درصد نسبت به وزن کالا، هیچ شاخه فیلتر q متناظر در get_initial_queryset | حفظ حالت نمایش، نه فرض predicate؛ بررسی نیاز به reload ساختار جدول |
| P-06 | q=partnumber_diff | لینک کامنت؛ شاخه خواندن API سپیدار بدون predicate نهایی | فعال‌سازی یا تعریف جدید ممنوع بدون تأیید |
| P-07 | جستجوی ستون/عمومی، تاریخ، ترتیب و اندازه صفحه | SkuListDataTableView: show_date_filters/show_column_filters؛ 10/25/50/100/500، get_initial_order=[]، مجموع stock_summary نزولی | حفظ رفتار واقعی و ترتیب؛ مقایسه شناسه‌ها |
| P-08 | ستون‌های SKU عددی/پارت‌نامبر/parent/brand/sale_group/purchase_group/package/package2/date/sepidar id | column_defs و Cast(sku,IntegerField) | نگه‌داشتن نام wire، lookup و نوع، حالت null/داده ناسازگار |
| P-09 | وزن نهایی، بازرگانی و انبار؛ ستون‌های اختلاف در حالت پکیج | column_defs/customize_row | همان داده، اختلاف و نمایش |
| P-10 | ستون‌های چهار درصد هزینه | get_column_defs: superuser/total_admin؛ شاخه‌های slicing و append | snapshot ترتیب ستون‌ها در نقش‌های مجاز/غیرمجاز؛ جلوگیری از نشت |
| P-11 | جستجوی CEO با چهار ورودی part_number/sale_group/purchase_group/package | sku_list.html:49–84,185–228؛ get_column_defs تنظیم lookup؛ + و pipe | حفظ رفتار include/exclude، دقیق/contains، ترکیب و status_array؛ بدون حذف بلوک |
| P-12 | آمار avg چهار درصد هزینه، count و pk_values همه نتایج منطبق | core/views.py:CustomAjaxDataTable.get؛ sku_list.html:259–267 | مقایسه مقادیر و شناسه‌ها در همه صفحات، همگام با نتیجه پذیرفته‌شده |
| P-13 | ثبت گروهی kala/sea/air/express روی pk_values | CEO template:86–119,301–317؛ extra_data/views.py:ItemListUpdate.post | حفظ عملیات مستقل؛ بررسی مجوز سمت سرور و snapshot؛ هیچ درخواست write در تست واقعی |
| P-14 | به‌روزرسانی از سپیدار و ایجاد کالا | technical_admin template:42–45,150–176؛ extra_data:update_from_sepidar, sku.create | حفظ محل/نقش/عملیات، تست mock بدون تماس سپیدار |
| P-15 | لینک ویرایش SKU و duplicate item | customize_row؛ extra_data:sku.update, item/create/?object_id… | حفظ مقصد و مجوز؛ بدون ایجاد/ویرایش واقعی |
| P-16 | جزئیات فروریز ردیف | inquiry_detail_on_item_list.html → more_tags.inquiry_detail؛ فیلدهای concrete | حفظ تمام داده‌های مجاز؛ بررسی scope/اطلاعات مالی |
| P-17 | موجودی سپیدار هر انبار و جمع | SkuListDataTableView.qty_str؛ cache all_stock_quantity TTL=120، ItemStockSummary upsert | مقایسه داده cache گرم/سرد، انبارها و total_quantity؛ بدون write عملیاتی |
| P-18 | موجودی آزاد هر انبار | qty_str: sepidar_quantity - reserved_count_in_portal؛ zero stock رد می‌شود | حفظ منطق، مقدار منفی/صفر/ناموجود، تداخل انبار و رزرو |
| P-19 | فروریز/مودال جزئیات رزرو | sku_list.html:319–338؛ order:portal_reserve_ → OrderOrder، Order، WhReserve | حفظ لینک، فاکتور، ردیف، ایجادکننده، تعداد و رفتار مجاز؛ بررسی دسترسی و تطابق با عدد رزرو |
| P-20 | export/copy/csv/pdf/excel و وضعیت بارگذاری | sku_list.html:230–267 | حفظ عملکرد واقعی DataTables و دامنه export مبنا |
| P-21 | سرویس مدل Item.free_qty_dict() و Item.qty_str() | extra_data/models.py:394–477,773–812؛ تفاوت shape برگشتی dict و (0,0) در نبود stock | مرجع محاسبه موجودی؛ عدم تغییر منطق مشترک و عدم فرض shape یکنواخت |
| P-22 | تفکیک لیست اصلی از API/انتخاب کالا و رسیدها | extra_data/urls.py, inquiry/urls.py, inventory/urls.py | ثبت وابستگی‌ها و مرز opt-in؛ عدم تغییر سایر مصرف‌کننده‌ها |

## ۳. نکات باز / ریسک‌های قبل از توسعه

- P-05: q=package_weight_percentage صرفاً حالت ستون‌ها/نمایش به نظر می‌رسد؛ تغییر فوری q با Ajax مانند فاکتور بدون بررسی تغییر ساختار DataTables امن نیست. ابتدا قرارداد initialize، حالت header/native search و بازگشت از این mode را ثبت کنید.
- P-04: legacy SQL و property قدیمی با query/ترتیب بعدی ترکیب می‌شوند؛ نتیجه را با داده یکسان و نه تنها تعداد مقایسه کنید. هنوز refactor یا اصلاح رفتار مجاز نیست.
- P-11/P-13: status_array از POST با json.loads خوانده می‌شود و header search از CustomAjaxDataTable._filter_queryset با + و | عبور می‌کند. API update گروهی در بدنه خودش از PKهای ارسالی و Item.objects.filter استفاده می‌کند و کنترل نقش صریح در متد مشاهده نشد. بررسی middleware/permission/CSRF و scope واقعی اجباری است؛ صرف پنهان بودن UI برای CEO کافی نیست. این مشاهده سورس است، نه اثبات آسیب‌پذیری قابل بهره‌برداری. تا تعیین تکلیف، عملیات bulk را به فیلتر جدید متصل نکنید.
- P-10/P-16/P-19: scope واقعی جدول، فروریز همه فیلدهای concrete، آمار هزینه و مودال رزرو باید مستقل بررسی شود. portal_reserve_ در بدنه خوانده‌شده guard نقش صریح ندارد؛ middleware و مسیرهای دسترسی هنوز بررسی نشده‌اند. هیچ داده خارج از scope نباید به saved/facet یا export اضافه شود.
- P-17–21: ItemStockSummary و cache و محاسبات رزرو منبع واحد ظاهری یکسان نیستند. qty_str موجودی صفر را رد می‌کند؛ free_qty_dict نیز همین رفتار را دارد و در نبود موجودی tuple برمی‌گرداند. تابع reserved_count_in_portal مقدار منفی رزرو را صفر می‌کند؛ مودال WhReserve را نیز جدا می‌خواند. قبل از تعریف فیلتر موجودی آزاد/رزرو منفی، قرارداد فعلی را با داده ساختگی بررسی کنید؛ فرمول تازه یا استفاده از HTML نمایش به عنوان predicate ممنوع. cache miss می‌تواند تماس سپیدار و upsert ایجاد کند؛ تست باید mock و isolated باشد.
- get_column_defs برای CEO self.column_defs را تغییر می‌دهد؛ بررسی state مشترک میان نقش‌ها و درخواست‌های متوالی لازم است. شرط دسترسی و رفتار slicing ستون‌ها را حدس نزنید.
- موارد قدیمی 6R/Phase 5 همچنان مستند و جدا هستند.

## ۴. ادامه 6D-1 و آزمون‌های مورد نیاز

1. بررسی تکمیلی BaseManager.get_access_object، middleware و decoratorها، قرارداد ساختار DataTables و build_column_filter، تمام قالب‌های مربوط به مودال/جزئیات و مصرف‌کننده‌های موجودی؛ تکمیل scope رسیدهای انبار و صفحات مجاور.
2. ثبت inventory تفکیکی هر صفحه و قابلیت‌های مستقل با نقش/شرط/رفتار/معیار قبل و بعد. در صورت نیاز تغییر قواعد تجاری یا مجوز، تصمیم صریح کاربر قبل از اجرا.
3. ثبت test plan قبل از کدنویسی: ORM/HTTP نقش و شناسه‌های baseline، q و ستون‌های پویا، جستجوی + و |، native date/paging/sort/export، آمار و pk_values، bulk mock، cache miss/hit و موجودی چند انبار، مودال و نقش غیرمجاز، صفر/منفی/ناموجود. هیچ تماس live با سپیدار و هیچ write روی داده واقعی.
4. طراحی opt-in بر اساس Registry/State/adapter مشترک، quick selector UX-29 و saved/facet فقط پس از اثبات scope و performance؛ حفظ ویجت‌ها و عملیات مستقل. افزودن تست اختصاصی به runner، بدون کاهش 247/92+Facet/64/16 فعلی.
5. این ثبت صرفاً شروع ممیزی است؛ 6D-2 یا هیچ تغییر production اجرا نشده است. وضعیت PENDING برای تمام ردیف‌های جدید تا تکمیل بررسی و اجرای تست.

