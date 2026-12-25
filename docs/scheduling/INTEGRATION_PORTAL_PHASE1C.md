# PH1C-RELEASE-CLOSEOUT-01 — برنامهٔ ادغام ایزوله

**Current rehearsal** · [FIX-13 evidence](#int-mejomba-01-fix-13) · [Post-merge private acceptance](INT-MEJOMBA-01-PORTAL.md). Technical acceptance confirmed. The owner authorized proceeding toward mejomba_dev and deferred remaining manual checks to the second private system.

**Historical plan** · **NOT RUN — OWNER EXECUTION REQUIRED**. این سند برنامهٔ پیشنهادی است. هیچ محیطی ایجاد و هیچ ادغامی اجرا نشده است. ابتدا [فهرست checkpoint](ACTIVE_TASK.md#ph1c-release-closeout-01) و [شواهد مالک](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-closeout-01) را بازبینی کنید. ایجاد commit، تأیید دامنه، تمرین ادغام، ادغام واقعی به `mejomba_dev`، انتقال مالک به `main` و انتشار production مجوزهای جداگانه دارند.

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

## INT-MEJOMBA-01-FIX-01

**2026-12-24 · Supervisor review pending.** The 101 incoming commits at `e09dc7b34a48940f261967c461011f2b72b77be0` were rehearsed against `d9819c5c879f83658acce240e6de95c9597a61f5` with merge base `86cff18b392114f9f82509deab9ca3396bd0c1ba`. The earlier 100-commit count, disk estimate and pre-merge instructions are superseded. The isolated branch is `rehearsal/ph1c`. The pre-correction tree was `1db2da13250ce1acde182fcd15d30fba046fe5b5`. The final tree is recorded in the private script and review evidence to avoid a self-referential hash.

- `order/views.py`, `order/order_list_access.py`, `order/datatable_export.py`, `order/datatable_export_rows.py` protect payment filters, ordering, details and raw output. Preserve normal order visibility, combined forecast filtering, projected brands and box counts, nullable cells and authorized Packing links. Sales customer prepaid remains available.
- `order/gio_sepidar.py`, `order/gio_weight_views.py`, `order/allocation_deletions.py`, `order/views.py`, `core/views.py` and the two GIO templates apply the active document scope to internal and legacy paths and remove the conflicting preview class. Existing send permissions, explicit submission, locks, workflow and quantity validation remain required. Shared clients needing access outside the current GIO scope require owner review.
- The six focused test files are `order/test_datatable_export.py`, `order/test_gio_planning.py`, `order/test_gio_redesign.py`, `order/test_gio_sepidar.py`, `order/test_order_list_brand_packaging.py` and `order/test_scheduling_portal.py`. See [matrix](TEST_MATRIX.md#int-mejomba-01-fix-01). No new migration, dependency, worker or seed. Existing target pins for qrcode remain contradictory. Compatibility is pending actual checks.

**Static review** · Git whitespace and unmerged-entry checks, in-memory Python compilation, JSON parsing, changed inline JS syntax and static graph inspection. **Runtime and manual gates** · **NOT RUN — OWNER EXECUTION REQUIRED**. No integration acceptance yet.

### Historical FIX-01 commands superseded by FIX-02

Review `/tmp/ph1c-int-zT8s1lQx/private/owner.sh` and the private correction record. Use only this lab. Stop on any unexpected tree, image, mount, schema, test or result. Confirm the baseline and upgrade plans before entering their prompts. Upgrade should add only order 0147–0150 and workflow 0014–0016. Compare fingerprints, triggers and graphs against the clean install. Run tests once on fresh `test_ph1c_upgrade`. Use a second terminal for Chrome after LiveServer is ready. Both processes must succeed before portal review.

```bash
run=/tmp/ph1c-int-zT8s1lQx/private/owner.sh
bash "$run" baseline
bash "$run" upgrade
bash "$run" clean
bash "$run" tests
bash "$run" live
# Second terminal
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh chrome
# After both pass
bash "$run" portal
```

### Historical FIX-01 acceptance superseded by FIX-02

Use synthetic records only on http://127.0.0.1:19081. Record each result by tree, role, language and viewport. Test English LTR 1440 and Persian RTL 375, with visible controls, contained scrolling and retained edits. Missing fixtures mean BLOCKED. The earlier integrated portal checklist and C01–C05 still apply.

1. Open `/order/list/` as Trade and superuser. Select forecast status and dates above the grid and Scheduled in the payment toolbar. With future USD payments of 25 and 90, match only the first order by forecast. Check one row, summary 25 USD, payment link, future/past cells, brand and zero box count. Use the Excel selector and full export on a paged result. Verify the same matched set through `/order/list/trade-excel/` and `/order/list/export/`.
2. Repeat as Sales and MAC on visible and out-of-scope orders. Inspect raw `/order/list/datatable/` and expanded row details. No payment links, amounts, price fields or totals. Verify 403 for forged payment filters or sort fields and trade Excel. Preserve ordinary filters, Sales prepaid and MAC operator dates. Check nullable items and absent workflow. With Packing access verify one Sales link per document and Trade/MAC quantities, opening `/order/quick_packing/<id>/`. Without access the document link is absent.
3. At `/order/quick_gio/` use a scoped editor with add permissions. Before Save, Preview and Documents are disabled. Select 40 of 100 at Trade approval and save. Check the preview on `/order/quick_gio/<id>/#gio-preview`, switch tabs, reload and verify recorded documents separately. Check manual weight zero and reset, reject 61 more and verify locked changes fail. Test a foreign ID in the URL and in the posted body, plus the legacy editor and preview. Verify no mutation, no automatic send and no foreign disclosure. Test the legacy order selector with and without Trade payment access.
4. Repeat the documented Packing readiness, proposal, comments and attachment checks, policy, history and Center navigation. Confirm report GETs leave forecasts, queue and allocations unchanged. On the two modern print paths verify synthetic document price, terms and QR. Scan both codes and compare the decoded URLs with the corresponding records. Record the installed qrcode version, pip check, actual SVG and helper result. The modern views delegate to login-protected legacy print functions that fetch by ID. Verify a logged-in out-of-scope user on both URLs. Any disclosure blocks release and requires a separate print access decision. A working image leaves a separate manifest maintenance decision. A failure blocks printing until the owner selects a compatible existing image or separately authorizes dependency remediation.

## INT-MEJOMBA-01-FIX-02

**2026-12-24 · Supervisor review pending. NOT RUN — OWNER EXECUTION REQUIRED.** This section supersedes the earlier executable examples, including the FIX-01 command sequence, LiveServer reuse, manual fixture setup and print access decision. The frozen feature and previous owner acceptance remain historical evidence. Use the [print contract](../../factor/PRINT_ACCESS.md) and [matrix](TEST_MATRIX.md#int-mejomba-01-fix-02). No new UI, migration, production seed, worker, dependency or build.

### Historical FIX-02 sequence and later gates

For this lab, [FIX-06](#int-mejomba-01-fix-06) supersedes the commands through the combined suite. The later gates and manual checklist below still apply after separate approval.

Use the private lab only. Review the saved FIX-01 and FIX-02 patches, private scripts, image IDs, disk and inode headroom. The script requires the exact staged tree, branch, parents, merge base, clean working files and no remotes. It checks host tools and Compose before provisioning. Use the existing images only. Keep the original checkout and QA services separate. The project is `ph1cintzt8s1lqx`. Only the portal action publishes nginx on loopback. Keep the lab private, including the LiveServer cookie, generated Compose configuration and logs. For the browser workflow use separate terminals and begin Chrome as soon as the live action starts.

```bash
# Terminal A, only after baseline review and separate approval
run=/tmp/ph1c-int-zT8s1lQx/private/owner.sh
bash "$run" upgrade &&
bash "$run" clean &&
bash "$run" tests &&
bash "$run" live
```

```bash
# Terminal B, while live is running
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh chrome
```

```bash
# Terminal A, only after both commands have succeeded
bash "$run" fixtures &&
bash "$run" performance
# Review the evidence before confirming
bash "$run" portal
```

1. Confirm `BASELINE` only for the target HEAD and fresh `ph1c_upgrade` on PostgreSQL as `ph1c_qa`. Review pip check, distribution versions and QR SVG. Preserve the baseline graph, dump and fingerprints. Confirm `UPGRADE` only for the [ten migrations and SQL review](#int-mejomba-01-fix-04). Check the fingerprints and scheduling audit. Confirm `CLEAN` for fresh `ph1c_clean`. Require matching graphs, enabled trigger counts, no pending migrations, model checks and a valid `qr_image` SVG on both synthetic targets.
2. Run only one Django runner at a time. Both suites use fresh `test_ph1c_upgrade` with normal teardown. An exclusive lock covers owner actions. Chrome has a separate lock and requires the live marker, test handshake, matching private IP and a successful authenticated HTTP initialization. Allow 150 seconds for readiness and 240 seconds for the browser workflow after publication. Review `combined.json`, `live.json` and `chrome.log`. Require both runner and capture exit codes zero, complete discovered and executed totals, zero failures, errors and skips, successful browser completion and absent test database. Skips, expected failures, incomplete summaries and stale markers block progress. Record actual results from the logs.
3. Confirm `FIXTURES` only after both suites and Chrome pass. The helper validates the database, user, test name, host, disabled automatic scheduling, service endpoints and media path before writes. An advisory lock and a single transaction protect the synthetic namespace. Attachment cleanup compensates for rollback. Repeating a completed action reads the manifest. The migration fingerprints remain archived. The LOCKED record simulates an unknown reconciliation state with no external submission. E is a deliberate pending refresh and G is a deleted-row discrepancy. Keep workers disabled. Use `private/fixture.manifest.json` for IDs, routes, dates, roles, permissions and expected quantities. Read the corresponding random passwords from `private/logins.json` (0600) in a private local terminal. Keep passwords, cookies and configuration out of evidence.
4. Review `private/performance.json` before typing `PORTAL`. Check the 18 cases, each with three direct view measurements, response bytes, rows, query counts, medians and estimated PostgreSQL plans. The transaction is read-only. Compare the first and later pages, both readiness sorts, SKU and part search, off/partial/full, further GIO, the combined filter and selected Excel, full XLSX and CSV. Compare the repository export benchmark for both formats. For this historical procedure use the corrected [FIX-13 matrix](TEST_MATRIX.md#int-mejomba-01-fix-13). The original 20 and 60 full-readiness expectations were superseded. Ensure the combined match is one row and 25 USD. Review count, page and payment aggregate plans for repeated scans, correlated work and row multiplication. Investigate query growth above two between comparable picker pages, missing plans, slow requests or divergent counts before proceeding. Record observed timings and plans with the image and tree. The measurements exclude network and browser time.
5. The portal runs in the foreground. Keep it open for the checklist. Review the installed qrcode version, pip check, SVG, helper, both modern pages and scan results together. The contradictory 7.3.1 and 7.4.2 pins are a maintenance decision if the existing image works. An actual failure blocks release pending selection of a compatible existing image or separately approved remediation. Preserve no-build deployment.

### Recovery

Stop on the first failure. Preserve the private logs, gates, dump, fingerprints and media. Check the exact lab project and running processes with the script's Compose options. Inspect the private PostgreSQL catalog and active sessions for `test_ph1c_upgrade` before any retry. Never bypass the guard, delete a database or remove volumes. A surviving test database, an interrupted setup or migration, a changed tree or a partial fixture commit requires supervisor review and a separately authorized fresh lab if recovery is uncertain.

If a suite failed with confirmed teardown and no active processes, archive its failed evidence in the private lab. For an interrupted browser pair, verify both processes have exited and the test database is absent, archive both logs, results and any stale live marker or browser gate, then repeat the pair after review. Retain the successful prerequisite gates. For a fixture failure check the `qa_int_` namespace and attachment directory. Only after confirmed rollback and cleanup may the owner archive the incomplete manifest and retry using the same credentials. If records exist, reconcile the manifest before any further action. A failed performance capture may be archived and repeated on unchanged, same-day fixtures after review. If portal startup fails, inspect the lab's nginx binding and web process before retrying. Do not start a second runner or publish another port.

### Integrated manual acceptance

Historical synthetic procedure. The owner deferred the remaining manual checks to the [post-merge private system](INT-MEJOMBA-01-PORTAL.md). The original synthetic IDs and commands apply only to the rehearsal.

Use **http://127.0.0.1:19081** and the manifest's exact URLs. Substitute its numeric IDs for angle brackets. Sign in at `/account/login/` with the username and password fields and the submit button. Use separate sessions for each `qa_int_` role. Record tree, role, date, viewport, expected and actual outcome, sanitized evidence and PASS, FAIL or BLOCKED for each step. Missing data or a missing control is BLOCKED. Any incorrect result, leak, unintended mutation or broken interaction is FAIL. Run the existing [C01–C05 steps](ACCEPTANCE_PORTAL_PHASE1C.md) on this base, including the following checks. Use English LTR 1440 and Persian RTL 375, with the language menu, readable labels, mirrored controls, consistent dates, contained horizontal scrolling and retained edits.

1. As Trade and admin open `/order/list/`. Above the grid use Scheduled and the forecast status from `payments`, then the matching date when available. Start with both future payments due on the manifest date. Check two matches and 115 USD before forecast filtering, then only USD-25 and 25 USD. The number, status, forecast, payment link, future/past cells, brand and Packing links must follow the filtered rows. Select order number, scheduled amount and box counts in Trade Excel. Check 0 boxes and 24 cartons per main box. Compare `/order/list/trade-excel/` and full XLSX/CSV from `/order/list/export/` with the table across pages. Search QA-PAGE for 60 rows. Check NULL for empty related cells and no exception.
2. Repeat as Sales and MAC. Check the visible USD-25 row, ordinary search, Sales prepaid and MAC operator columns. Inspect expanded details, raw `/order/list/datatable/` and downloads for payment amounts, links, financial totals and restricted prices. Require absence and 403 on forged payment filters, ordering and Trade Excel. Check B for an authorized Quick Packing link to OTHER. Sales sees a single link, Trade sees quantities. MAC cannot see foreign orders in scoped planning. A foreign Packing link must be absent.
3. As Trade open `/order/quick_gio/`. Check date, order selector and quantity, Save, Preview and Documents. Before Save the last two are unavailable. Select GIO-SAVE by number, enter 40 of 100 and save. Check the preview tab at `/order/quick_gio/<id>/#gio-preview` for supplier, USD, item, 40 units and three planned documents. Reload, change weight to zero and reset to 100 kg. Reject another 61 units. Check the LOCKED document for disabled edits and rejected direct writes. As restricted, try the GIO ID in the path and POST body. Require denial with no changes. Inspect the legacy `/order/gio/view/<id>/` and picker for scoped data. Never submit to Sepidar.
4. As Trade open `/order/quick_packing/` and `/order/quick_packing/<DRAFT>/`. In Packing details verify the estimated shipping start date above the picker. Check number, SKU, part, GIO, available, total, remaining, created date, description, stage, eligibility, readiness and Add. Overview hides the selector. Search by manifest number. A has zero capacity, 100 remaining and 50+40 proposed elsewhere. B has 30 available and 90 remaining. C has 100 now. D has no revision, E is queued, F stale, G discrepant. Sort both ways with unknowns last. Search QA-100 and QA-PART, then page QA-PAGE without duplicates.
5. Keep the date blank and verify disabled filtering. Enter `cutoffs.entry` without saving. Enable partial and verify A, B and C. Switch to full for C and H. At `cutoffs.full` enable further GIO for conditional A and B. Clear the toggle to exclude them. Verify invalid or past dates disable the control and invalid requests return 400. Check the three readiness parameters `packing_ready_by`, `packing_ready_mode` and `packing_include_gio` on `/order/quick_packing_datatable/?mode=unified&packing=<DRAFT>`. Turning filtering off removes them and preserves the form. Reload to restore the saved date. As editor open NOFORECAST and check Add on EDITOR, no readiness column, and 403 on a forged filter. As restricted try DRAFT and its comments. Require denial. Sales and MAC viewers cannot edit.
6. In DRAFT check the selected actual COMMENT row of 10 and pending PROPOSAL of 12. Add A as a proposal and B as an actual row. Preserve quantities, notes and decisions during search, sorting and filter changes. Check weight, carton, currency and scoped price. Reject confirmation above capacity with no partial allocation. Open document, row and proposal comments using `/order/quick_packing/<DRAFT>/comments/<kind>/<target>/`. Verify text and download `qa.txt` on the proposal. Post a short comment, reload and verify persistence. Reject a sixth attachment, a file exceeding 5 MiB or a batch above 10 MiB. Check the viewer cannot post. Keep proposal changes separate from actual allocations.
7. As admin open `/workflow/scheduling/` and the manifest policy details. Verify published order and Packing policies, draft version, calendars and exception form. Check the draft controls and read-only published rows. Review `/workflow/scheduling/history/order/<USD-25>/` for revision, source, status, dates and steps. As Trade check `/order/quick_gio/planning/`, `/order/quick_packing/planning/`, `/order/scheduling-center/` and `/order/scheduling-dashboard/`. Compare filters, cards, workload, drill-down, rows and XLSX. As Sales filter the Center by the synthetic quotation and open `/order/scheduling-center/?kind=invoice&lang=en` for the two-unit line. Check MAC scope and denial for the editor without forecast permission. Report reads leave forecasts, refresh queue and allocations unchanged.
8. As Sales open all manifest invoice and quotation print URLs in the [print checklist](../../factor/PRINT_ACCESS.md). Verify both modern QR targets using a scanner with local access to the lab, then repeat access as restricted and anonymous. Verify the warehouse permit and both bulk workflows. Check profile selection, price, totals, terms, validity and print preview at both widths. Record scan and authorization results separately.

**Manual acceptance and runtime verification — NOT RUN — OWNER EXECUTION REQUIRED.** Supervisor review and explicit owner acceptance precede any integration or deployment decision.

## INT-MEJOMBA-01-FIX-03

**2026-12-24 · Supervisor review pending.** The owner reported exit 1 immediately after `dc ps` on tree `b41c21ef918187b0d22df8df8d3cbee8a15efcf1`. The clone, network, volume and three containers were provisioned. The failure preceded pip, Django, migrations and synthetic records. The owner's `cat -A` output showed the expected web mounts and a trailing empty line. Docker adds a newline after the template's final `println`. Sorting first moved the empty row to the front, where shell command substitution retained it. The private runner now removes only zero-length rows before sorting, retains duplicate and unexpected records, and reports the expected and actual inventories on mismatch.

### Historical FIX-03 recovery

The [FIX-04 drift gate](#int-mejomba-01-fix-04) now applies before the baseline plan.

1. After supervisor approval, review `private/INT-MEJOMBA-01-FIX-03.md`, the staged documentation patch and the private runner. Use the existing lab as its owner with exclusive access. Confirm the new tree against the private report, clean baseline clone at `d9819c5c879f83658acce240e6de95c9597a61f5` and rehearsal branch `rehearsal/ph1c`. Keep the original Compose file, media, volume and containers. The web process sleeps for 86400 seconds. A stopped service blocks recovery.
2. Run only the following command and review each check. The resume path skips cloning, writing configuration and provisioning.

```bash
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh resume-baseline
```

3. Require the exact Compose project `ph1cintzt8s1lqx`, running db, redis and web, healthy db and redis, matching service configuration and environment, exclusive internal `ph1cintzt8s1lqx_private` membership and no published ports. Require `ph1cintzt8s1lqx_pg` writable at `/var/lib/postgresql`, baseline read-only at `/app`, media writable at `/app/media` and the local web image matching the owner-observed ID. Expect empty media, no previous gate, start marker, snapshot, dump, graph, fixture or later evidence.
4. The first read-only query must identify PostgreSQL 19, database `ph1c_upgrade` owned by `ph1c_qa` with that session and current user, only the standard databases plus the target, no other client, extra schema, public relation, extra extension or prepared transaction, and no `django_migrations`. This includes the absence of all synthetic tables. Stop on any mismatch or failed inspection. Preserve all artifacts and report the discrepancy for review. Leave the database and volume intact.
5. Review pip check, distribution versions, QR SVG, Django target guard, system checks, migration drift and the fresh migration plan. Type `BASELINE` only after confirming the plan and target. The runner repeats the read-only check, writes `private/baseline.started` before migrating, creates the existing synthetic history, captures `upgrade.before`, `upgrade-before.dump` and `baseline.graph`, and runs the scheduling audit. Require nonempty evidence, successful exit and `private/baseline.ok` containing the current staged tree. A partial write or start marker blocks another resume. Stop for supervisor review at the baseline gate.

### Portal handoff

The correction adds no UI, migration, seed, worker, dependency or build. The baseline uses the existing isolated synthetic setup. Portal verification is **BLOCKED** pending technical gates, synthetic fixtures and separate approval. Once authorized, use the [integrated manual checklist](#integrated-manual-acceptance) and [C01–C05](ACCEPTANCE_PORTAL_PHASE1C.md) on **http://127.0.0.1:19081**. Start at `/account/login/` with the manifest roles. Check Trade payment totals and Sales/MAC restrictions on `/order/list/`, Trade Save and Preview on `/order/quick_gio/`, readiness, proposals and comments on `/order/quick_packing/<DRAFT>/`, and scoped policy and Center reads on `/workflow/scheduling/` and `/order/scheduling-center/`. Verify both modern print URLs and scans with Sales and denial for restricted users. Use English LTR 1440 and Persian RTL 375. Require readable controls, retained edits, scoped data and no report writes. Record the owner's results separately by tree, role, viewport and scenario. **Runtime and manual acceptance remain pending.**

## INT-MEJOMBA-01-FIX-04

**2026-12-24 · Supervisor review pending.** On tree `9ad7cac5f4e310c547700a796efd94910ce782ea` the owner reported successful resource and isolation checks, the PostgreSQL target guard, pip check, qrcode 7.3.1 import and initial SVG generation. Django check reported six known warnings. `makemigrations --check --dry-run` stopped the baseline before migration execution. The separate `makemigrations --dry-run --verbosity 3` returned 0 and proposed four changes. The owner reported no `baseline.started`, `baseline.ok`, `baseline.graph` or `upgrade.before`. The current catalog still requires a fresh check.

### Inherited field definitions

The target `d9819c5c879f83658acce240e6de95c9597a61f5` and the approved pre-correction tree agree on all four live fields, their Persian translations and the historical definitions. The target has 813 local migration nodes and the pre-correction tree has 820. The corrected graph has 823. Each graph has one leaf per local app in the static dependency review.

| Historical field | Current definition | Integrated migration and parent |
| --- | --- | --- |
| `micmod_base.Quotation.can_observe` from 0099 | `BooleanField(default=False)` replaces the historical Python default `True` | `0111_alter_quotation_can_observe` after `0110_quotation_sale_type_multi_condition` |
| `order.Order.pay_operator` from 0101 | `CharField(blank=True, null=True)` with ordered choices `mac` → مک, `luise` → لویس, `iranpaid` → iranpaid. The label changes from مسئول خرید to مسئول پرداخت. | `0151_alter_order_pay_operator` after `0150_packing_comment`. The target proposal was 0147. |
| `transportation.Packing.transportation_method` from 0013 | `CharField(default='air', max_length=20, verbose_name='روش حمل')` with the four choices below | `0017_alter_packing_transportation_method_and_more` after `0016_train_method` |
| `transportation.TransportationCalender.shipment_type` from 0013 | `CharField` with the same four choices and no explicit length or default | Same transportation 0017 |

The ordered choices are `express` → حمل اکسپرس, `air` → حمل هوایی, `sea` → حمل دریایی and `train` → حمل زمینی. Only the last display label changes from `train`. The migrations contain four `AlterField` operations. Expect no physical column change, data SQL, backfill, code conversion or change to existing values. A saved `True` stays true. The live model already defaults new quotations to false. The separate order transport choices and uppercase trade codes retain their existing definitions.

### Resume the existing baseline

1. After supervisor approval, review `private/INT-MEJOMBA-01-FIX-05.md`, the tree and patches, `owner.sh` and `migration_gate.py`. Use the existing lab with exclusive access. The [FIX-03 resource checks](#historical-fix-03-recovery) still apply. Require the exact clean target clone, branch, project, mounts, image, internal network, healthy services and fresh PostgreSQL 19 database `ph1c_upgrade` owned by `ph1c_qa`. Stop on any prior marker, evidence or catalog mismatch. Preserve the existing resources.
2. Run only the baseline action below. Review pip, QR, Django checks and the complete dry-run. The runner requires a successful `makemigrations --dry-run --verbosity 3` and independently runs Django's all-app migration autodetector against the target graph. Only the three expected proposals with exactly four ordered `AlterField` operations may pass. It compares dependencies, operation type, model and field names, `preserve_default` and the full field class path, arguments and keyword values. The [FIX-05 gate](#int-mejomba-01-fix-05) validates the optional bound field name separately. Any missing, extra or altered operation blocks replay. The target checkout stays read-only.
3. Review the historical migration plan. Type `BASELINE` only for the target plan. The runner repeats the initial database check, records `baseline.started`, replays the historical files, creates the existing synthetic history, saves the dump, graph and fingerprints, audits and writes `baseline.ok`. Stop at that gate for review. A partial write requires review and blocks another resume.

```bash
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh resume-baseline
```

### Upgrade and focused verification after separate approval

1. Run `bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh upgrade` only after accepting the baseline evidence. The integrated `makemigrations --check --dry-run` must exit 0. Require exactly ten forward migrations. The runner checks the actual executor plan before and after the prompt. The order chain is `0147_order_allocation_events`, `0148_scheduling_saved_view`, `0149_packing_proposal`, `0150_packing_comment`, `0151_alter_order_pay_operator`. The workflow chain is `0014_calendar_registry`, `0015_calendar_day_data`, `0016_policy_calendar_link`. The remaining two are the micmod_base 0111 and transportation 0017 listed above. Independent chains may interleave.
2. Review the runner's dedicated `sqlmigrate` output for `micmod_base 0111_alter_quotation_can_observe`, `order 0151_alter_order_pay_operator` and `transportation 0017_alter_packing_transportation_method_and_more` on the integrated mount. Expect only comments and optional transaction boundaries. The runner stops on any other SQL. Review the four field definitions and type `UPGRADE` only after the plan and SQL agree.
3. Compare the eleven table counts and fingerprints before and after. They include the original eight tables plus `micmod_base_quotation`, `transportation_packing` and `transportation_transportationcalender`. Empty tables alone cannot prove value preservation. Require the post-upgrade model check, empty remaining plan, audit, clean installation with strict model checks, matching migration graphs and enabled guards.
4. The owner `tests` action includes `order.test_inherited_migration_drift` on fresh `test_ph1c_upgrade`. Its PostgreSQL round trip reverses only the three corrections, creates isolated rows, restores the full graph and checks column descriptions and exact values by ID. Require true and false quotation flags, null, blank and all three payment codes, all four transport codes in both models, and live field definitions matching migrated state. Review the existing quotation, payment, packing and train regressions and complete suite counts. Keep the existing browser, fixtures, performance and manual gates. Record actual SQL and results before acceptance.

### Existing portal regression

No new UI, production seed, worker, dependency or build accompanies this correction. After all prerequisites and separate approval, use the synthetic manifest on **http://127.0.0.1:19081**. Sign in at `/account/login/` with the respective QA account. Repeat in English LTR 1440 and Persian RTL 375. Check readable labels, mirrored layout and contained scrolling. Record each result by tree, role and viewport.

1. As Sales with quotation view access open `/micmod_base/quotation/view/<quote.id>` from `documents.quote.detail`. In Information, check the observation checkbox between Notify number and prepayment. The synthetic quote defaults to unchecked. Reload and verify the value and surrounding fields. Check the existing print and restricted access cases in the integrated checklist.
2. As Trade open `/order/list/`. Use Scheduled above the table and the manifest forecast filter. Check the two payments totaling 115 USD, then USD-25 alone and 25 USD. Reload and compare the selected Trade Excel and full exports. Repeat as Sales and MAC with existing access restrictions. The payment operator label and persisted codes are checked directly by the database test.
3. As the QA superuser open `/transportation/trade_transportation_calender/view`. In the form above the table check title, dates, capacity, shipment type and description. Open the selector beside capacity and inspect the four choices. Select train, verify حمل زمینی in Persian and cancel by reloading without submitting. Verify the table and filter still render. With a user lacking transportation permissions require denial. Repeat the existing Packing and GIO checks in the [integrated checklist](#integrated-manual-acceptance). Missing prerequisites are BLOCKED. Lost values, wrong labels, unauthorized disclosure or broken controls are FAIL.

**Static verification only.** Owner runtime, SQL, database, browser and portal results for FIX-04 remain pending.

## INT-MEJOMBA-01-FIX-05

The owner completed this baseline, upgrade and clean sequence. [FIX-06](#int-mejomba-01-fix-06) records the outcomes and supersedes the resume command.

**2026-12-24 · Supervisor review pending.** On tree `aa7bfdaf3c33bc2289e1418e2302ef2e7916729a`, the owner reported that `resume-baseline` reached the verbose dry-run with exactly four approved operations. The private gate stopped at `micmod_base.Quotation.can_observe`. The expected field deconstruction began with `None` and the autodetected one with `'can_observe'`. Both contained `django.db.models.BooleanField`, empty positional arguments and `{'default': False}`. The owner reported no migration execution, `baseline.started`, `baseline.ok`, `baseline.graph` or `upgrade.before`.

1. The private `migration_gate.py` now requires the deconstructed name to be `None` or exactly the operation's field name. All four comparisons retain the model, field name, full class path, positional arguments and keyword values. Exact operation type, `preserve_default`, apps, counts, migration names and dependencies remain required. The FIX-04 exception still applies only to the pinned historical target. Integrated model checks remain strict.
2. The owner observed startup messages `MAIN DB:  ph1c_upgrade` and `import item .....`. The earlier SQL capture combined them with command output. The private `owner.sh` now sends each Django `call_command('sqlmigrate', ...)` result to its own `StringIO` stream. Startup diagnostics stay visible. The runner prints the full captured SQL and checks every line. Only blanks, line comments and standalone `BEGIN;` or `COMMIT;` are allowed. A failed command, empty stream, unexpected line or executable SQL stops before `UPGRADE`. This is a preventive correction. The owner has yet to reach SQL review.
3. After supervisor approval, review the new tree and `private/INT-MEJOMBA-01-FIX-05.md`. Run the command below in the existing lab. Require the [baseline resource and freshness checks](#resume-the-existing-baseline), exact four-operation verification and historical plan before typing `BASELINE`. Stop at `baseline.ok` for review. A partial write or prior evidence blocks a retry. The [ten-migration upgrade and SQL checks](#upgrade-and-focused-verification-after-separate-approval) require separate approval.

```bash
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh resume-baseline
```

Static checks used synthetic field tuples and SQL streams. The three approved migrations and all application code remain intact. This runner correction introduces no UI, migration, seed, worker or deployment change. Portal acceptance remains blocked pending the technical gates and synthetic fixtures. After separate approval, use the [existing portal regression steps](#existing-portal-regression) on **http://127.0.0.1:19081**. Check Sales quotation observation, Trade and restricted payment access, the superuser transport selector and Packing/GIO in English LTR 1440 and Persian RTL 375. Record owner observations separately from static checks.

## INT-MEJOMBA-01-FIX-06

**2026-12-24 · Supervisor review pending.** The owner reported PASS for baseline, upgrade and clean installation on `dacb9be2d01c624c3cb8b08335ada4f0d2da7d3a`. The archived records show 862 baseline migrations, 872 on each integrated database, matching inventories and 23 enabled triggers, and identical before/after fingerprints for eleven tables. The owner reported pip check, qrcode 7.3.1 and QR SVG helper success. The original gate files belong to FIX-05.

The full `private/combined.log` and `combined.json` show 666 discovered and executed in 312.631 seconds, 18 failures, 10 errors, zero skips, runner exit 1 and capture exit 0. The log contains 28 failure/error entries across 18 distinct methods, including 13 subtest entries. The old parser missed `Found 666 test(s).` and subtracted entries from methods. Its 638 figure is unreliable. The new parser accepts the actual discovery line, checks unique matching counts and exit statuses and reports an exact successful method count only on a clean pass. Django reported destruction of `test_ph1c_upgrade`. Verify actual teardown before testing.

### Corrections and scope

- `order/test_order_cancellation_save.py` uses an isolated real order and comments, binds the form to the locked reload and checks persisted cancellation, manual clear, history non-reuse and invalid approvals. The fifteen entries arose when the simple test tried to enter the transaction.
- `order/test_trade_payment_schedule_orm.py` uses database isolation for the ContentType query and checks forecast and currency projections, deferred fields and the existing two-query budget.
- `order/test_datatable_export.py` reuses seeded groups, including `packing_viewer` from order 0130. The MAC test checks the stored quantity of five and exact float-rendered link text, with and without viewer access. Sales export parity, nullable relations and payment restrictions remain covered.
- `factor/test_modern_print.py` and the private fixture helper use a numeric SKU matching the print item's primary key. Normal Item creation sets this value, the SKU form disables editing and the importer supplies both identifiers from the same code. Quotation creation stores the item string and FK. The inquiry form queries an Item FK. The synthetic alphanumeric print key bypassed this contract. The separate `QA-100` Packing search item remains available. The Sales order, invoice and quotation share the print item. Review [print access](../../factor/PRINT_ACCESS.md) and [order list checks](../../order/ORDER_LIST_FIX.md).
- Both `test_legal_profile_print.py` modules use QuerySet specifications and assert the scoped lookup and exact pk. `order/test_inherited_migration_drift.py` uses historical `custom_objects` from micmod_base 0010. The live model, migration files, application behavior, permissions and locking are intact. No new UI, migration, production seed, worker or deployment change.

### Owner recovery and retesting

After supervisor approval, review `private/INT-MEJOMBA-01-FIX-07.md`, both FIX-06 and FIX-07 patches, the private runner and helpers. Use only the existing lab with exclusive access. Run each command separately and stop on the first failure.

```bash
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh recover
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh focused
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh tests
```

1. **Recover.** Require the owner lock, exact old and new trees, the approved test and documentation delta, intact original evidence and no later activity. Check the existing project, mounts, image, isolation and database identity. Require only the idle web process and zero test databases and sessions. The runner compares both live migration and trigger inventories, checks the eleven upgrade fingerprints, strict model and migration checks and scheduling audit. The original `baseline.started`, `baseline.ok`, `upgrade.ok` and `clean.ok` retain the old SHA. The runner moves the failed pair into `private/failed-<old-tree>/`, checks both hashes and records the basis in `recovery.json` with a separate `recovery.ok` for the corrected tree. Any mismatch blocks reuse. Preserve the environment and request separate database verification if compatibility cannot be established.
2. **Focused.** Require recovery and a fresh `test_ph1c_upgrade`. The runner executes `order.test_order_cancellation_save`, `order.test_trade_payment_schedule_orm`, `order.test_datatable_export`, `factor.test_modern_print.DocumentPrintAccessTests`, `factor.test_legal_profile_print.LegalProfileFactorPrintTests`, `micmod_base.test_legal_profile_print.QuotationLegalProfilePrintTests` and `order.test_inherited_migration_drift`. Review `focused.log`, `focused.json`, matching discovery and execution totals, both exit codes zero, no skips, errors or failures and actual teardown. Require `focused.ok`.
3. **Combined.** Require the focused gate and another fresh `test_ph1c_upgrade`. Run the original full suite with normal migrations and teardown. Require 666 discovered and executed, zero failures, errors, skips, expected failures or unexpected successes, both exits zero and confirmed absence of the test DB. Check `combined.log`, `combined.json` and `tests.ok`. Stop for review. The later LiveServer, Chrome, fixture, performance and portal actions require their earlier gates and separate approval.

### Manual acceptance after technical gates

**NOT RUN on FIX-06.** Use the [integrated checklist](#integrated-manual-acceptance) and [existing regression steps](#existing-portal-regression) on **http://127.0.0.1:19081** after synthetic fixture preparation. Sign in at `/account/login/` with the manifest roles. Record each result by tree, role, language and viewport. Check English LTR 1440 and Persian RTL 375, readable labels, mirrored controls, contained scrolling and retained values.

1. Open `/order/list/` as Trade. Select Scheduled and the forecast filter above the grid. Require 115 USD before forecast filtering and 25 USD for USD-25 alone afterward. Check the same rows in Trade Excel and full exports. Repeat as Sales and MAC with restricted financial fields absent. Check nullable item and workflow cells and scoped Packing links. Use the [order acceptance steps](../../order/ORDER_LIST_FIX.md#int-mejomba-01-fix-06).
2. On `/order/view/safe/<id>/` use a separately authorized synthetic order with Trade approval and Sales cancellation permissions. Check the cancellation banner above the form and comment panel below it. Verify the one-time approval, manual clear and subsequent save described in the order guide. Missing access or a suitable isolated record is BLOCKED.
3. As Sales open the manifest quote and invoice and select profile 0 in the print toolbar. Verify `print.sku`, QA-PRINT-PART, quantity 2, price 50 and total 100 RMB. Compare both modern QR scans and legacy pages. Require restricted access denial and no partial bulk output. Keep `QA-100` and `QA-PART` for the Packing picker. Record manual observations independently of the suite results.

## INT-MEJOMBA-01-FIX-07

Historical recovery procedure. The [FIX-13 checkpoint](#int-mejomba-01-fix-13) supersedes its pending status and all earlier owner commands for the existing lab.

**2026-12-24 · Supervisor review pending.** Before owner execution, the supervisor identified a false positive in the FIX-06 recovery guard. The `fixtures.*` and `performance.*` patterns matched `fixtures.py`, `fixtures.FIX-05.py`, `performance.py` and `performance.FIX-05.py`. The guard would stop before database revalidation.

The private runner checks symlinks before classifying entries and allows only these four exact helper names as regular files within the two prefixes. Later-stage logs, results, locks, markers, temporary files, credentials, manifests and unexpected names under the guarded prefixes still stop recovery. The owner lock must be free of symlinks before opening it. The original FIX-05 gate records and failed log pair remain the recovery inputs. The private helper verifies the FIX-05 to FIX-06 and FIX-06 to FIX-07 patches separately and checks the cumulative scope against the same approved paths.

Static inspection matched all four false positives and cleared the actual directory inventory under the new rule. Synthetic cases rejected 33 runtime and lookalike names, symlinks and non-regular helper entries. **Owner recovery and runtime checks remain pending.** After supervisor approval, run only the recovery action first.

```bash
bash /tmp/ph1c-int-zT8s1lQx/private/owner.sh recover
```

Require the [FIX-06 live revalidation and archive checks](#owner-recovery-and-retesting) before accepting `recovery.ok`. Stop on any mismatch. No new UI, application, test, migration, seed or worker change accompanies this correction. The [existing portal checks](#manual-acceptance-after-technical-gates) remain blocked pending the technical gates and synthetic fixtures.

## INT-MEJOMBA-01-FIX-13

The isolated rehearsal used `rehearsal/ph1c` with target `d9819c5c879f83658acce240e6de95c9597a61f5` and feature `e09dc7b34a48940f261967c461011f2b72b77be0`. The pre-1C backup is `ff7181cae3d8cefacaf2e11a667b6ce753bf996e`. Technical evidence belongs to the staged tree `6ca3f489ccdd9a05bb73e4406145c80c9e0aefc3`. A later documentation-only checkpoint must identify its own tree separately, compare the complete diff with the tested tree and retain the original app, test and migration evidence. The earlier proposed scope and recovery instructions are historical. The final documentation-only tree is identified in the checkpoint record and integration commit. The tree cannot contain its own final hash.

The owner passed baseline, upgrade and clean database gates on FIX-05 tree `dacb9be2d01c624c3cb8b08335ada4f0d2da7d3a`. The FIX-07 compatibility record covers the test and documentation delta. Both integrated graphs contain 872 migrations and both trigger inventories have 23 enabled entries. The owner passed 56 focused, 666 combined and one LiveServer execution, 723 in total, with zero failures, errors or skips. Chrome passed English LTR 1440 and Persian RTL 375. The shared flatpickr issue remains deferred. Synthetic fixture creation succeeded. The supervisor confirmed final technical acceptance. The private evidence includes the original failed suite, all recovery markers and archives, the two FIX-12 captures and the final FIX-13 benchmark.

- FIX-08 corrected the missing WorkflowForecast import after fixture rollback. The owner recovered the failed capture and created the synthetic data.
- FIX-09 isolated read-only autocommit and guarded physical reconnects after response cleanup closed the connection. Its first recovery stopped on an identifier assertion. FIX-10 corrected catalog identifier quoting. The owner recovered with a post-fixture reference for all 201 public tables.
- FIX-11 corrected the fixture-date expectations after the partial-readiness count failure. The owner recovered the second empty capture. The retry found a displaced descending page. FIX-12 recovered the third capture and measured all cases. Sixteen cases matched. The remaining differences were the descending page and Trade Excel field selection. The diagnostic confirmed that the SQL and response orderings matched. E was queued, F stale and G discrepant.
- FIX-13 accounted for the implicit USD-25 allocation forecasts on 2027-01-10 and preserved both multipart field selections. The owner completed 18 cases, 54 direct and six nested samples with 32 plans. All 201 table fingerprints and the original 11 matched. Trade Excel returned the exact headings شماره سفارش and آینده (پرداخت نشده), followed by A05-2 and 25 USD. The prior fixture and performance failure messages are historical. The private runners and evidence inventories preserve the earlier failure records. The accepted report is validated by the FIX-13 host validator.

The owner accepted the demonstrated functional and technical behavior and authorized proceeding toward integration into mejomba_dev. The explicit exception defers outstanding manual acceptance to a separate private system after integration using an authorized copy of the latest production backup. The [private-system checklist](INT-MEJOMBA-01-PORTAL.md) and [test matrix](TEST_MATRIX.md#int-mejomba-01-fix-13) govern those checks. This decision covers the integration checkpoint. Main and production require separate approvals.

The owner reported that the portal launched. The original report check failed before database comparison because Docker required the PID column. PORTAL-FIX-01 corrected the private runner to request PID and command arguments, preserving the active session and the original evidence. Its offline checks passed. The corrected report comparison is **NOT RUN**. Earlier credentials failed. The private file checksum verified the current synthetic credentials file, and a successful login was not reported. Current login verification is **NOT RUN**. Remaining manual checks and both QR scans are **DEFERRED BY OWNER**. No manual pass is inferred from the automated Chrome results.

The owner deferred [PERF-ORDER-EXPORT-01](../../order/ORDER_LIST_FIX.md#perf-order-export-01). The runtime used qrcode 7.3.1 with the owner-reported package and SVG checks passing. [Separate pin maintenance](../../factor/PRINT_ACCESS.md#qrcode-pin-maintenance) remains deferred. No build, dependency change, migration, seed, worker or application change accompanies this documentation checkpoint.

At final supervisor review, verify the documentation-only tree, both parents and live GitHub branch tips. The owner creates one reviewed integration commit with the pinned mejomba_dev parent first and the frozen feature parent second. Stop if either parent or the merge base changes. Publish only to mejomba_dev with a lease on the reviewed destination and verify the resulting remote commit. Main and production remain separate owner decisions. Before release, review the no-build file inventory, effective mounts and image identities, dependencies, static assets and translations, media protection, schema and triggers, restart, backup and restore evidence. Keep private QA material outside the release.
