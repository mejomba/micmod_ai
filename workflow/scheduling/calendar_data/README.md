# Local holiday data — A1.2

These CSV files are transcriptions of the annual national holiday arrangements (including compensatory workdays), not live API data or automatically applied seeds. They represent the national announced calendar, not company-specific closures. Verify source and coverage before explicit import. Coverage is inclusive and refers to the published annual national schedule; later corrections must be imported as a new draft or an explicit replacement.

| File | Source | Reference | Coverage |
|---|---|---|---|
| china_2026.csv | State Council General Office circular 2025 No. 7 (2025-11-04) | https://www.shache.gov.cn/scx/c118335/202511/5048185cc52b402eaf7115296e881827.shtml | 2026-01-01 – 2026-12-31, complete annual national schedule |
| china_2027.csv | State Council General Office circular 2026 No. 10 (2026-11-05) | https://www.shache.gov.cn/scx/c118335/202611/6dbd74b2ceba40f886c7decc9a81e527.shtml | 2027-01-01 – 2027-12-31, complete annual national schedule |

References are government republications of the State Council circulars. The 2026 file has 33 holiday-date rows and 6 makeup working days; 2027 has 29 and 5. All dates are Gregorian, local to Asia/Shanghai.

Iran and customs: no verified complete local dataset is bundled in this change. Use the import command with an authoritative reviewed calendar (Iran: University of Tehran Calendar Center, https://calendar.ut.ac.ir/; customs: actual operating authority). Do not assume complete coverage or copy Iran holidays to customs automatically. The Iranian weekly pattern approved for this portal is Saturday through Thursday, Friday off. Continuous has no official dataset. The provisioning command creates only drafts; importing a file does not publish. See docs/scheduling/OPERATIONS.md.
