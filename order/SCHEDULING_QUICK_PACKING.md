# Quick Packing scheduling (Phase 11B)

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

- The existing picker remains the only way to select orders. Planning is a separate GET-only fragment on editable draft/create pages, with order/forecast permissions and existing Packing creation permission.
- Real quantities are calculated from active GIO and Packing children and active parents. Selection is capped by the legacy validator quantities, and anomalies (packed > GIO, GIO > required, packed > required) block new selection. Existing row edits keep existing rules. Scope follows the Phase 11A order access/MAC rules.
- Future quantity = remaining unpacked quantity minus currently selectable quantity. Fully packed orders are hidden except discrepancies. For partial capacity, use the stored full-readiness date for distance and filters; otherwise use first readiness, falling back to full readiness. Fully ready rows are dated today. Unknown dates stay visible without date filtering.
- Forecasts never grant selection. Earlier ready-now observations cannot serve as a future forecast after a return or allocation change. GIO stage entry is a different milestone. The display uses current stored revisions, not a recalculation.
- Weight is kg, using the final item's same weight source as the existing picker; calculated weight is for unpacked quantity. Missing weight is not zero.
- No migrations, seed, queue processing, backfill or external calls needed. Date input remains Gregorian; displayed dates follow portal language. Counts overlap. Tests: python manage.py test order.test_packing_planning -v 2.
- Layout: planning is a full-width sibling after the existing flex split, within the details tab wrapper; Overview hides both. The DataTable integration test initializes the real endpoint before requesting rows, and forecast-delay fixtures preserve append-only history.


## Phase 1A operational gate

Early GIO registration does not make an order selectable for actual Packing. Actual selection/increased quantity still requires payment/PACKING/GIO state, active GIO capacity and access; legacy row writes enforce the same conditions. Existing allocations are not automatically removed by workflow return. Proposed draft rows without actual readiness are a subsequent phase, not part of Phase 1A.
