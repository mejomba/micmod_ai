# Currency history comparison

Open the existing currency amount page and follow Currency history comparison.
Both read and synchronization access require the accounting_user group or
superuser. The currency amount page link uses the same group restriction. All rates are IRR per unit. Market history
is isolated from CurrencyAmount and never changes operational rates.

Dates accept Jalali or Gregorian YYYY/MM/DD, up to five years, and compare the latest
positive non-deleted portal rate of each Tehran day against the selected TGJU daily OHLC rate (default: high).
Optionally carry the last portal rate forward (including before range start).
Market missing days are never filled. The first day and last day are inclusive.

Fetch missing dates only preserves all stored rows and skips network calls if every
calendar day in the range is already cached. Otherwise it fetches the envelope of
uncovered calendar days (including possible holidays); refresh all dates overwrites
returned market observations only. No deletion occurs for absent days. The source
is the public TGJU history page and its website DataTables transport; no paid API
key or login. The transport is undocumented and may fail if its contract changes.
The request validates row schema, Gregorian/Jalali agreement, price range, row count,
pagination and date boundaries before a transaction. The HTML archive is used when
its observed bounds cover the request, or the latest observation is within three
calendar days of today and the start is covered (trailing dates remain empty).
The default range ends yesterday. The portal uses its existing fa/en translation assets. HTTP blocks are not bypassed.

Default aliases: RMB/CNY/yuan use the TGJU Chinese yuan remittance series
(`transfer_cny`, https://www.tgju.org/profile/transfer_cny/history), rather than
`price_cny`. Both HTML and the DataTables transport use the same symbol.
Dollar/USD, ero/EUR/euro and Emirates Dirham/AED keep their existing sources.
Extend via deployment settings, e.g. TGJU_CURRENCY_SYMBOLS = {'pound': 'price_gbp'}
after verifying the symbol is IRR per one unit. If deployment settings override
RMB/CNY/yuan, remove the old override or change it to `transfer_cny`.
Previously stored `price_cny` rows are retained but are not used in the new
series. Select RMB and synchronize the required date range to populate
`transfer_cny`; no migration or deletion is necessary. CurrencyAmount and all
four OHLC comparison options remain unchanged.

TGJU public pages state restrictions on copying: confirm permission for automated
collection/storage before deploying. Network access, date filters, returned
recordsFiltered, and actual browser HTML must be tested from the portal server.
The public transport could not be live-verified in the authoring environment.
No new Python/JS dependencies. Chart uses native SVG.

Run from the existing project environment:
    python manage.py migrate inquiry
    python manage.py test inquiry.test_currency_history
    python manage.py makemigrations --check --dry-run inquiry

Manual acceptance: open the existing currency page; pick RMB, compare 30 days,
fetch missing, repeat and verify unchanged rows, refresh, compare a historical
range, switch currency, check permissions, verify the selected OHLC rate against TGJU, and simulate
an outage. Confirm that currency_amount stays unchanged.


## Table and calendar UI

The range fields use plain text inputs with the page-local Jalali picker to
avoid the master layout auto-initializing a second calendar. Existing server-side
validation is preserved. The daily details table uses the existing
DataTables 1.10.22; the Jalali calendar is independent from the Gregorian
flatpickr. Filters combine with AND, apply only to the client-side table,
and accept Persian/Arabic digits, grouped numbers, percent signs and
=, >, <, >=, <=. Empty numeric values are excluded from numeric comparisons
and sorted last in either direction. Dates sort by their Gregorian ISO key.
Default page size is 25 (50 and 100 are optional).

Run pure JavaScript tests without npm packages:
    node inquiry/tests_js/test_currency_history_table.cjs

Browser acceptance:
- Open both range calendars and select dates; also type a Persian date manually.
- Compare; verify chosen dates survive the GET and the sync POST redirect.
- Open the Jalali and Gregorian column calendars while the table is scrolled;
  choose corresponding days and verify the same row. Clear each independently.
- Try >=450000, <=-2, ۰ and >=۵٪ on numeric columns, including combined
  filters; check exact values, negatives, blanks, carried badge and row counts.
- Sort all columns in both directions. Check newest first, numeric order,
  ISO dates, blank values last, and no sorting when clicking filters.
- Switch page size, paginate, clear all, test a narrow viewport and RTL/LTR.
- Inspect Network: filtering, clearing, ordering and paging must not request
  the portal or TGJU; graph and summary counts must remain unchanged.
- Verify the Persian/English labels, calendar popup layering and no console errors.


## Interactive chart and calendar fix

The page no longer reloads the django-jalali JS media after the master layout's jQuery replacement. Its local Jalali popup reuses the same bundled jalaali-js conversion routines as Quick Packing and attaches to body to avoid table clipping. Manual input and Gregorian column flatpickr remain supported.

The chart toolbar uses the current range form to select a currency / IRR pair through GET (no TGJU sync). Presets are trailing days within the loaded range, not a new server fetch. Wheel zoom, drag pan, buttons, source toggles and crosshair operate on saved rows in memory. Null samples remain gaps; chart scaling uses the visible series/window. This is a line chart, not OHLC candlesticks.

Additional test: node inquiry/tests_js/test_currency_history_interaction.cjs
Browser: open each Jalali field repeatedly, navigate years/months including Esfand leap day, select/clear with scrolled table, verify filters do not reorder. Test zoom wheel and buttons, pan at both edges, one-day and empty windows, toggles, all/reset and pair selection. Check that selecting a pair changes the whole page with GET only and keeps the selected range/basis. No migration or external dependencies.


## Single calendar, card order and on-chart tooltip

The range fields no longer use AdminJalaliDateWidget. Only the page-local
picker binds to them, and picker construction/attachment is idempotent.
The TGJU source/synchronization and summary card precedes the comparison form.
The sync card continues to refer to the applied range, not unsubmitted edits.
An invalid comparison still displays the form even when no sync card exists.

The tooltip follows the selected day inside the chart, with Persian/Gregorian
date, localized weekday (UTC date-only calculation), both rates in IRR,
signed percentage and carried-forward status. Missing values are em dashes.
It avoids the chart edges and does not intercept pointer events. Crosshair
markers appear only for visible series with data. Hover clears during pan,
zoom and pointer exit. The old below-chart readout is screen-reader-only.

Manual: click each range input and icon repeatedly; only one Jalali popup
should appear. Verify the table filter also opens one popup and the Gregorian
filter remains Gregorian. Verify card order for authorized and read-only users,
and that invalid range errors remain visible. Hover on Friday and a missing-rate
day; move across both chart edges, zoom and pan. Verify tooltip and markers,
English/Persian translation and absence of TGJU requests during hover.


## Restricted access and integrated chart range

GET and POST require accounting_user or superuser before rates are queried.
Unauthenticated requests are redirected to login; other authenticated users
receive 403. The existing currency amount page remains unchanged except for
hiding the comparison link from unauthorized users.

One comparison card contains the currency/IRR selector, Jalali date fields,
basis, Apply range, chart toolbar and chart. Changing currency or basis uses
the existing GET; selecting/typing dates then Apply range reloads stored
comparison data. Zoom, pan, reset and short presets update the same date
inputs without fetching; longer presets load the requested saved range with
GET, ending at the loaded last day. All/Reset returns to the loaded range.
The summary, table and TGJU POST retain the explicitly loaded range until
Apply range is pressed. Their displayed loaded dates make this distinction
visible; chart navigation never changes synchronization inputs or calls TGJU.
The Jalali calendar has direct month and year selects (1200–1600), in
addition to month arrows; selecting month/year alone never commits a day.

Browser acceptance: verify authorized and denied users including direct GET
and POST; select a year/month directly in each Jalali field and table filter;
apply a range; change currency and basis; use zoom, pan, presets and Reset
and confirm form dates follow the chart. Apply a zoomed range to the table
and source card; choose 1Y from a shorter range and confirm GET only.
Verify invalid form inputs still show the integrated form and errors.


## Daily high comparison basis

All four OHLC fields continue to be fetched and stored unchanged. Comparison reads
MarketCurrencyDailyRate.high instead of closing for all existing and future rows.
The chart, tooltip, table, filters and mean percentage consume the same market
value. Percentage difference is (portal - high) / high * 100. No data migration,
refresh or change to CurrencyAmount is needed for already cached OHLC rows.


## User-selectable TGJU rate basis

The integrated chart toolbar offers opening, low, high and closing. The default
remains high, including legacy GET/POST requests without market_rate. Explicit
invalid values are rejected by the form and service. All chart/table/summary
values derive from the same selected field. The selection persists through GET
range/currency/basis changes and POST synchronization redirects. Changing it
reads cached data only; all four OHLC fields continue to be synchronized.
No migration or operational currency changes. Test each selection against a day
with four distinct prices and verify the legend, tooltip, table and percent.


## Independent OHLC chart lines

The daily comparison payload includes all four stored OHLC fields in addition
to the selected market basis. The chart displays Portal, Open, Low, High and
Close as five independent lines, all enabled initially; visibility is remembered
within the browser tab when sessionStorage is available. The chart scales only
to visible series and keeps missing market dates as gaps. At least one line must
remain enabled; Show all restores all five. Hover displays visible lines, and
identifies the separate selected TGJU basis and percentage difference even if
that basis is hidden. Toggling lines never changes the table, comparison basis,
range, stored data or sends a request. Manual acceptance: toggle each line and
verify hover, scaling, zoom/pan, persisted visibility and unchanged table; test
missing dates and overlapping OHLC values. No migration or external dependencies.
