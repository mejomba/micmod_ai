# Internal packing A5 print

Baseline `mejomba_dev` at `866afe576b4196333ae8877f563d9e53efe794cb`.

## Behavior

The print button reads the current receipt input of each displayed row.
Unsaved edits are printable. Explicit zero and empty values display ۰.
The selected accordion supplies the invoice and customer text.
The print document uses A5 portrait, RTL and one quantity column.
Printing performs no receipt submission, persistence or inventory update.
Existing receipt inputs retain their remaining_quantity initialization.
The initial value for partially received rows awaits owner confirmation.
No new permissions, endpoints, migrations, seeds or workers are required.

## Acceptance matrix

| Case | Expected result | Status |
| --- | --- | --- |
| A5-01 | Change 10 to 4 before submission and print 4 | PASS |
| A5-02 | Explicit zero prints ۰ | PASS |
| A5-03 | A5 portrait, RTL, readable تعداد and فاکتور | NOT RUN |
| A5-04 | Cancel printing without saving or changing inputs | PASS |
| A5-05 | Original entry defaults and conversion remain intact | NOT RUN |
| A5-06 | Other accordion panels are excluded | PASS |
| A5-07 | Same-tab preview, then native dialog on explicit print | PASS |

## Owner-reported QA evidence

The owner confirmed that the preview opened in the packing tab and that
the displayed quantities were correct for both invoices. The native print
dialog showed A5 paper size. Cancelling preserved the receipt inputs.
The before/after comparison passed for the QA business tables checked.

The staged template matched the tested QA template byte for byte. The
Node regression test passed after staging. It verified that the preview
read the live, unsaved input, rendered explicit zero as ۰, isolated the
selected panel, preserved inputs and invoked printing only on request.

- A5-03 remains pending. The browser confirmed A5 size. Automated checks
  verified RTL and the تعداد and فاکتور labels. Manually confirm portrait
  orientation and heading readability.
- A5-05 remains pending. Verify the original entry defaults and conversion.

## Owner verification

Use wh_user at http://127.0.0.1:1000/order/wh_packing_view/.
Keep Sepidar and DW disconnected. Stub the packing list and detail GETs.
1. Expand synthetic invoices 8501 (three rows) and 8502 (one row).
   Use factor IDs 7101 and 7102 for the first two rows of 8501 and
   7201 for the row of 8502. Keep the third row's existing factor ID.
2. Change the first input on 8501 from 10 to 4 and set the second to 0.
   Leave the third input at 6. Clear the network log. Click چاپ A5 on 8501.
   Expect an immediate same-tab preview with only the three rows of 8501,
   in order with quantities 4, ۰ and 6. No print dialog should open yet.
   Verify تعداد and فاکتور and compare the factor IDs with the source rows.
3. Click چاپ / ذخیره PDF. Verify the native dialog, A5 portrait
   (148 × 210 mm), RTL and only the table, with no buttons or inputs.
4. Cancel, click بستن and verify that 4, 0 and 6 are intact. Preview 8502
   separately. Expect only 7201 with quantity 8. Verify that previewing,
   printing and cancelling send no requests and save no receipts.
Run `node --test order/tests_js/internal_packing_a5.test.js` separately.

## Development log

2026-12-29 — Live-input printing supersedes earlier receipt lookup proposals.

Owner reported FAIL on the previous popup version. چاپ A5 opened a
new tab without a usable preview.

2026-12-31 — The staged same-tab version passed the Node regression test.
The owner confirmed the same-tab preview, correct quantities on both
invoices, the native A5 print dialog and preserved inputs after cancellation.
The QA database comparison passed. Five cases passed. A5-03 and A5-05
remain pending as detailed above.
