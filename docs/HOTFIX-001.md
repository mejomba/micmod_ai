# HOTFIX-001 | New Factor Type 1 inheritance

## HOTFIX-001-FIX-01 | Baseline correction, 2026-12-27

The original guide and release recommendation in be89cde1f3a537137557cd653a74116f139406f7 used the incorrect main baseline 3d1db3d52241aa089761ddb5ed74b7f052a11b49. This guide supersedes them. All hotfixes start from the latest verified origin/mejomba_dev. The sole integration target here is mejomba_dev.

Verified GitHub user mejomba, fetched a29043257b93d84afe45676f36166bd3a1b64b92 and matched the live branch. Local backup backup/pre-hotfix-001-fix-01-a2904325 matches it. Created hotfix/001-factor-official-inheritance in /tmp/hf001fix. Applied only the source commit with git cherry-pick -x. Kept the entire target legacy layout follow-up in MULTI_CONDITION_SALE_CURRENCY_RATE.md and appended the hotfix reference. No implementation conflicts.

Preserved /tmp/micmod-hotfix-001 on hotfix/001-factor-official at the source commit, clean. The original workspace remains on feature/workflow-scheduling-engine at e09dc7b34a48940f261967c461011f2b72b77be0 with two tracked Docker modifications and nine untracked files. No changes to the scheduling lab on port 1000.

## Contract and review gate

The quotation JSON lacked is_official. In factor/templates/factor/safe_factor_create.html the mapped setter changed value while the price calculator reads checked. Import a JSON Boolean from factor/views.py into the enabled checkbox, then use the existing row calculator after import and manual edits. Keep the existing payment event, discounts, items, currency, customer, permissions and FactorEditForm POST processing. An unchecked checkbox omits the key. An authorized manual choice wins. No schema, historical record, worker or build changes.

The original 51-test results and simulated Chrome test apply to the old branch only. Integration validation and manual acceptance are pending. Block release until the added Boolean is protected by quotation document scope. See the follow-up verification record below.
