# پذیرش A1.3c — انتقال هشدار و provenance به تاریخچه
2026-12-19؛ A1.3b test و UI با تأیید جداگانه کاربر بسته شده. A1.3c کد پیاده، ۵۳ pure PASS، چهار Django integration NOT RUN؛ پذیرش باز. 
**صفحه/کنترل جدید ندارد.** در Preview و بخش diagnostics تاریخچه موجود فقط پیام هشدار conditional با تعداد warning record (نه تعداد روز/سفارش) اضافه شده؛ UI مدیریت تقویم A1.4. از linked policy منتشرشده عملیاتی تا پذیرش کامل و مجوز مستقل استفاده نکنید.

## C-01 — تست غیر UI قرارداد نسخه و تاریخچه
- environment: Ubuntu Docker ایزوله، branch feature/workflow-scheduling-engine؛ بررسی SHA و اتصال test DB اختصاصی test_portal_test. هیچ حذف portal_test، volume یا seed/publish/refresh واقعی.
- `dc exec web python -m unittest workflow.test_scheduling_coverage_values workflow.test_scheduling_coverage workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values order.test_scheduling_business_rules -v`؛ انتظار ۵۳ PASS.
- `dc exec web python manage.py test workflow.test_scheduling_coverage_values order.test_scheduling_calendar_history --keepdb -v 2`؛ fixture مصنوعی TestCase شامل تقویم با dataset دور، clone/link، publication در test DB فقط، سفارش، GIO و packing آزمایشی. هیچ داده در DB مرورگر ساخته نمی‌شود.
- معیار: legacy version 2 و JSON/fingerprint موجود؛ تاریخچه linked engine 3 و exact policy_snapshot.central_calendars، context_snapshot.result.calendar_coverage، duration_components و calculation_details؛ اولین رسید از snapshot ذخیره‌شده و steps محفوظ، initial و revision پیشین ثابت، اعلامی/واقعی اولویت، no extra queue/write در preview و history GET، map ناسازگار رد؛ actual warning خالی. labels کامل keepdb/clean و check/schema plan در OPERATIONS. pure PASS (assistant)؛ ORM/PG NOT RUN.

## C-02 — Preview در صفحه موجود
- URL: `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/`؛ نقش superuser آزمایشی یا workflow.view_workflowschedulepolicy + workflow.view_workflowforecast + order.view_order/order.view_packing و object scope. فقط portal_test ایزوله، schema 0016 اعمال شده؛ Draft غیرفعال workflow order/packing و سند کاملاً مصنوعی. linked fixture فقط اگر از قبل فراهم و مجاز است؛ در نبود آن از تست C-01 استفاده و این سناریو را BLOCKED گزارش کنید، هیچ linked policy یا نسخه جدیدی برای UI publish نکنید، seed/refresh/ارتقای سفارش واقعی ممنوع.
- ورود به فهرست `/workflow/scheduling/`، انتخاب لینک Draft؛ در بالای جزئیات فیلد «پیش‌نمایش روی شناسه سند واقعی»، ID سند مجاز، دکمه پیش‌نمایش (POST `/workflow/scheduling/<draft_id>/preview/`). تاریخ کامل، وضعیت، مقدار و source در جدول موجود. Legacy همان خروجی و بدون پیام جدید؛ linked gap/partial در مسیر محاسباتی باید پیام زرد فارسی «پوشش تقویم مسیرهای محاسباتی ناقص یا نامشخص است» (انگلیسی "Calendar coverage for calculated routes is partial or unknown") و count نشان دهد، تاریخ دارای پوشش ناقص محاسباتی provisional؛ تاریخ declared/actual تغییر نمی‌کند. صفر/none/full/no warnings پیام ندارد. تکرار Preview نباید سند، policy یا queue/history بسازد.
- منفی: ID خالی، نامعتبر یا خارج از scope رد 403/404 یا خطای فرم مطابق رفتار قبل؛ viewer بدون view_workflowforecast دسترسی ندارد. RTL/LTR، موبایل با جدول scrollable، بدون تغییر ستون/تراز و بدون خطای JS/500. وضعیت NOT RUN/BLOCKED اگر fixture نیست.

## C-03 — تاریخچه موجود (read-only)
- URL: `http://127.0.0.1:1000/workflow/scheduling/history/order/<order_id>/?milestone=complete_receipt&revision=<revision>` یا `/workflow/scheduling/history/packing/<packing_id>/?milestone=complete_receipt&revision=<revision>` با همان base URL. نقش workflow.view_workflowforecast + order.view_order/order.view_packing و object scope. از فقط fixture موجود مجاز استفاده کنید؛ اگر linked revision موجود نیست، ایجاد history عملیاتی مجاز نیست، C-01 نتیجه فنی را می‌دهد و linked browser BLOCKED می‌ماند.
- از گزینه «نقطه عطف» رسید کامل و سپس «اولین رسید» یا ورود به حمل را انتخاب و «نمایش تاریخچه» بزنید. روی شماره revision قدیمی و جدید کلیک کنید. نسخه انتخابی، تاریخ اولیه/محاسباتی/اعلامی/واقعی/مؤثر، مدت‌ها، مراحل، جدول shipment و diagnostics باید از همان snapshot باشد. Legacy یا actual-only پیام جدید ندارد؛ linked warned در diagnostics موجود پیام فارسی/انگلیسی coverage نسبت داده‌شده فقط به محاسبات را نشان دهد؛ count تعداد warning record. برای first receipt linked، مراحل منتخب محاسباتی باید موجود و در actual first receipt obsolete steps نمایش داده نشوند. ثبت یا محاسبه جدید با GET/refresh مرورگر ممنوع.
- منفی: revision یا milestone نامعتبر 404، کاربر فاقد مجوز 403؛ لینک قدیمی و صفحه‌بندی حفظ. فارسی و انگلیسی، desktop/mobile بدون هم‌پوشانی. وضعیت NOT RUN/BLOCKED اگر fixture نیست.

## C-04 — عدم‌رگرسیون تنظیمات Legacy
- `http://127.0.0.1:1000/workflow/scheduling/` و `/workflow/scheduling/<draft_id>/` و فرم‌ها `/workflow/scheduling/<draft_id>/edit/calendar/`، `/workflow/scheduling/<draft_id>/edit/exception/`، `/workflow/scheduling/<draft_id>/edit/stage/`؛ role دارای view/add/change مربوط به Draft غیرفعال. همان Draft QA قبلی یا fixture ایمن A1.3a، نه Publish/refresh.
- فهرست، فیلتر/صفحه‌بندی، پنج جدول سربرگ وسط‌چین، توضیح مسیرها ثابت. تقویم با code یکتا/timezone انتخابی، exception از انتخابگر شمسی و تیک روز کاری، stage help elapsed/restart/overdue. ذخیره فقط در Draft مصنوعی، redirect و refresh، مقدار تکراری رد؛ direct write توسط viewer/Published 403. هیچ ظاهر جدید جز message C-02/C-03. RTL/LTR، موبایل و خطاهای فرم بررسی شوند. وضعیت NOT RUN.
 
Gate: اعلام PASS/FAIL/BLOCKED/N/A با علت و تصمیم صریح، raw counts/skip و نتیجه دو run DB؛ A1.4 فقط پس از پذیرش و طراحی مستقل. اگر fixture linked مرورگر نیست درخواست publish یا refresh نکنید؛ آزمون رندر Django تقویم و history مصنوعی در C-01 به صورت ایزوله است و تصمیم پذیرش استثنای مرورگر به کاربر واگذار می‌شود.


## نتیجه جزئی پذیرش — 2026-12-20
- T08 (پیش‌نمایش رسید واقعی) PASS به گزارش کاربر؛ این تأیید جایگزین تست تاریخچه، no-write یا رگرسیون کامل نیست. T09/T10 و Gate فنی/عملی باز هستند.
- اصلاح عدم‌رگرسیون لینک پکینگ لیست سفارش‌ها به Quick Packing و راهنمای پذیرش مستقل: [ORDER_LIST_FIX](../../order/ORDER_LIST_FIX.md). پذیرش لینک‌ها پس از اصلاح هنوز باز است.


## نتیجه تکمیلی پذیرش — 2026-12-20
- T09 automated: کاربر موفقیت مجموعه `order.test_scheduling_calendar_history` (۴ تست تعریف‌شده) را اعلام کرد؛ raw log/count/skip دریافت نشده. بررسی تاریخچه دو سفارش آزمایشی Total: 0؛ آزمون مرورگری مقایسه revisionها BLOCKED به دلیل نبود fixture، نه FAIL. تست Django دارای داده مصنوعی legacy/linked و رندر تاریخچه است. جایگزینی تست مرورگری با این شواهد نیازمند تأیید صریح کاربر است؛ publish یا refresh عملیاتی برای ساخت تاریخچه ممنوع.
- T10: کاربر نتیجه مطابق انتظار را اعلام کرد؛ کنترل قبل/بعد تعداد رکوردهای forecast/step/anchor/queue/policy طبق دستور انجام شد. اعداد خام دریافت نشده؛ این کنترل به‌تنهایی تغییر محتوای رکورد موجود را اثبات نمی‌کند.
- Quick Packing link: کاربر اصلاح لینک را تأیید کرد؛ نتیجه مستقل هر نقش و خروجی ۵ تست اختصاصی دریافت نشده.
- Gate پایانی: suite یکسان keepdb و clean شامل ۵ تست لینک، check/makemigrations/migrate --plan، raw counts/skip، و تصمیم صریح درباره استثنای مرورگری T09. A1.4 هنوز باز نشده است.


## 2026-12-22 — Phase 0 decision

Owner reported all instructed A1.3c tests successful and explicitly accepted Phase 0. T09 browser acceptance is waived by the owner for this increment; its automated test is accepted instead. Audit on portal_test: PostgreSQL 19.0, nine guard tables checked, 0 pending/retrying/delayed jobs, 0 current forecasts, missing effective order and packing policies. The command exited with Scheduling deployment checks failed. This is NOT a passed deployment audit and does not authorize activating scheduling. Phase 1A may proceed independently; no policy publication or forecast generation is authorized by this decision.
