# PH1C-RELEASE-CLOSEOUT-01 — برنامهٔ ادغام ایزوله

**NOT RUN — OWNER EXECUTION REQUIRED**. این سند برنامهٔ پیشنهادی است. هیچ محیطی ایجاد و هیچ ادغامی اجرا نشده است. ابتدا [فهرست checkpoint](ACTIVE_TASK.md#ph1c-release-closeout-01) و [شواهد مالک](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-closeout-01) را بازبینی کنید. ایجاد commit، تأیید دامنه، تمرین ادغام، ادغام واقعی به `mejomba_dev`، انتقال مالک به `main` و انتشار production مجوزهای جداگانه دارند.

## دامنهٔ نیازمند تأیید مالک

مراجع محلی و GitHub در 2026-12-24 برای حساب `mejomba` بررسی شدند. feature در `ff7181cae3d8cefacaf2e11a667b6ce753bf996e`، مقصد در `d9819c5c879f83658acce240e6de95c9597a61f5` و مبنا در `86cff18b392114f9f82509deab9ca3396bd0c1ba` هستند. شاخهٔ feature دارای ۱۰۰ commit اختصاصی با ۲۵۳ مسیر تغییر یافته و مقصد دارای ۱۹۸ commit اختصاصی است. جدول، ترتیب زمانی تمام commitهای feature را تا checkpoint قبلی نشان می‌دهد. هر بازه ابتدا و انتها را شامل می‌شود.

| بازه | تعداد | دامنه |
|---|---:|---|
| `1c35d898` تا `a7455ad8` | ۲۱ | layout، حجم و اندازهٔ کارتن، برند، ارز، ترجمه، اطلاعات مالی، فرم‌ها، audit و snapshot رخداد و آزمون‌های مرتبط |
| `a9056fe2` تا `75ae01ee` | ۷ | مرحله، حمل، رسید، ledger تراکنشی، آمادگی، خلاصهٔ سفارش و history |
| `1005238b` | ۱ | اصلاح HTTP status صفحات خطای عمومی |
| `a410f445` تا `b8912a6f` | ۱۶ | برنامه‌ریزی GIO و Packing، ظرفیت، تجمیع، تاریخچه، گزارش دسته‌ای و فیلترهای دو زبان |
| `0e429f5f` تا `fc5b4029` | ۸ | تأمین فاکتور، پیش‌فاکتور و preview مشروط |
| `a1f71ff7` تا `313cc219` | ۱۵ | مرکز زمان‌بندی، گزارش فروش و مدیریت، Excel، نماهای شخصی و دسترسی |
| `4b04adbc` تا `0b749dfb` | ۶ | داشبورد، JIT، بررسی کارایی و گیت پذیرش |
| `cda3f396` تا `f9a48944` | ۲ | مستندات بازبینی صف و عملیات |
| `0c02f3df` تا `139d803d` | ۱۷ | تقویم مرکزی، تعطیلات، override، اتصال نسخه به policy، پوشش موتور، history، دادهٔ تقویم و UI |
| `eb478f7a` تا `99f984cb` | ۴ | لینک Packing، ردیف‌های nullable، دسترسی MAC و شواهد Phase 0 |
| `6e157818` تا `aeb74313` | ۲ | Phase 1A، ثبت GIO از تأیید بازرگانی و پذیرش |
| `ff7181ca` | ۱ | Phase 1B، پیشنهاد مستقل، تأیید، کامنت، پیوست و محافظت عمومی |
| checkpoint جدید | ۱ پیشنهادی | PH1C-RELEASE-01، ۱۹ مسیر شامل کد، تست و اسناد. SHA پس از مجوز commit معلوم می‌شود. |

موتور پایه، تاریخچهٔ اولیه و policy تا `workflow/0013` در مبنای مشترک وجود دارند. ۹۷ commit قبل از ۱A و ۱B نیازمند تأیید دامنه‌اند. اصلاحات عمومی HTTP، audit، API، لینک سفارش، مالی، حجم، ترجمه‌ها، فرمان‌های benchmark و داده‌های تقویم نیز بازبینی شوند. در صورت عدم تأیید بخشی از دامنه، تمرین متوقف و برنامهٔ جداگانه درخواست شود. برای فهرست کامل:

```bash
git log --reverse --format='%H %s' d9819c5c..ff7181ca
git log --format='%H %s' ff7181ca..d9819c5c
git diff --name-status 86cff18b ff7181ca
git diff --name-status 86cff18b d9819c5c
```

## ۱۵ مسیر مشترک و اولویت حل

این مسیرها در هر دو شاخه تغییر کرده‌اند. تعارض قطعی هنوز احراز نشده است. برای هر مسیر diff سه‌طرفه و رفتار هر دو شاخه بررسی شود. انتخاب سراسری یک طرف مجاز نیست.

| مسیرها | اولویت |
|---|---|
| `order/views.py`، `order/models.py`، `order/urls.py`، `order/test_scheduling_portal.py` | حفظ فیلتر هم‌زمان پرداخت و forecast، جمع کل نتایج، export کامل با ستون‌های مجاز، لینک Packing، لغو سفارش و مسیرهای انبار. تست‌های ترکیبی مقصد و تست‌های layout و policy هر دو باقی بمانند. نقش‌های مالی و MAC و رفتار سفارش بدون کالا بررسی شوند. |
| `order/templates/order/gio/quick_gio_update.html` | در مقصد preview کلاس `d-none` دارد و کد tab فقط `hidden` را تغییر می‌دهد. پس از Save باز شدن preview و تب اسناد در هر دو زبان را بررسی کنید. |
| `workflow/scheduling/editor_views.py` | دو helper برای `KTLayout.init` وجود دارند. یک بار راه‌اندازی صفحه، تب تاریخچه، فیلترها و تقویم در GET مستقیم کنترل شوند. |
| `core/views.py` | اختیار مدیر در DataTable عمومی باید با محدودیت مدل‌های خصوصی، حذف GIO/Packing و حفاظت کامنت و پیوست جمع شود. |
| `factor/templates/factor/factor.html`، `factor/templates/factor/factor_item.html`، `factor/templates/factor/partial/_factor_item_row.html` | حفظ ویرایش شرایط فروش، RMB، قیمت و محاسبات ردیف و نماهای تأمین در افزودن، بازکردن و ویرایش. |
| `factor/urls.py`، `micmod_base/urls.py` | مسیرهای چاپ و فروش، تاریخچه و projections تأمین با نام‌ها و scope مستقل بررسی شوند. |
| `assets/lang/en.json`، `assets/lang/fa.json`، `_templates/layout/partials/sidebar-layout/sidebar/_menu.json` | ادغام کلیدهای یکتا، ترجمهٔ پرداخت، حمل ریلی، Packing و ناوبری مجاز. |

اختلاف واقعی دربارهٔ دسترسی، رفتار لغو، دادهٔ مجاز export، مالکیت بسته‌بندی یا معنای تاریخ پیش از تغییر برای تصمیم مالک ثبت شود. راه‌حل فنی باید شواهد هر دو طرف را حفظ کند.

## ظرفیت دیسک پیش از مجوز تمرین

در PH1C-GIT-CHECKPOINT-01 مسیرهای `/tmp`، `/var/lib/docker` و checkout روی یک filesystem بودند. فضای آزاد قابل استفاده ۳٬۰۵۵٬۹۳۹٬۵۸۴ بایت، حدود ۲٫۸۵ GiB، بود. حجم فایل‌های tracked در feature حدود ۳۰۵ MiB و در مقصد ۳۰۳ MiB است. packهای موجود Git حدود ۱۲۴ MiB و اشیای loose حدود ۵ MiB هستند. اندازهٔ clone نهایی، volume و دادهٔ آزمایشی اندازه‌گیری نشده‌اند.

بودجهٔ پیشنهادی برای تمرین کوچک با imageهای موجود و دادهٔ مصنوعی، ۰٫۷۵ GiB برای clone و Git، ۳ GiB برای volume PostgreSQL شامل `ph1c_upgrade`، `ph1c_clean`، `test_ph1c_upgrade`، WAL و فایل موقت، ۰٫۵ GiB برای dump و snapshot، ۰٫۲۵ GiB برای media، log و profile مرورگر و ۱٫۵ GiB حاشیهٔ آزاد است. جمع ۶ GiB یک برآورد برنامه‌ریزی است. قبل از مجوز، فضای واقعی مسیر Docker، محل clone و فضای موقت را بازبینی و برای داده‌های بزرگ آن را افزایش دهید. ظرفیت فعلی برای این بودجه کافی نیست. محیط و پشتیبان‌های پیشین حفظ شوند.

```bash
df -hP /tmp /var/lib/docker /home/mojtaba/w/micmod_ai
df -iP /tmp /var/lib/docker
```

## تمرین پیشنهادی پس از مجوز

تمام فرمان‌ها برای مالک در Bash هستند. مسیر مستقل، clone محلی با انتقال اشیای Git، بدون hardlink و بدون تغییر index، refs یا worktree مبدأ است. اجرای بلوک‌ها فقط پس از مجوز همان مرحله است. در صورت اختلاف توقف کنید. اگر commit جدید هنوز روی GitHub منتشر نشده است، SHA تأییدشدهٔ محلی را از clone دریافت کنید. بلوک نخست برای تطبیق مبنا است.

```bash
set -euo pipefail
umask 077
src=/home/mojtaba/w/micmod_ai
feature=feature/workflow-scheduling-engine
target=d9819c5c879f83658acce240e6de95c9597a61f5
base=86cff18b392114f9f82509deab9ca3396bd0c1ba
previous=ff7181cae3d8cefacaf2e11a667b6ce753bf996e
incoming=${PH1C_APPROVED_SHA:?Set the separately approved checkpoint SHA}
test "$(git -C "$src" branch --show-current)" = "$feature"
test "$(git -C "$src" rev-parse HEAD)" = "$incoming"
test "$(git -C "$src" rev-parse "$incoming^")" = "$previous"
test "$(git -C "$src" rev-parse backup/pre-portal-completion-phase1c-20261224-ff7181ca)" = "$previous"
test -z "$(git -C "$src" diff --cached --name-only)"
test "$(git -C "$src" ls-remote origin refs/heads/mejomba_dev | cut -f1)" = "$target"
test "$(git -C "$src" rev-parse origin/mejomba_dev)" = "$target"
test "$(git -C "$src" merge-base "$target" "$incoming")" = "$base"
git -C "$src" diff --name-status "$previous" "$incoming"
git -C "$src" diff --check "$previous" "$incoming"
```

فهرست ۱۹ فایل را با checkpoint تطبیق دهید. در صورت حرکت مقصد ارزیابی را به‌روز کنید. پس از مجوز ایجاد محیط:

```bash
lab=$(mktemp -d /tmp/ph1c-int-XXXXXXXX)
repo="$lab/repo"
project=ph1cint$(basename "$lab" | cut -d- -f3 | tr '[:upper:]' '[:lower:]')
mkdir "$lab/media" "$lab/private"
git clone --no-local --single-branch --branch "$feature" "$src" "$repo"
git -C "$repo" fetch --no-tags "$src" refs/remotes/origin/mejomba_dev:refs/remotes/qa/mejomba_dev
git -C "$repo" remote remove origin
test "$(git -C "$repo" rev-parse "$feature")" = "$incoming"
test "$(git -C "$repo" rev-parse refs/remotes/qa/mejomba_dev)" = "$target"
git -C "$repo" switch --no-track -c rehearsal/ph1c "$target"
test -z "$(git -C "$repo" status --porcelain)"
mkdir -p "$repo/media"
printf 'Rehearsal directory: %s\nProject: %s\n' "$lab" "$project"
```

### سرویس‌ها و کنترل استقلال

در صورت نیاز به Compose از imageهای موجود QA استفاده کنید. این نمونه از همان app، PostgreSQL، Redis و nginx استفاده می‌کند. مسیرها بیرون clone تعریف می‌شوند. نام پروژه یکتا است، پایگاه‌های `ph1c_upgrade`، `ph1c_clean` و `test_ph1c_upgrade` فقط داخل volume تازه هستند. web و DB و Redis روی شبکهٔ داخلی‌اند. فقط nginx روی loopback پورت 19081 منتشر می‌شود. هیچ فایل محیطی از checkout اصلی کپی نشود. قبل از شروع identity imageها و آزاد بودن port را بررسی کنید. در صورت نبود image سازگار توقف کنید.

```bash
for image in portal-test-app:local postgres:19 redis:7-alpine nginx:stable-alpine; do
  docker image inspect "$image" --format '{{.Id}}'
done
test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$project")"
test -z "$(docker volume ls -q --filter "label=com.docker.compose.project=$project")"
test -z "$(docker network ls -q --filter "label=com.docker.compose.project=$project")"
test -z "$(ss -H -ltn 'sport = :19081')"
test ! -e "$repo/.env"
cat > "$lab/nginx.conf" <<'NGINX'
server {
  listen 8000;
  client_max_body_size 100m;
  location / {
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://web:8000;
  }
}
NGINX
python3 - "$lab" <<'PY'
import json, secrets, sys
from pathlib import Path
lab = Path(sys.argv[1])
password = secrets.token_urlsafe(32)
env = dict(IS_DOCKER='1', ALLOWED_HOSTS='localhost,127.0.0.1,web',
    CSRF_TRUSTED_ORIGINS='http://127.0.0.1:19081',
    PG_ENGIN='django.db.backends.postgresql', PG_HOST='db', PG_PORT='5432',
    PG_NAME='ph1c_upgrade', SHOP_DB='ph1c_upgrade', PG_USER='ph1c_qa', PG_PASSWORD=password,
    BACKUP_PATH='/tmp', WORKFLOW_SCHEDULING_AUTO_ENABLED='0', SCHEDULING_DASHBOARD_DISABLE_JIT='1',
    SHOP_URL='http://127.0.0.1:9/', PRODUCT_API_VERSION='v1', SEND_SMS_URL='http://127.0.0.1:9/',
    TOKEN_8070='disabled', MICMODDW_NAME='disabled')
for name in ('SE', 'DW'):
    env.update({name+'_ENGIN':'mssql', name+'_NAME':'disabled', name+'_HOST':'127.0.0.1',
                name+'_USER':'disabled', name+'_PASSWORD':'disabled'})
for name in ('SEPIDAR_CUSTOM_API', 'SHOP', 'PRODUCT_API'):
    env.update({name+'_PROTOCOL':'http', name+'_HOST':'127.0.0.1', name+'_PORT':'9'})
services = {
 'db': dict(image='postgres:19', networks=['private'],
    environment=dict(POSTGRES_DB='ph1c_upgrade', POSTGRES_USER='ph1c_qa', POSTGRES_PASSWORD=password),
    volumes=['pg:/var/lib/postgresql'],
    healthcheck={'test':['CMD','pg_isready','-U','ph1c_qa','-d','ph1c_upgrade'],
                 'interval':'3s','timeout':'3s','retries':30}),
 'redis': dict(image='redis:7-alpine', networks=['private'],
    healthcheck={'test':['CMD','redis-cli','ping'],'interval':'3s','timeout':'3s','retries':20}),
 'web': dict(image='portal-test-app:local', networks=['private'], working_dir='/app',
    environment=env, volumes=[str(lab/'repo')+':/app:ro', str(lab/'media')+':/app/media:rw'],
    command=['python','-c','import time; time.sleep(86400)'],
    depends_on={s:{'condition':'service_healthy'} for s in ('db','redis')}),
 'nginx': dict(image='nginx:stable-alpine', networks=['private','frontend'],
    volumes=[str(lab/'nginx.conf')+':/etc/nginx/conf.d/default.conf:ro'],
    ports=['127.0.0.1:19081:8000'], depends_on=['web'])}
config = dict(services=services, networks={'private':{'internal':True},'frontend':{}},volumes={'pg':{}})
(lab/'compose.json').write_text(json.dumps(config))
PY
dc() { docker compose --env-file /dev/null --project-directory "$lab" -p "$project" -f "$lab/compose.json" "$@"; }
dc config --services
dc config --volumes
dc up -d --no-build --pull never --wait db redis web
dc ps
docker inspect "$(dc ps -q web)" --format '{{range .Mounts}}{{println .Source .Destination .RW}}{{end}}'
docker inspect "$(dc ps -q db)" --format '{{range .Mounts}}{{println .Name .Destination}}{{end}}'
docker network inspect "${project}_private" --format '{{.Internal}}'
test "$(docker inspect "$(dc ps -q db)" -f '{{range .Mounts}}{{.Name}}{{end}}')" = "${project}_pg"
test "$(docker inspect "$(dc ps -q web)" -f '{{range .Mounts}}{{println .Source .Destination .RW}}{{end}}' | LC_ALL=C sort)" = "$(printf '%s\n' "$lab/media /app/media true" "$repo /app false" | LC_ALL=C sort)"
test -z "$(docker port "$(dc ps -q db)")"
test -z "$(docker port "$(dc ps -q redis)")"
test "$(docker network inspect "${project}_private" -f '{{.Internal}}')" = true
dc exec -T web python -m pip check
dc exec -T web python -c 'from importlib.metadata import version; print({x:version(x) for x in ("Django","django-ajax-datatable","qrcode","Pillow","jdatetime","defusedxml","psycopg2")})'
```

ترتیب زیر فقط برای این پروژه مجاز است. قبل از DB عملیات، mount فقط همین clone و media اختصاصی، volume تازه و نبود پورت DB یا Redis را تأیید کنید. تنظیمات DB، scheduler، مسیر media و sessionهای تست بررسی شوند.

```bash
dj() {
  local db="$1"; shift
  case "$db" in ph1c_upgrade|ph1c_clean) ;; *) return 1;; esac
  dc exec -T -e PG_NAME="$db" -e SHOP_DB="$db" -e PYTHONDONTWRITEBYTECODE=1 web python manage.py "$@"
}
guard() {
  dj "$1" shell <<'PY'
import os
from django.conf import settings
from django.db import connection
cfg = connection.settings_dict
name = os.environ['SHOP_DB']
test = connection.creation._get_test_db_name()
assert name in ('ph1c_upgrade','ph1c_clean')
assert (connection.vendor, cfg['HOST'], cfg['NAME'], test) == ('postgresql','db',name,'test_'+name)
assert cfg['TEST']['MIGRATE'] and None not in settings.MIGRATION_MODULES.values()
assert not settings.WORKFLOW_SCHEDULING_AUTO_ENABLED
assert str(settings.MEDIA_ROOT) == '/app/media'
for prefix in ('SEPIDAR_CUSTOM_API','SHOP','PRODUCT_API'):
    assert (os.getenv(prefix+'_HOST'),os.getenv(prefix+'_PORT')) == ('127.0.0.1','9')
with connection.cursor() as c:
    c.execute("SELECT current_database(), (SELECT count(*) FROM pg_stat_activity WHERE datname=%s)", [test])
    assert c.fetchone() == (name, 0)
print(name, test)
PY
}
guard ph1c_upgrade
dj ph1c_upgrade check
dj ph1c_upgrade makemigrations --check --dry-run
dj ph1c_upgrade migrate --plan
dj ph1c_upgrade migrate --noinput
dj ph1c_upgrade showmigrations order workflow files extra_data inquiry pcba transportation
```

در صورت drift در baseline، آن را جداگانه ثبت و پیش از ادامه تصمیم مالک را بگیرید. ابتدا از خود نسخهٔ مقصد نمونهٔ ساختگی بسازید. این داده فقط برای upgrade است. از dump محلی، دادهٔ واقعی و محیط قبلی استفاده نشود.

```bash
dj ph1c_upgrade shell <<'PY'
from datetime import date
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from order.models import Order, GIO, GIOItem, Packing, PackingItem
from order.scheduling_seed import seed_policy
from order.forecast_service import recalculate
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast
owner = get_user_model().objects.create_superuser(username='ph1c_rehearsal',password=None)
for key in ('order','packing'):
    seed_policy(key,user=owner,publish=True)
order = Order.objects.create(creator_user=owner,quantity=100,production_lead_time=0,transportation_method='air')
event = WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(order),object_id=order.pk,
    state='تایید مدیر فروش',current_state_name='تایید بازرگانی',wf_status=3,to_user=owner)
Order.objects.filter(pk=order.pk).update(last_work_flow=event)
gio = GIO.objects.create(creator_user=owner,gio_date=date.today())
GIOItem.objects.create(gio=gio,order=order,quantity=40)
packing = Packing.objects.create(creator_user=owner,shipment_type='air')
PackingItem.objects.create(packing=packing,order=order,quantity=10)
recalculate('order',order.pk)
Order.objects.filter(pk=order.pk).update(production_lead_time=10)
recalculate('order',order.pk)
assert WorkflowForecast.objects.filter(object_id=order.pk,content_type=event.content_type).count() >= 2
PY
pg() { dc exec -T db psql -X -v ON_ERROR_STOP=1 -U ph1c_qa -d "$1" -Atc "$2"; }
snapshot() {
  for table in order_order order_gio order_gioitem order_packing order_packingitem workflow_workflowforecast workflow_workflowforecaststep workflow_workflowforecastanchor; do
    pg ph1c_upgrade "SELECT '$table', count(*), md5(string_agg(to_jsonb(t)::text, '|' ORDER BY id)) FROM $table AS t"
  done
}
snapshot > "$lab/private/upgrade.before"
dc exec -T db pg_dump -U ph1c_qa -Fc ph1c_upgrade > "$lab/private/upgrade-before.dump"
```

### ادغام آزمایشی و گیت migration

فقط پس از مجوز تمرین ادغام، در clone مستقل و بدون commit یا push، ادغام را آغاز کنید. اگر تعارض رخ داد، توقف و هر فایل را با مبنا، مقصد و feature بررسی کنید. پس از حل و بازبینی، index فقط در clone تمرین کنترل شود. هیچ migration در وضعیت تعارض اجرا نشود.

```bash
git -C "$repo" merge --no-ff --no-commit "$incoming"
git -C "$repo" diff --name-only --diff-filter=U
test -z "$(git -C "$repo" ls-files -u)"
git -C "$repo" diff --cached --check
git -C "$repo" diff --cached --stat
git -C "$repo" diff --cached --name-status "$target"
git -C "$repo" diff --exit-code
git -C "$repo" write-tree
guard ph1c_upgrade
dj ph1c_upgrade check
dj ph1c_upgrade makemigrations --check --dry-run
dj ph1c_upgrade showmigrations order workflow files extra_data inquiry pcba transportation
dj ph1c_upgrade migrate --plan
```

در upgrade انتظار شاخهٔ order از 0146 به 0147–0150 و workflow از 0013 به 0014–0016 است. نسخهٔ files در 0004 می‌ماند. مقصد migrationهای extra_data 0132–0134، inquiry 0075–0076، pcba 0033 و transportation 0016 دارد. در این سه app مشترک نام رقیب دیده نشد. بررسی graph با Django، نبود leaf متعارض، migrationهای وابسته و طرح واقعی الزامی‌اند. هر migration غیرمنتظره، drift یا loss مانع ادامه است.

```bash
guard ph1c_upgrade
dj ph1c_upgrade migrate --noinput
snapshot > "$lab/private/upgrade.after"
diff -u "$lab/private/upgrade.before" "$lab/private/upgrade.after"
dc exec -T db createdb -U ph1c_qa ph1c_clean
guard ph1c_clean
dj ph1c_clean migrate --plan
dj ph1c_clean migrate --noinput
for name in ph1c_upgrade ph1c_clean; do
  guard "$name"
  dj "$name" check
  dj "$name" makemigrations --check --dry-run
  dj "$name" showmigrations order workflow files extra_data inquiry pcba transportation
  dj "$name" migrate --plan
  pg "$name" "SELECT relname,tgname,tgenabled FROM pg_trigger JOIN pg_class ON tgrelid=pg_class.oid WHERE NOT tgisinternal AND tgname IN ('ord_alloc_capture','ord_alloc_guard','wf_sched_guard','wf_cal_registry_guard','wf_cal_data_guard','wf_sched_link_guard') ORDER BY 1,2" > "$lab/private/$name.guards"
  pg "$name" "SELECT app,name FROM django_migrations ORDER BY app,name" > "$lab/private/$name.graph"
done
diff -u "$lab/private/ph1c_upgrade.graph" "$lab/private/ph1c_clean.graph"
diff -u "$lab/private/ph1c_upgrade.guards" "$lab/private/ph1c_clean.guards"
cat "$lab/private/ph1c_upgrade.guards"
dj ph1c_upgrade audit_workflow_scheduling
```

برنامهٔ نهایی باید خالی باشد. triggerهای capture پنج جدول عملیاتی، محافظ ledger، تاریخچه و policy و محافظ‌های تقویم باید فعال باشند. دادهٔ اولیه با fingerprint و تعداد ردیف‌ها و history ثابت بماند. `audit_workflow_scheduling` نیازمند policy مؤثر است و برای نمونهٔ upgrade اجرا می‌شود. هیچ seed یا backfill تولیدی انجام نشود. rollback migration فقط در تست اختصاصی ایزوله و با شواهد حفظ داده بررسی شود.

## آزمون‌های نسخهٔ یکپارچه

**NOT RUN — OWNER EXECUTION REQUIRED**. آزمون‌های زیر برای نسخهٔ ادغام‌شده لازم‌اند چون مسیرهای پرداخت، export، فروش، دسترسی، گردش‌کار و schema تغییر کرده‌اند. اجرای کامل ۴۰ تست روی feature ثابت تکرار نمی‌شود. ابتدا هویت tree و محیط را ثبت و هدف `test_ph1c_upgrade` را تأیید کنید. یک اجرای clean در DB تازه، بدون `--keepdb` و بدون runner هم‌زمان انجام شود.

```bash
combined=(
  order.test_scheduling_portal
  order.test_trade_payment_filters order.test_trade_payment_schedule_orm
  order.test_trade_order_excel order.test_datatable_export
  order.test_order_list_access_orm order.test_order_list_brand_packaging
  order.test_order_detail_packaging order.test_order_list_packing_links order.test_order_cancellation_save
  factor.test_supply_schedule factor.test_sale_document_rmb factor.test_cheque_rmb factor.test_modern_print
  micmod_base.test_quotation_supply inquiry.test_train_pricing extra_data.test_train_item_costs
  order.test_scheduling_center_sales order.test_scheduling_center_trade
  order.test_scheduling_center_saved.SchedulingCentreSavedTests.test_create_apply_fragment_and_excel_same_scope
  order.test_scheduling_dashboard.SchedulingDashboardTests.test_live_capacity_and_old_readiness_observation
  workflow.test_scheduling_protection workflow.test_policy_calendar_link
  order.test_scheduling_calendar_history order.test_allocation_history order.test_allocation_milestones
  order.test_shipment_milestones order.test_scheduling_event_state
  order.test_gio_planning order.test_gio_registration_concurrency order.test_gio_redesign
  order.test_packing_proposal_migration order.test_packing_comment_migration
  order.test_packing_proposal_concurrency order.test_packing_proposals
  order.test_packing_comments order.test_packing_attachments files.test_generic_file_regression
  order.test_quick_packing_i18n order.test_quick_packing_price_visibility
)
guard ph1c_upgrade
dc top web
dj ph1c_upgrade test "${combined[@]}" -v 2
```

مجموعهٔ PackingProposalTests شامل ۱۰ آزمون ستون و فیلتر است. نام و تعداد آزمون‌های اجراشده، نتیجهٔ PostgreSQL، failure، error و skip ثبت شوند. آزمون مشترک پرداخت و forecast و layout مستقیم مقصد در `order.test_scheduling_portal` باید حفظ شده باشند. برای QA مرورگر، ورودی مستقل harness نام DB قبلی را ثابت بررسی می‌کند. از مسیر کلاس Django در محیط جدید استفاده کنید. log حاوی session موقت است و باید خصوصی بماند. دو فرمان در دو ترمینال به ترتیب زیر، پس از پایان آزمون‌های دیگر اجرا شوند. در ترمینال دوم مسیر واقعی را از خروجی مرحلهٔ اول جایگزین کنید.

```bash
guard ph1c_upgrade
dc top web
umask 077
dc exec -T web sh -c 'PACKING_UX03_SMOKE_HOST=$(hostname -i | cut -d" " -f1) python manage.py test order.tests_js.packing_ux03_live.PackingBrowserTests --keepdb -v 2' > "$lab/private/live.log" 2>&1
```

```bash
cd "$repo"
node order/tests_js/packing_ux03_browser.mjs "$lab/private/live.log"
```

پس از پایان موفق LiveServer و Chrome، در ترمینال اصلی:

```bash
guard ph1c_upgrade
dc up -d --no-build --pull never nginx
dc exec -T web python manage.py runserver 0.0.0.0:8000 --noreload
```

### پذیرش مرورگر و پرتال نسخهٔ ادغام‌شده

پایهٔ پیشنهادی `http://127.0.0.1:19081` است. پیش از پذیرش، مالک شناسه‌های واقعی آزمایشی، نقش‌ها و دادهٔ مصنوعی را در `ph1c_upgrade` آماده کند. در نبود fixture نتیجه BLOCKED است. هیچ سرویس بیرونی یا ارسال Sepidar فعال نشود. نتیجهٔ C01–C05 قبلی جایگزین پذیرش نسخهٔ ادغام‌شده نیست.

۱. با کاربر مجاز گزارش در `/order/list/` پرداخت و forecast را هم‌زمان فیلتر کنید. مجموع ارز و تعداد هر صفحه و کل export در `/order/list/export/` و Excel انتخابی را با نتایج مجاز تطبیق دهید. فیلد مالی برای نقش فاقد مجوز پنهان باشد. لینک‌های Packing در نقش trade و MAC و ردیف بدون کالا را بررسی کنید.
۲. در `/order/quick_gio/` و `/order/quick_gio/<id>/` با مجوز ایجاد، سفارش Trade approval را انتخاب و ظرفیت را کنترل کنید. سفارش Sales حذف شود. در سند ذخیره‌شده تب preview و اسناد واقعی را باز کنید. بازگشت مرحله باید ظرفیت جدید را ببندد و ردیف موجود را حفظ کند.
۳. در `/order/quick_packing/` و `/order/quick_packing/<id>/` با editor مجاز و کاربر بدون Forecast، [C01–C05 و مراحل ۱ تا ۱۱](ACCEPTANCE_PORTAL_PHASE1C.md#پذیرش-عملی-ستون-و-فیلتر) را با پایهٔ جدید اجرا کنید. ظرفیت جزئی، تاریخ برابر، کل مانده، گزینهٔ GIO، Save اتمی، کامنت و پیوست و عدم افشای سفارش خارج از scope بررسی شوند. در انگلیسی ۱۴۴۰ و فارسی ۳۷۵ متن، RTL/LTR، تاریخ، scrolling و حفظ داده کنترل شود.
۴. در `/factor/view/<id>/` و `/micmod_base/quotation/view/<id>` با نقش مجاز، شرایط فروش، تأمین و چاپ را با دادهٔ آزمایشی ببینید. در `/factor/factor/print/modern/<id>/` و `/micmod_base/quotation/print/modern/<id>/` نسخهٔ چاپ با QR و قیمت صحیح و بدون افشای اسناد دیگر باشد. در `/workflow/scheduling/` و `/order/scheduling-center/`، GET مستقیم، منو، permission، تاریخچه، تقویم، فیلتر و export بررسی شوند.
۵. query count و elapsed time و طرح SQL فیلتر جزئی و کامل، حالت خاموش، ترتیب صعودی و نزولی و صفحهٔ عمیق را در محیط نماینده ثبت کنید. نتایج واقعی هر سناریو، محیط، کاربر، tree و موارد اختلاف با نسخهٔ پذیرفته‌شده جداگانه ثبت شوند.

## انتشار بدون build

این شاخه نسبت به مبنا فایل dependency یا Docker را تغییر نداده است. مقصد `requirements.txt` را از UTF-16 به UTF-8 تغییر داده و هم‌زمان `qrcode==7.3.1` و `qrcode==7.4.2` دارد. `factor/modern_print.py` از qrcode استفاده می‌کند. نسخهٔ نصب‌شده، عملکرد چاپ و تعیین نسخهٔ مورد تأیید مالک پیش از انتشار لازم است. تغییر dependency یا ساخت image در این مجوز قرار ندارد.

فهرست release از اختلاف نسخهٔ نصب‌شده و tree یکپارچهٔ تأییدشده تهیه شود. تغییرهای قبلی شامل source، قالب‌ها، منو، assetهای JS/CSS و شش ترجمه، دادهٔ تقویم و migration هستند. فایل‌های محلی Docker و QA، backup، SQL، log خصوصی، media محلی و test harness در بستهٔ runtime جایی ندارند. [شواهد خواندنی لازم](OPERATIONS.md#شواهد-خواندنی-production-پیش-از-تصمیم-مالک) شامل image و digest، نسخه‌های نصب‌شده، mount مؤثر source و template و هر پردازه، نشر static و ترجمه، media، وضعیت schema و trigger، restart امن و backup هماهنگ و آزمون restore است. تایید محیط production هنوز لازم است. هیچ reverse مخرب روی دادهٔ واقعی مجاز نیست.
