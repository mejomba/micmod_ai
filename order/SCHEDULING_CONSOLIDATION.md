# Phase 11C — shipment consolidation planning

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

Use the full-width planner below the Phase 11A/11B table on the Quick GIO or editable Quick Packing page. Choose days (0–90, default 3), optional supplier/brand/transport/search filters, grouping and Compare. Quick buttons 0/1/3/7/14 apply the horizon. No automatic scan when opening the editor. The horizon includes today and the deadline in the portal time zone.

- Ready now comes from the existing allocation/capacity query, not forecasts. GIO additions come from the stored current entry forecast. Packing additions exclude live selectable capacity; a valid full readiness forecast within the horizon can include all remaining units. First readiness alone can include at most existing unconsumed GIO quantity, capped by the existing validator. Old observed-ready snapshots are ignored.
- Overdue, missing, later and discrepant future quantities are reported as exclusions. A partly included order may have excluded units too. Orders with ready and future quantities appear in both counts; the combined count is distinct and quantities are disjoint.
- Weights use final_item, ItemWeight precedence and summarize_weights validity rules. Null/negative/nonfinite weights are unknown. Explicit zero is valid; if all included rows in a category are unknown, show a dash. Mixed totals include only known weights and a missing-row count. Saved GIO effective/manual/calculated weight still uses GIO.get_weight_summary in the existing weight panel. It is not apportioned or summed into the estimated scenario.
- Group by supplier (MAC takes precedence), order brand, or order transport method. IDs distinguish groups with identical labels. Order has no verified shipment origin; Packing.origin is a document field, not evidence for future unallocated orders. Origin grouping is not offered without a reliable order-level source.
- Grouping does not guarantee shipping compatibility. No freight quote, document creation, allocation/forecast changes or Sepidar calls.
- Existing permissions and scope rules are reused (Packing creation permission also required). SQL projects and streams one row per order; aggregation is server-side, memory scales with groups. Group results paginated 25 at a time. Performance on production data remains to be measured.

Tests: python manage.py test order.test_consolidation order.test_gio_planning order.test_packing_planning -v 2

No migration, seed, queue drain or backfill.
