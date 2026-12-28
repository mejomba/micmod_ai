# HOTFIX-001-FIX-02 | Owner verification and acceptance

[Module history and separate known issues](HOTFIX-001.md) records the previous owner gate and historical Codex runs. The owner subsequently reported FIX-02 passing after a web restart. See the [FIX-03 handoff](HOTFIX-001-FIX-03.md) for the current gate. Only the shared isolation checks below carry forward. Historical suite counts and draft commands apply to fe9174f8 only.

## Static finding and scope

The safe create template inherits partials/base_level2.html through layout/default.html to _templates/layout/master.html. Line 9 of master puts a meta element named description before #main-form. The old document-wide first match assigned a value property to that element. It never reached the submitted textarea. The workflow note uses wf_description and item names have formset prefixes. The shared render_field_by_order tag and partial render FactorEditForm's editable description as #id_description. Stage-zero sales can edit it. Hidden and display-only fields remain governed by the form. Existing instances lose the editable quotation selector. The scoped prefactor_json already returns text or an empty string. The safe POST validates and saves the form. Static inspection found no later description reset.

Only factor/templates/factor/safe_factor_create.html changes application behavior. The setter now searches #main-form and requires an enabled, writable textarea for description. The row confirmation moves to the cancellable Select2 selecting event because select already committed the new ID. The separate payment replacement prompt retains its existing meaning. Accept both prompts for full replacement. No changes to the Type 1 Boolean, price handler, schedule editor, quotation access check or existing draft page.

## Historical FIX-02 preflight

Run in a dedicated Bash shell on the original lab host. Stop on any failed command, unexpected result, new skip, drift, wrong service or missing prerequisite. Preserve sanitized logs and all previous drafts. Never reset a volume, run the old seed, print credentials, touch port 1000 or use a production service. Use the existing private wrappers, local image, Chrome, Python 3, Node, Playwright Core and running isolated project only. Compare HEAD with the FIX-02 commit supplied in the handoff.

```bash
set -euo pipefail
cd /tmp/hf001fix
l=/tmp/hf001lab
old=b74a8b81552e5cdf870fe212d3f97875083620d3
target=a29043257b93d84afe45676f36166bd3a1b64b92
test "$(gh api user --jq .login)" = mejomba
test "$(git remote get-url origin)" = https://github.com/mejomba/micmod_ai.git
test "$(git branch --show-current)" = hotfix/001-factor-official-inheritance
test "$(git rev-parse HEAD^)" = "$old"
test "$(git rev-parse backup/pre-hotfix-001-fix-02-b74a8b81)" = "$old"
test "$(git rev-parse origin/mejomba_dev)" = "$target"
test "$(git ls-remote origin refs/heads/mejomba_dev | cut -f1)" = "$target"
test -z "$(git status --porcelain)"
git log -1 --format='%H %s'
git diff --check "$old" HEAD
```

## Shared isolation checks

Continue in the same shell with the verified checkout and lab variable. Stop after the next two command blocks when following FIX-03.

```bash
test -x "$l/dc" && test -x "$l/portal" || exit 1
test -r "$l/credentials.json"
test "$(stat -c %a "$l/credentials.json")" = 600
test -d "$l/node_modules/playwright-core"
test -x /usr/bin/google-chrome
"$l/portal" ps
test "$(docker port hf001fix-nginx-1 8000/tcp)" = 127.0.0.1:11001
test "$(docker network inspect hf001fix_live --format '{{.Internal}}')" = true
for svc in web db redis nginx; do
  cid=$("$l/portal" ps -q "$svc")
  test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$cid")" = hf001fix
  docker inspect -f '{{.Name}} {{.State.Status}} {{range .Mounts}}{{.Source}} -> {{.Destination}} {{end}}{{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{end}}' "$cid"
done
```

Require healthy DB and Redis, running web and nginx, only hf001fix_live for web/db/redis, private hf001fix_postgres_data and /tmp/hf001fix mounted at /app. nginx may also use hf001fix_frontend. Verify both wrappers use project hf001fix and this worktree. Stop if shared, ambiguous or stale. Compare the mounted template and check settings before queries. The template is bind-mounted. If cached, the owner may restart only this project's web with `"$l/portal" restart web` and repeat the checks. No build.

```bash
tpl=factor/templates/factor/safe_factor_create.html
"$l/portal" exec -T web cat "/app/$tpl" | cmp - "$tpl"
media=$(mktemp -d "$l/media-XXXXXX")
runweb() { "$l/dc" run --rm --no-deps --pull never -T -v "$media:/app/media" web python manage.py "$@"; }
guard="from django.db import connection as c; t=(c.vendor,c.settings_dict['HOST'],c.settings_dict['NAME'],c.creation._get_test_db_name()); print(t); assert t==('postgresql','db','portal_test','test_portal_test') and c.settings_dict['TEST'].get('MIGRATE', True)"
runweb shell -c "$guard"
"$l/portal" exec -T web python manage.py shell -c "$guard; from django.db import connections; s=connections['sepidar'].settings_dict; assert (s['HOST'],s['NAME'])==('db','hf001_stock')"
dbread() { "$l/portal" exec -T db psql -X -v ON_ERROR_STOP=1 -U portal_test -d portal_test -Atc "$1"; }
test "$(dbread 'SELECT current_database()')" = portal_test
absent() { test "$(dbread "SELECT count(*) FROM pg_database WHERE datname='test_portal_test'")" = 0; }
absent
"$l/portal" exec -T web python manage.py migrate --check
curl -fsS -o /dev/null http://127.0.0.1:11001/account/login/
```

## Historical FIX-02 test commands

Run the mandatory clean suite once with migrations enabled. No concurrent runner, --keepdb, deletion confirmation or migration bypass. If interrupted or a test DB already exists, stop for review. The suite includes factor.test_hotfix_001 (15 expected). For a separate clean diagnostic only, use `absent && runweb test factor.test_hotfix_001 -v 2`. Any disagreement blocks release.

```bash
runweb test factor micmod_base payment inquiry order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm -v 2
absent
node --test factor/tests_js/*.cjs inquiry/tests_js/*.cjs tools/test_trade_payment_calendar.js
python3 factor/browser_hotfix_001.py
```

Expect 224 Django passes (221 plus three in factor/test_hotfix_001.py), five JS files and one Chrome component pass in factor/browser_hotfix_001.py. Require zero failures, errors or skips. The component uses simulated responses and a real metadata collision. Review existing warnings separately.

## Additive portal samples and real browser

Only after the checks above, use the existing 8101 owner and HF001 purchase group. The helper uses one transaction with bulk inserts for synthetic data, checks existing samples on repeat and rejects conflicts. It does not update or remove records. Do not retry a conflict by deleting data. Keep 8101–8103, existing orders and prior drafts intact.

```bash
"$l/portal" exec -T -e HF001_FIX02=hf001fix web python manage.py shell -c 'from factor.fixtures_hotfix_001_fix02 import prepare; prepare()'
log=$(mktemp "$l/fix02-XXXXXX")
NODE_PATH="$l/node_modules" HF001_CREDENTIALS="$l/credentials.json" node factor/browser_hotfix_001_portal.cjs | tee "$log"
ids=$(sed -nE 's|^PASS selection.* /factor/view/safe/([0-9]+)/$|\1|p' "$log" | paste -sd, -)
test "$(grep -c '^PASS ' "$log")" = 7
"$l/portal" exec -T -e FIX02_IDS="$ids" web python manage.py shell <<'PY'
import os
from factor.models import Factor
ids = list(map(int, os.environ['FIX02_IDS'].split(',')))
assert len(ids) == len(set(ids)) == 5
expected = [(8101, True, 'HF001-8101', 180, 1980), (8102, False, 'HF001-8102', 0, 1800),
            (8101, False, 'Manual HF001-8101', 0, 1800), (8102, True, 'Manual HF001-8102', 180, 1980),
            (8203, False, '', 0, 3700)]
for pk, (q, flag, text, tax, total) in zip(ids, expected):
    f = Factor.objects.get(pk=pk, creator_user__username='hf001sales')
    assert (f.q_id, f.is_official, f.description or '') == (q, flag, text)
    assert f.payment[-2:] == (tax, total)
    line = f.factoritem_set.get()
    src = f.q.quotation.get()
    assert (line.qi_id, line.goods_code_id, line.quantity, line.price, line.discount_per_item) == (src.pk, src.goods_code_fk_id, src.quantity, src.final_price, src.discount_per_item)
    assert (f.q.description or '') == ('' if q == 8203 else 'HF001-' + str(q))
    assert f.q.is_official == (q == 8101)
    print('PASS saved draft', pk)
PY
git status --short --branch
```

Expect seven integrated checks including five new draft redirects and reloads, plus five database checks. No mocked portal calls. Use only IDs printed by this run. Preserve partial runs. Compare page errors with the documented historical issues and investigate any new failure. Never use draft IDs 8–11 as new evidence.

## Manual acceptance matrix

Use http://127.0.0.1:11001/account/login/ with private lab credentials. Use hf001sales, a sales_user with Factor and FactorItem add/change/view, factor.cp_factor_sales, factor.cp_factor_item_sales and quotation view. Use a separate private session for hf001denied with no Factor grants. All paths below use http://127.0.0.1:11001. Keep additions, extra tax and official adjustment at zero. All samples use HF001 Demo 77001, Rial and multi-condition sale 53. Expect exactly one line and one manual cash row plus the system balance.

| ID | Description | Type 1 | Part / fixture SKU | Quantity × price | Discount per unit / document | Tax / total | Cash / balance | Receipt date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8101 | HF001-8101 | on | HF001-PN / 770010 | 2 × 1000 | 50 / 5% | 180 / 1980 | 25% 495 / 1485 | 2027-01-15 |
| 8102 | HF001-8102 | off | HF001-PN / 770010 | 2 × 1000 | 50 / 5% | 0 / 1800 | 25% 450 / 1350 | 2027-01-15 |
| 8201 | HF02 Alpha | on | HF02-A / 778201 | 3 × 2000 | 100 / 10% | 510 / 5610 | 40% 2244 / 3366 | 2027-02-01 |
| 8202 | HF02 Beta | off | HF02-B / 778202 | 4 × 1500 | 60 / 2% | 0 / 5640 | 30% 1692 / 3948 | 2027-02-02 |
| 8203 | empty | off | HF02-C / 778203 | 5 × 800 | 20 / 5% | 0 / 3700 | 20% 740 / 2960 | 2027-02-03 |

1. Open /micmod_base/quotation/view/8101 and /micmod_base/quotation/view/8102. Read /factor/prefactor/8101/json/ and /factor/prefactor/8102/json/ and repeat for 8201, 8202 and 8203. Check text, real Boolean and row values. The create goods input uses rows[0].goods_id, which is the portal key. The table identifies the source SKU.
2. Open /factor/view/safe/. Search the header Quotation selector for 8101. Check the visible Description textarea, Type 1 checkbox, customer, currency, document discount and sale type. Expand payment terms above the lines. Check the item, quantity, unit price, discount, supply control, tax and footer total against the table. Repeat with 8102 first in a fresh form.
3. Retest MAN-05. Replace 8101 with 8102 and back. On a fresh form select 8201, type Keep until confirmed and select 8202. Cancel the first replacement prompt and close the dropdown. The source must still be 8201 and the manual text, checkbox, item, totals and terms must be identical. Retry and accept row and payment replacement. Expect the complete 8202 row above including HF02 Beta. Return to 8201 and check every value again. Type stale text, replace with 8203 and confirm. Expect an empty textarea and only the 8203 line and terms.
4. Save separate imported, manually edited and cleared samples with Save Draft in the fixed footer. Use no allocation or workflow advance. Follow /factor/view/safe/<new-id>/ and refresh. Check the exact text, source, tick, item, totals and terms. Reopen an older draft at /factor/view/safe/8/ without saving. Its previous text must remain unchanged, including any historical blank. Recheck sources. Repeat with manual Type 1 overrides on 8101 and 8102. Expect the opposite totals and cash amounts shown above. Run the owner's pending MAN-06 against its original checklist and record separately.
5. Without a quotation verify manual editing, Add Row and Type 1. Check /factor/list/ search and paging and /factor/view/ and /factor/view/7/ legacy controls without saving. Check Tab, Space, label alignment, readable totals and fixed footer access in RTL and LTR at desktop and 390 × 844. No new clipping or overlap.
6. As sales expect 404 on /factor/prefactor/8103/json/ even if offered by search. Signed out expect login redirect on /factor/prefactor/8101/json/. As hf001denied expect 404 there and 403 on /factor/view/safe/. No unauthorized payload or save. The form regression covers forged display-only input.

Record each PASS, FAIL or BLOCKED with commit, role, URL, date, draft IDs and sanitized evidence. Any discrepancy blocks acceptance. Keep the known selector scope risk, nullable total_price, console errors and legacy safe-draft routing issue (HOTFIX-002) separate. No migration, worker, dependency, production seed or build. Rollback of this increment would restore the previous create template and its description defect while retaining the authorization guard. Leave all documents intact. Recheck the target and require owner technical results, manual approval and explicit integration authorization before any merge into mejomba_dev.
