# Local holiday data — A1.2

These CSV files are transcriptions of the annual national holiday arrangements (including compensatory workdays), not live API data or automatically applied seeds. They represent the national announced calendar, not company-specific closures. Verify source and coverage before explicit import. Coverage is inclusive and refers to the published annual national schedule; later corrections must be imported as a new draft or an explicit replacement.

| File | Source | Reference | Coverage |
|---|---|---|---|
| china_2026.csv | State Council General Office circular 2025 No. 7 (2025-11-04) | https://www.shache.gov.cn/scx/c118335/202511/5048185cc52b402eaf7115296e881827.shtml | 2026-01-01 – 2026-12-31, complete annual national schedule |
| china_2027.csv | State Council General Office circular 2026 No. 10 (2026-11-05) | https://www.shache.gov.cn/scx/c118335/202611/6dbd74b2ceba40f886c7decc9a81e527.shtml | 2027-01-01 – 2027-12-31, complete annual national schedule |

References are government republications of the State Council circulars. The 2026 file has 33 holiday-date rows and 6 makeup working days; 2027 has 29 and 5. All dates are Gregorian, local to Asia/Shanghai.

Hong Kong uses the government general-holiday calendar. Sunday is the weekly holiday. The other dates, including observed holidays and Saturday holidays, are transcribed in separate files. The approved operational calendar is provisioned with `--include-hong-kong`.

| File | Inclusive Gregorian coverage | Holiday rows | Government notice |
|---|---|---:|---|
| hong_kong_2026.csv | 2026-01-01 – 2026-12-31 | 17 | [2026 gazette](https://www.info.gov.hk/gia/general/202505/16/P2025051300353p.htm) |
| hong_kong_2027.csv | 2027-01-01 – 2027-12-31 | 17 | [2027 gazette](https://www.info.gov.hk/gia/general/202605/15/P2026051400300.htm) |

Iran national dates were added in READY-06. These are annual national holidays only. Review any later notices and actual operating exceptions separately, using the existing override service. The source is the University of Tehran Institute of Geophysics Calendar Center annual calendar, checked against independent Gregorian date lists.

| File | Inclusive Gregorian coverage | Holiday rows | Sources |
|---|---|---:|---|
| iran_1405.csv | 2026-03-21 – 2027-03-20 | 26, including three Fridays | [Annual calendar](https://www.avazehgostar.com/file/pdf/calendar_1405) · [Cross-check](https://taghvimshamsi.ir/holidays/1405/) |
| iran_1406.csv | 2027-03-21 – 2028-03-19 | 27, including four Fridays | [Annual calendar](https://kargozin.com/wp-content/uploads/2026/11/%D8%AA%D9%82%D9%88%DB%8C%D9%85-%D8%B1%D8%B3%D9%85%DB%8C-%D8%B3%D8%A7%D9%84-1406-%D9%87%D8%AC%D8%B1%DB%8C-%D8%B4%D9%85%D8%B3%DB%8C.pdf) · [Cross-check](https://roozane.app/fa/holidays/1406/) |

The 1405 calendar places the Shawwal holiday on April 14, 2026. A separate list with different lunar conversions is unsuitable for this import. The 1406 calendar places the November holiday on November 2, 2027. Count joint observances once per date. These ranges exclude earlier calendar years, local closures and temporary government office decisions. The owner approved an independent Iranian customs baseline using these same national holidays. Import into the separate customs draft and retain the Saturday–Wednesday week and separate overrides. No company or port exceptions were provided. The earlier office-specific guidance is superseded. The Iranian weekly pattern approved for this portal is Saturday through Thursday, Friday off. Continuous has no official dataset. The provisioning command creates only drafts; importing a file does not publish. See docs/scheduling/OPERATIONS.md.
