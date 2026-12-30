#!/usr/bin/env bash
# Owner only. Run from the isolated HOTFIX-004 checkout, with exclusive lab access.
set -euo pipefail
umask 077
cd /tmp/hf004-sample-warehouse
mode=${1:?verify, prepare, before or final}
tip=${2:?accepted local SHA required}
root=/tmp/hf001lab
prior=$root/hf002-merged-MKdhJ6DW
previous=$root/hf003-ZyPqJcsS
base=4dcf22e4b57637903b3b30317440a2972e66454a
test "$(git branch --show-current)" = hotfix/004-sample-warehouse
test "$(git rev-parse HEAD)" = "$tip"
test "$(git rev-parse HEAD^)" = "$base"
test "$(git rev-parse backup/pre-hotfix-004-4dcf22e4)" = "$base"
test -z "$(git status --porcelain)"
test "$(cat "$prior/revision")" = 714b76466147d94819abc98f201bfa826145fcac
test "$(cat "$previous/revision")" = 495cb6047cde7ada0df5aa3a0cf2df196fa06618
test -f "$previous/verified"
grep -Fx 'HF003 FINAL PASS' "$previous/final.log"
test -x "$root/portal" && test -d "$prior/media" || exit 1
test -x /usr/bin/google-chrome
test -f "$root/credentials.json"
test -d "$root/node_modules/playwright-core"
test "$(stat -c %a "$root/credentials.json")" = 600
(cd "$root" && sha256sum --check <<'HASHES'
0f77d671edf03d0337672df0f663feca8698c386f9c28845935b85f1f0dc6d14  portal
6c807f915f983bd982f81864d09cff43061f7db43f4696e547f52a1b97206a5d  portal_settings.py
a5594c7d7987d8f181463e61c5e8ac42bf5909199a2f9f37f23f7d92cb652016  local.yml
5a103e70076392ab340d6a54518ca8e4ebb4765c1c0a53b93b20909a0888511e  portal.yml
773cf2588327c0193698da0ebf294a6433d41bc557fd168850e8054f122023a8  hf002-merged-MKdhJ6DW/merged_simulator.py
05540f9509875f97a17418b71a760c30f3b17838489df53bc61fe999363292c0  hf002-merged-MKdhJ6DW/runtime.yml
HASHES
)
case "$mode" in
  verify)
    lab=$(mktemp -d "$root/hf004-XXXXXXXX")
    echo "Record evidence directory $lab"
    mkdir "$lab/source"
    git archive "$tip" | tar -x -C "$lab/source"
    mkdir -p "$lab/source/media"
    echo "$tip" > "$lab/revision"
    ;;
  prepare|before|final)
    # Resolve only the source actually mounted by the verified lab, never the newest directory.
    current=$("$root/portal" ps -q web)
    source_path=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/app"}}{{.Source}}{{end}}{{end}}' "$current")
    lab=${source_path%/source}
    test "$source_path" = "$lab/source"
    [[ "$lab" =~ ^/tmp/hf001lab/hf004-[a-zA-Z0-9]{8}$ ]]
    test "$(realpath "$lab")" = "$lab"
    test "$(cat "$lab/revision")" = "$tip"
    test -f "$lab/verified"
    ;;
  *) exit 2 ;;
esac
override() {
  cat <<YAML
services:
  web:
    volumes:
      - $lab/source:/app:ro
      - $prior/media:/app/media
    environment:
      HF002_LAB: hf001fix
YAML
}
if [[ $mode == verify ]]; then override > "$lab/source.yml"; fi
override | cmp - "$lab/source.yml"
portal() { "$root/portal" -f "$lab/source.yml" -f "$prior/runtime.yml" "$@"; }
web() { portal exec -T web "$@"; }
manage() { web python manage.py "$@"; }
isolation() {
  local svc cid mounts
  test "$(docker network inspect hf001fix_live -f '{{.Internal}}')" = true
  for svc in web db redis nginx; do
    cid=$(portal ps -q "$svc")
    test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$cid")" = hf001fix
    test "$(docker inspect -f '{{.State.Running}}' "$cid")" = true
    if [[ $svc == nginx ]]; then
      test "$(docker port "$cid")" = '8000/tcp -> 127.0.0.1:11001'
      test "$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{println $k}}{{end}}' "$cid" | sed '/^$/d' | sort)" = "$(printf 'hf001fix_frontend\nhf001fix_live')"
    else
      test -z "$(docker port "$cid")"
      test "$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{end}}' "$cid")" = hf001fix_live
      if [[ $svc != web ]]; then
        test "$(docker inspect -f '{{.State.Health.Status}}' "$cid")" = healthy
      fi
    fi
  done
  test "$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql"}}{{.Name}}{{end}}{{end}}' "$(portal ps -q db)")" = hf001fix_postgres_data
  wid=$(portal ps -q web)
  mounts=$(docker inspect -f '{{range .Mounts}}{{println .Source .Destination .RW}}{{end}}' "$wid")
  test "$(wc -l <<< "$mounts")" -eq 4
  grep -Fx "$1 /app false" <<< "$mounts"
  grep -Fx "$prior/media /app/media true" <<< "$mounts"
  grep -Fx "$root/portal_settings.py /lab/portal_settings.py false" <<< "$mounts"
  grep -Fx "$prior/merged_simulator.py /lab/merged_simulator.py false" <<< "$mounts"
  docker inspect -f '{{json .Config.Cmd}}' "$wid" | grep -F '/lab/merged_simulator.py'
  web sh -ec 'test "$DJANGO_SETTINGS_MODULE" = portal_settings; test "$PG_HOST" = db; test "$PG_NAME" = portal_test; test "$SHOP_DB" = portal_test; test "$SEPIDAR_CUSTOM_API_HOST:$SEPIDAR_CUSTOM_API_PORT" = 127.0.0.1:9'
}
absent() {
  test "$(portal exec -T db psql -X -v ON_ERROR_STOP=1 -U portal_test -d portal_test -Atc \
    "SELECT current_database(),count(*) FROM pg_database WHERE datname='test_portal_test'")" = 'portal_test|0'
}
if [[ $mode == verify ]]; then
  isolation "$previous/source"
  manage shell -c 'from tools.hf002_lab import guard; guard()'
  absent
  old_image=$(docker inspect -f '{{.Image}}' "$wid")
  portal up -d --no-deps --no-build --pull never --force-recreate web
  test "$(docker inspect -f '{{.Image}}' "$(portal ps -q web)")" = "$old_image"
  portal restart nginx
fi
isolation "$lab/source"
files=(factor/services/supply.py factor/views.py factor/test_market_reduction.py
       order/models.py order/market_purchase.py order/views.py tools/hf002_lab.py tools/hf003_lab.py
       factor/test_unified_warehouse_reservations.py extra_data/models.py
       tools/hf004_lab.py factor/models.py sepidar/data.py factor/browser_hotfix_001_portal.cjs)
web sha256sum "${files[@]}" | cmp - <(sha256sum "${files[@]}")
curl --retry 20 --retry-delay 2 --retry-connrefused -fsS -o /dev/null http://127.0.0.1:11001/account/login/
started=$(docker inspect -f '{{.State.StartedAt}}' "$wid")
logs=$(docker logs --since "$started" "$wid" 2>&1)
grep -F 'HF002 MERGED SIMULATION ONLY - synthetic stock' <<< "$logs"
grep -F 'HF002 SIMULATION ONLY - legacy and coordinated' <<< "$logs"
manage shell -c 'from tools.hf002_lab import guard; guard()'
absent
if [[ $mode == verify ]]; then
  echo "$wid $started" > "$lab/web"
  sha256sum "${files[@]}" > "$lab/source.sha"
  manage migrate --check
  manage shell -c 'from tools.hf004_lab import preflight; preflight()'
  absent
  manage test order.test_market_purchase order.test_inherited_migration_drift factor micmod_base payment inquiry \
    order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm \
    api.supply_tracking.tests.test_services -v 2 2>&1 | tee "$lab/django.log"
  grep -E '^Ran 350 tests in ' "$lab/django.log"
  grep -Fx OK "$lab/django.log"
  grep 'Destroying test database.*test_portal_test' "$lab/django.log"
  absent
  node --test factor/tests_js/*.cjs inquiry/tests_js/*.cjs tools/test_trade_payment_calendar.js 2>&1 | tee "$lab/javascript.log"
  grep -E 'pass 5$' "$lab/javascript.log"
  grep -E 'fail 0$' "$lab/javascript.log"
  grep -E 'skipped 0$' "$lab/javascript.log"
  python3 factor/browser_hotfix_001.py 2>&1 | tee "$lab/chrome.log"
  grep '^PASS ' "$lab/chrome.log"
  # The accepted merged run located 8302 by table search after pagination changed.
  # Keep the entire tracked suite and all its original assertions in a private copy.
  mkdir "$lab/browser"
  ln -s "$lab/source/factor/templates" "$lab/browser/templates"
  sed '/if (id === 8302) await link.locator/i\      if (id === 8302) await page.locator("#quotation_list_filter input").fill(String(id));' \
    factor/browser_hotfix_001_portal.cjs > "$lab/browser/portal.cjs"
  grep -F '#quotation_list_filter input' "$lab/browser/portal.cjs"
  browser() { NODE_PATH="$root/node_modules" HF001_CREDENTIALS="$root/credentials.json" node "$lab/browser/portal.cjs" "$@"; }
  browser --verify-runtime 2>&1 | tee "$lab/runtime.log"
  browser 2>&1 | tee "$lab/navigation.log"
  test "$(grep -c '^PASS ' "$lab/navigation.log")" = 13
  touch "$lab/verified"
  echo "Technical checks complete. Evidence directory $lab"
else
  echo "Using evidence directory $lab"
  test "$(cat "$lab/web")" = "$wid $started"
  test ! -e "$lab/$mode.log"
  case "$mode" in
    prepare)
      manage shell -c 'from tools.hf004_lab import prepare; prepare()' 2>&1 | tee "$lab/prepare.log"
      grep '^HF004 PREPARED ' "$lab/prepare.log" ;;
    before)
      grep -q '^HF004 PREPARED ' "$lab/prepare.log"
      manage shell -c 'from tools.hf004_lab import verify; verify()' 2>&1 | tee "$lab/before.log"
      grep '^HF004 BEFORE ' "$lab/before.log" ;;
    final)
      saved=$(sed -n 's/^HF004 BEFORE //p' "$lab/before.log")
      test -n "$saved"
      portal exec -T -e HF004_BEFORE="$saved" web python manage.py shell -c \
        'from tools.hf004_lab import verify; verify(final=True)' 2>&1 | tee "$lab/final.log"
      grep -Fx 'HF004 FINAL PASS' "$lab/final.log" ;;
  esac
fi
