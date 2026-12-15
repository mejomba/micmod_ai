# Phase 6D-1 — ممیزی اولیه محصولات و موجودی کالا

تاریخ: 2026-12-14 | وضعیت: EXTENDED SOURCE AUDIT + BASELINE AUTOMATED PASS / POLICY DECISIONS AND REMAINING LIVE/SECURITY CHECKS PENDING.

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

## ۵. تکمیل ممیزی سورس و مرجع main (2026-12-14)

مقایسه مستقل main به SHA `3d1db3d52241aa089761ddb5ed74b7f052a11b49` با مرجع ثابت انجام شد (شاخه‌ها diverged، merge base `3e845028f552c3c58c904d5310fa9b89cd5a3b5c`). قالب sku_list، کلاس SkuListDataTableView، CustomAjaxDataTable، SkuListView، ItemListUpdate، ItemViewSet، ajax_update_from_sepidar، متدهای free_qty_dict/qty_str/reserved_count_in_portal و ItemStockSummary در بخش‌های مقایسه‌شده یکسان‌اند. تفاوت‌های مشروع زیر به inventory اضافه می‌شوند، بدون merge یا cherry-pick خودکار:
- main در order/views.py::portal_reserve_ برای WhReserve مقدار is_reserve فاکتور را ارسال می‌کند و قالب portal_reserve.html نشان «رزرو» را کنار فاکتور می‌گذارد.
- main در extra_data/urls.py و views.py خروجی login_required به نام export_negative_portal_reserve دارد؛ فقط Item.free_qty_dict، هر انبار با free<0، SKU، Part Number، کد/نام انبار، سپیدار، رزرو=sepidar-free، free، ترتیب منفی‌ترین اول، XLSX. هیچ تماس این endpoint در تست مجاز نیست.
- main در Item.price به جای آخرین تاریخ به‌روزرسانی، بیشترین price را انتخاب می‌کند؛ مرتبط با استعلام و خارج از مهاجرت فیلتر. هنگام ادغام نباید این تغییر overwrite شود.

### قرارداد نقش/جستجو و ریسک‌های دقیق

| سطح | یافته سورس | اقدام قبل از تغییر |
|---|---|---|
| Item scope | Item.objects=BaseManager(is_public=True). get_access_object پس از خواندن گروه‌ها برای public یا superuser همان objects.all() می‌دهد؛ get_queryset حذف‌شده‌ها را exclude می‌کند | scope کاتالوگ فعلی برای کاربران احراز هویت‌شده؛ public به معنی اجازه ناشناس نیست |
| UI technical_admin / CEO | accounts_tag.has_group برای superuser همیشه true؛ قالب کنترل‌های دو گروه را جدا می‌سازد | همان affordance، بدون اتکا به UI به عنوان مجوز API |
| CEO native lookup | get_column_defs برای گروه واقعی CEO (نه صرف superuser) lookup پارت‌نامبر contains، گروه‌ها title exact و package exact را تنظیم می‌کند؛ class column_defs mutable است | fresh per-request definitions و تست درخواست‌های متوالی؛ هر تفاوت اصلاحی مستند شود |
| native + و pipe | core/views.py::_filter_queryset و tools/utils.py::build_column_filter؛ مثبت OR، منفی نیز OR بین ~Qها؛ تاریخ native date/date__range. split متوالی و تغییر نوع در جستجوی چندستونی نیاز به characterization دارد | عملگر منفی را حدسی AND نکنید؛ malformed/ترکیب‌ها را در test DB بررسی کنید |
| q package mode | get_initial_queryset هیچ predicate برای package_weight_percentage ندارد؛ get_column_defs برای mode سه ستون append و برای بعضی نقش‌ها slice می‌کند؛ baseline دقیق frozen شد | mode دارای تغییر schema جدول؛ حفظ reload/initialize یا بازسازی کنترل‌شده. نه predicate جدید |
| weight mode | weight_percentage property از آخرین وزن creator trade_user و wh_user و abs(round((wh-trade)/trade*100)) استفاده می‌کند؛ SQL اولیه گروه‌های admin را هم لحاظ می‌کند | مقایسه threshold 10 و ترتیب واقعی، داده null و صفر، چند وزن؛ عدم بازنویسی فرمول |
| authorization chain | _keenthemes/urls.py includeهای عادی؛ _keenthemes/settings.py AuthenticationMiddleware، CSRF، OTP، AllauthTwoFactor، History و IP restriction؛ core/middleware.py IP restriction برای کاربر authenticated، نه guard نقش؛ UserRoleMiddleware در settings کامنت است | در سورس بررسی‌شده guard عمومی نقش روی routeهای مورد نظر پیدا نشد؛ رفتار واقعی middleware/deployment هنوز نیازمند تست ایزوله |
| cost/metadata | CustomAjaxDataTable.get، avg/count/pk_values را روی کل queryset بعد از prepare_queryset می‌سازد؛ get_column_defs چهار ستون هزینه را برای superuser/total_admin اضافه می‌کند؛ inquiry_detail تمام فیلدهای concrete را می‌خواند | بررسی scope داده هزینه و جزئیات مستقل از ستون؛ بدون تکثیر این داده‌ها در API جدید |
| bulk / sync / reserve | ItemListUpdate.post در body نقش را کنترل نمی‌کند؛ pkهای ارسالی روی Item.objects.filter. ajax_update_from_sepidar با GET side effect دارد. portal_reserve_ guard نقش صریح در body/route ندارد. مودال فقط کارشناس، تعداد، فاکتور را render می‌کند؛ row_index کامنت است | نیاز به تعیین سیاست و تست رد درخواست غیرمجاز؛ هیچ درخواست زنده/عملیات write انجام نشده است. عدم گسترش؛ 6D-2 نباید مسیر mutation را به فیلتر جدید وصل کند |
| shop | ItemViewSet دارای IsAuthenticated و HasShopPermission، فقط GET؛ stock-free-quantity با shop_zero/limit/min اعمال می‌شود | کاملاً خارج از migration؛ الگوریتم shop جایگزین موجودی پرتال نیست |

### ردیف‌های تکمیلی (PENDING)

| ID | قبل / قابلیت | مرجع و نقش | معیار حفظ |
|---|---|---|---|
| P-23 | تفکیک public catalog و حذف soft-deleted | Item/BaseManager؛ کاربران مجاز صفحه | شناسه‌ها و عدم افزایش scope؛ no anonymous marked API |
| P-24 | جستجوی OR مثبت و OR منفی و date native | tools/utils.py و CustomAjaxDataTable، lookupهای CEO/عمومی | مقایسه Q و نتایج چندستونی؛ تغییر معنای منفی فقط با تصویب |
| P-25 | حالت پکیج و تغییر ستون‌های پویا طبق نقش | get_column_defs و customize_row | frozen column definitions و initialize در mode/role؛ بدون جابه‌جایی جستجو |
| P-26 | snapshot avg/count/pk_values بعد از prepare_queryset | core/views.py CustomAjaxDataTable.get؛ نمایش CEO | تطبیق کل نتایج و stale/fail؛ bulk جدا و بدون اجرای واقعی |
| P-27 | نشان رزرو فاکتور در مودال (main جدید) | order/views.py و portal_reserve.html در main pinned | حفظ نشان/مقدار is_reserve، بدون گسترش دسترسی |
| P-28 | XLSX موجودی آزاد منفی (main جدید) | extra_data:export_negative_portal_reserve، login_required | حفظ free_qty_dict و ترتیب/ستون‌ها/skip non-dict؛ تست mock در زمان integration |
| P-29 | Item.price از بیشترین price در main جدید | extra_data/models.py::Item.price | عدم overwrite در merge؛ استعلام خارج از 6D |
| P-30 | API shop، lookup کالا، وزن/پکیج و روابط کالا | extra_data: item router/item_list.json/sku.view-related/item_weight.list.datatable/item_package.datatable؛ inquiry item lists | عدم opt-in ناخواسته یا تغییر محاسبات/فرم‌ها |

### Inventory مستقل صفحات رسیدها (PENDING؛ مرحله جدا)

ReceiptList و ReceiptDetailList هر دو LoginRequiredMixin + generic.ListView، HTML server-rendered و DataTables client-side با assets/js/pages/datatables.init.js، نه CustomAjaxDataTable. نمی‌توان همان adapter server-side را بدون بررسی روی آن‌ها نصب کرد. اولویت 6D، لیست اصلی SKU که موجودی را نمایش می‌دهد؛ Receipt و ReceiptDetail به عنوان زیرفاز مستقل بعد از پذیرش SKU و بررسی نیاز کاربر باقی می‌مانند. فرم‌ها و workflow خارج از تغییر.

| ID | صفحه / قابلیت | قبل | معیار |
|---|---|---|---|
| R-01 | Receipt list / scope | Receipt.objects، BaseModel، ordering id، login required | ثبت شناسه‌های مبنا و دسترسی؛ بدون scope جدید |
| R-02 | Receipt columns | register_date شمسی، pack_number، sepidar_code، description، stock_id | همان مقادیر و ترجمه |
| R-03 | Receipt action | لینک تاریخ به receipt.update | حفظ مقصد و فرم |
| R-04 | Receipt native | DataTables client-side، copy/excel/pdf/colvis، search/sort/page | حفظ export، column visibility و معنای تاریخ |
| R-05 | Receipt lookup API | receipt_list_json GET q=pack_number icontains | مستقل، بدون تغییر wire |
| RD-01 | ReceiptDetail list / scope | مدل ReceiptDetail، ordering id، login required | همان شناسه و نقش |
| RD-02 | ReceiptDetail columns | receipt_id (عنوان item در مبنا)، quantity، batch_count، item_in_batch، active yesno | حفظ معنای فعلی؛ عدم تغییر عنوان/مقدار بدون تصمیم |
| RD-03 | ReceiptDetail link | receipt.update از receipt_id | حفظ مسیر |
| RD-04 | ReceiptDetail native | همان datatables.init.js | حفظ search/sort/page/export/colvis |
| RD-05 | lifecycle | post_save در ReceiptDetail رکوردهای قبلی همان sku را inactive می‌کند | هیچ ذخیره یا اجرای signal عملیاتی از فیلتر؛ تست ایزوله |

## ۶. پیاده‌سازی تست‌های مرجع 6D-1

`inquiry/test_unified_sku_legacy_reference.py`: snapshot مستقل column_defs و get_column_defs از سورس ثابت پیش از مهاجرت. فقط تست؛ هیچ import تولیدی.
`inquiry/test_unified_sku_legacy_contract.py`: 12 تست (5 presentation/search، 4 stock mocked، 3 ORM). مسیرهای جدا، ستون‌ها در 5 mode × 6 وضعیت نقش، اندازه صفحه و عملگرهای جستجو، موجودی تفکیکی و منفی، نبود stock، upsert و cache miss شبیه‌سازی‌شده، نمایش مودال رزرو، scope حذف نرم، qهای قدیمی و ترتیب موجودی با داده ساختگی. تست frozen ستون‌ها با نسخه مستقل copy هر request اجرا می‌شود؛ نشت mutable class state هنوز تست/رفع نشده. وزن خام SQL، initialize واقعی، HTTP role denial، آمار و عملیات گروهی، modal data، receipt runtime و تست‌های main-only بعدی هنوز لازم‌اند. هیچ رفتار ناامن به عنوان شرط موفقیت مجوز پذیرفته نشده است.

```powershell
python manage.py test inquiry.test_unified_sku_legacy_contract
python tools/run_unified_filter_6r_regression.py --suite django --report 6r-django-local.json
python -m unittest tools.test_unified_filter_acceptance -v
```

انتظار 12 تست اختصاصی، 259 Django مجموع (247+12)، 16 tooling، 92 browser + Facet / 64 matrix بدون تغییر. تست‌ها در محیط دستیار اجرا نشده‌اند؛ گزارش واقعی لازم است. فاز قبلی 6UX بسته باقی می‌ماند.

## ۷. برنامه و دروازه 6D-2

- 6D-1: ممیزی سورس و baseline tests نوشته شد؛ اجرای baseline، شناسایی نسخه نصب‌شده و تصمیم دسترسی/معنای فیلترهای موجودی باقی.
- 6D-2: backend read-only برای SKU با allowlist و marker صفحه مستقل، نگه‌داشتن qهای تاریخی و scope، بدون تغییر endpoint mutation و بدون تعریف مجدد weight/package. ابتدا frozen baseline + role/initialize آزموده شود؛ هر تصمیم تجاری و امنیتی نیازمند تأیید مشخص. در صورت ابهام در access، rollout متوقف بماند.
- 6D-3: رابط مشترک 6UX/UX-29؛ تغییر schema جدول با reload کنترل‌شده و حفظ وضعیت مجاز؛ CEO widgets، سپیدار، export، فروریز و عملیات مستقل حفظ شوند.
- 6D-4: stock/reserve predicate فقط پس از تصویب معنای موجودی (تفکیک انبار/جمع، مثبت/صفر/منفی/ناموجود، freshness) و benchmark؛ از محاسبه N+1 همه کالاها در هر draw یا تماس مستقیم سپیدار برای Facet خودداری شود.
- 6D-5: saved/facet بعد از scope و performance؛ 6D-6: امنیت/عملکرد و تست جامع؛ 6D-7: gate و پذیرش کاربر. Receipt/ReceiptDetail زیرمسیر جدا با inventory بالا، نه بخشی از candidate SKU بدون تصمیم scope.
- موارد باز دسترسی: آیا چهار درصد هزینه و جزئیات مالی در API فقط برای نقش‌های فعلیِ مجازِ مشاهده ستون (total_admin/superuser) و/یا CEO مجازند؟ سیاست عملیات گروهی و sync چیست؟ آیا نمایش رزرو برای همه کاربران مجاز لیست کالا مطلوب است یا محدودتر؟ تغییر این سیاست‌ها از درخواست عمومی مهاجرت استنتاج نشود. بررسی تستی و تأیید پیش از تغییر رفتار.
- هیچ دستکاری main، production، مدل، migration، API، یا رزرو انجام نشد.

### 6D-1 — user-supplied baseline test evidence (2026-12-14)
Tested candidate `dd2a04cd949874cb6e9dbb10f6b587dc29272b5c`. User supplied Acceptance Tool 16/16 OK (0.008s), dedicated SKU legacy contract 12/12 OK (0.168s), and complete Django regression 259/259 OK (38.977s), test DB destroyed. Django report timestamp 2026-12-14T08:14:53.265491+00:00; requested_suite=django, status=PASS, returncode=0, matching git_before/git_after revision and tracked_clean=true; all 27 listed modules including inquiry.test_unified_sku_legacy_contract. Browser NOT_RUN in this report; no browser/live/security acceptance is inferred. No UI/application code was changed by 6D-1. Earlier 6UX gate remains closed at its own accepted revision. Baseline automated gate PASS; the outstanding policy decisions and live/HTTP/role checks in 6D audit remain explicit. No implementation or authorization change implied by passing these tests. Next: 6D-2 backend only after confirming the proposed boundaries; preserve legacy q, dynamic columns and native search; keep stock predicates, saved/facet and mutation changes out until their respective phases and approved policies. This evidence-only update does not relabel the tested SHA.

### Proposed 6D-2 boundaries (not approved yet)
- Introduce only a page-specific read-only opt-in validated backend for the SKU list, reusing the existing Registry contract. Keep legacy unmarked behavior and mandatory authorized catalog scope. Do not silently alter weight/package or native search semantics.
- No new cost/financial fields in the unified schema, no changes to the existing CEO bulk update, sync or reserve-detail endpoints, and no new grants. Existing authorization risks remain release blockers until separately resolved. A later policy change requires explicit approval of roles and endpoint behavior.
- Defer stock/reserve predicates and snapshot/freshness definition to 6D-4. Use the existing stock helpers as reference and preserve the main-only reserve badge and negative-free XLSX during integration. No separate stock formula.
- Receipt and ReceiptDetail remain independent sub-scopes; no migration in 6D-2. No model/migration/dependency or main changes.

### 6D-2 — approved backend implementation (2026-12-14)
User explicitly approved all seven proposed rules: preserve all legacy filters, columns, widgets and functions; no business/access policy changes; no CEO bulk or Sepidar sync changes; shared filter architecture; preserve stock/reserve helpers; resolve security risks independently before final acceptance; migrate Receipt/ReceiptDetail separately after SKU. 6D-1 automated PASS remains pinned to dd2a04cd949874cb6e9dbb10f6b587dc29272b5c. 6D-2 implements the staged SKU registry, validated read-only schema and bounded preview, using the existing legacy mode/order method and authorized Item scope. Existing DataTable and template remain unmarked and unconnected to new filters until integration; no new bulk IDs, cost data, reserve/stock rendering or external Sepidar refresh. See [6D-2 specification](UNIFIED_FILTER_PHASE_6D2_SPEC.md). Added 15 Django tests, expected total 274; existing 92 browser + Facet / 64 matrix / 16 tooling unchanged. Runtime verification pending; no claim of live acceptance or security resolution. No main, model, migration, business rule or UI changes.

### 6D-2 — user-supplied automated acceptance (2026-12-14)
Tested SHA `243ac478318e96833655dcca7873254c4312d6f3`. Dedicated 15/15 OK (0.890s), Django 274/274 OK (38.432s), tooling 16/16 OK (0.007s). Django report timestamp 2026-12-14T09:30:15.917615+00:00; clean tracked worktree before/after, same revision, suite django, status PASS, returncode 0, browser NOT_RUN. Isolated test database destroyed. No independent live/HTTP/browser acceptance inferred. Automated 6D-2 gate PASS; approved seven constraints remain in force. User requested continuation to 6D-3 after GitHub connection was restored.

### 6D-3 — SKU table integration and shared workspace (2026-12-15)
Implemented shared 6UX workspace on main SKU list, page adapter, role menu quick dropdown, ISO/dual calendar, URL state, native chips and retry, marked DataTables queryset with legacy scope and q, fresh column definitions, schema-mode reload with applied URL and one-shot draft, separate legacy controls, guarded current draw bulk snapshot. New unified predicates are read-only: marked responses contain no pk_values, only existing CEO/superuser aggregate widget metadata; bulk remains available on accepted unmarked requests, not on new combined filters until independent policy/security approval. No legacy mutation endpoint, stock formulas, receipt views or main changes. Package schema crossing resets native search/order/page as historical links did; unrelated unified draft preserved. Unsupported direct legacy q stays on legacy path. Saved/facets and stock predicates remain 6D-5/6D-4. New 10 Django + 10 offline browser scenarios, expected 284 Django, 102 browser + Facet and 80 visual combinations; 16 tooling unchanged. Tests pending in user environment; no claim of live verification. See [6D-3 spec](UNIFIED_FILTER_PHASE_6D3_SPEC.md). Existing security risks remain rollout blockers; no final acceptance implied.

### 6D-3R — shared disclosure and mobile layout correction (2026-12-15)
User-reported test evidence on `f0c663c2bde94cb5dbc39c8b3a33f1d31f400d6e`: dedicated 10/10 OK (0.402s), tooling 16/16 OK (0.008s); browser report timestamp 2026-12-15T06:56:31.770075Z, same clean tracked SHA before/after. All 102 functional scenarios and independent Facet Controller passed. Overall browser FAIL: SKU matrix 12/16, four 390x640 language/theme combinations failed on horizontal overflow of uf-1-created_from; other four matrices passed, total 76/80. Full 284 Django report and live signoff not supplied. User also noted absent personal filters; this remains intentional until 6D-5, not a feature regression.
Source review found that SKU template and fixture omitted unified-saved-filters.js, so shared UI used its bare fallback instead of mountDisclosure and missed uof-disclosure-workspace, uof-density-v2 and uof-shortcuts-v3. Reuse the existing shared module in SKU template and fixture without mounting its saved catalog or issuing saved API calls. Shared disclosure now owns compact/date-family sizing, shortcut placement and successful-Apply close behavior. This is a source-confirmed missing integration and plausible overflow cause; actual geometry and full regression still require local verification. Expanded existing SKU browser cases to assert the shared layout, absence of saved UI, date grouping, one pending draw and close after acceptance; extended existing template contract test to require shared script before SKU adapter without saved initialization. No assertion removed, no count reduction: expected 284 Django, 102 browser + Facet, 80 matrix, 16 tooling. No CSS override, stock/reserve predicate, authorization, backend, model, migration, main, saved API registration or business behavior changes. 6D-3R AWAITING TEST; 6D-4 gated on successful retest and approved stock semantics; saved/facets remain 6D-5. Retest commands in 6D-3 spec.

### 6D-3R — user-supplied automated acceptance (2026-12-15)
Tested candidate `7eaad9515070bae0cfc888da168861cd83b2e98e`. Dedicated SKU 10/10 OK (0.313s), tooling 16/16 OK (0.008s), full Django 284/284 OK (42.580s; 29 listed modules, test DB destroyed). Django report timestamp 2026-12-15T08:05:46.122682Z, status PASS, returncode 0. Browser report timestamp 2026-12-15T08:03:41.972501Z, status PASS: 102/102 named cases (31 Order, 22 Bazar, 14 Factor, 16 Quotation, 9 Saved, 10 SKU), independent Facet Controller PASS; five matrices 16/16 each, total 80/80, all calendarChecked=true and empty errors. Both reports record identical clean tracked SHA before/after. SKU 390x640 failures resolved in all four language/theme cases; desktop closed height 162 vs previous 196 in fixtures. Source integration correction supported by local isolated browser evidence, not independent live acceptance. 6D-3/3R AUTOMATED PASS; separate live checklist, approved stock semantics and benchmark prerequisites remain. Evidence-only update does not relabel old reports. Proposed next scope: [6D-4 design](UNIFIED_FILTER_PHASE_6D4_SPEC.md). No stock predicates, saved/facet registration, policy changes, merge or deployment in this update.

### 6D-4 — approved implementation candidate (2026-12-15)
User requested implementation after reviewing the seven rules; interpretation: approved proposed stock semantics, not waiver of the performance or security gates. Added six validated SKU fields in an optional shared Stock and reservation group, no saved/facet registration. Stable warehouse allowlist from Order.sepidar_wh_map; all aggregates include all represented warehouses in the existing payload; selected warehouse alone means represented row, unknown cannot be combined with numeric/reservation/any-negative conditions, any-negative always checks all represented warehouses. It is a single affirmative choice, not a second filter engine. Existing warehouse names are reused in both languages (English displays code), rather than inventing translations. Cache is read once per stock-filter draw/preview, shape/finite quantities validated, empty/malformed/unavailable fail closed; legacy cache has no independent completeness proof or timestamp. Clear stock conditions and load normal list for the existing refresh path; retry does not fetch Sepidar. No refresh/write from the stock predicate. No zero filling; zero-only rows not represented. Stock rows for accepted results reused by renderer; marked stock total is from evaluated rows rather than stale summary, while original ordering and unmarked total/display remain. Shared reservation source extraction retains legacy joins, duplicate multiplicity, overlap exclusion and clamp; grouped query uses correlated exclusion keyed by item/warehouse and two aggregate queries. Independent frozen query parity test added. PostgreSQL array-bound ID restriction, no per-item query or huge scalar parameter list; explicit protective cap 250,000 candidates / 2,000,000 snapshot warehouse rows (unmeasured, narrow conditions on limit error). Float arithmetic retained; no precision policy change. No persisted snapshot, new migration, business/access policy, mutation, Sepidar sync, main or receipts change.
Verification added 10 Django tests, 2 browser scenarios, full expected 294 Django / 104 browser + Facet / 80 visual / 16 tooling. Added tools/benchmark_unified_sku_stock.py for authorized queryset/count/page benchmark, requires valid cache in the executing process, no live API/write; reports query counts and p50/p95, not end-to-end HTTP/render, memory or SQL plan measurements. No actual Django, PostgreSQL, Chromium or representative workload executed by assistant; source diff review only. Candidate is AWAITING TEST / BENCHMARK, no production rollout approval, 6D-5 remains gated. Local commands below. Remaining release gates: benchmark with representative warm/cold data, explain plans/memory and real portal acceptance, role/security decisions and main-only features.

### 6D-4R — isolate shared Django cache mocks (2026-12-15)
User evidence at `3b97f20575256bdacc3cb20dcd37180fdbed63a8`: dedicated 10 run / 1 error (0.567s); full Django 294 run / 1 error (44.479s), report 2026-12-15T08:49:20.971131Z, returncode 1, same clean SHA before/after. Both failures are test_marked_table_reuses_evaluated_rows. Browser report 2026-12-15T08:32:07.977325Z PASS, same clean SHA, 104 named cases (SKU 12), 7 fixtures including independent Facet Controller, 80/80 visual combinations and no errors. Acceptance tooling 16/16 OK (0.008s). These results are evidence for the tested revision only. Source-confirmed test setup defect: both modules import the same django.core.cache.cache ConnectionProxy; nested patches to its get attribute overwrite the configured snapshot return value with a MagicMock, rejected by _snapshot(), and conflict during patch teardown. Patch the two module-local cache bindings independently and configure the snapshot mock's get return. Preserve original assertions and strengthen exact cache key, no renderer cache read/write, no per-item reserve or Sepidar fetch. Test-only change; no production implementation, permissions, formulas, migration or frontend changes. Counts unchanged: dedicated 10, full 294, browser 104 + Facet / 80 visual, tooling 16. Django retest pending, benchmark/live evidence not provided; 6D-5 remains gated. No claim of independent execution.

### 6D-4R — Django retest PASS; benchmark diagnosis pending (2026-12-15)
User supplied full Django runner PASS on `c221d2ff258332626979cd945c8a2c0b0526098b`, timestamp 2026-12-15T09:21:40.265192Z, returncode 0, all 30 listed modules including SKU stock regression, tracked_clean=true and same revision before/after; test DB destroyed. The excerpt says OK but omits the numerical Ran count (expected 294), so no independent count asserted. Earlier browser/tooling PASS remains pinned to 3b97f20575256bdacc3cb20dcd37180fdbed63a8. User's benchmark on DB named main returned BLOCKED / stock_unavailable / completed_samples=[]; no timings and no verified root cause. Settings use django_redis.cache.RedisCache. Added read-only diagnose() to existing benchmark tool to distinguish cache read error, missing/empty, invalid payload shape, invalid warehouse code/key or quantity, and valid shape; outputs only type/count/reason and advisory TTL, never values or identifiers. BLOCKED benchmark now includes exception source location (filename/function/line, no data) to distinguish snapshot and later calculation errors. No writes, refresh, Sepidar call, fallback to stale ItemStockSummary, or runtime changes. Run on a development/test environment: python manage.py shell -c "from tools.benchmark_unified_sku_stock import diagnose; diagnose()". If shape valid, run benchmark promptly; if missing, inspect shared cache settings or use existing normal-list refresh only in safe development environment. Current status Django PASS, performance gate still BLOCKED, no 6D-5 or live rollout approval. Diagnostic source not executed against user's Redis or database.
