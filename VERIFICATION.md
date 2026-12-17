# Technical verification

Data: two original uploaded CSVs. Environment: Python 3.13, Bokeh 3.8.2, Pandas 2.2.3, NumPy 2.3.5. Local server port 8057 used during testing.

## Verified

- 52,608 zone-hours (26,304 per zone) and 26,304 paired UTC hours; no duplicate keys; prices agree across files. The full local date range is 2022-01-01 through 2024-12-31. All 52,608 rows are valid for classified production/demand calculations.
- Mean absolute hourly spread 8.22 EUR/MWh; max 465.30 EUR/MWh at 2022-08-29 06:00 CEST. Combined classified generation/demand 90.47%. Default DK1 low-price wind share approximately 77.62%.
- **18/18 unittest tests passed**: data shape, extreme values, normalized shares, DST (23/25 hours), sum preservation, empty data, brushing, event/cycle selections, threshold validation, constant share denominators, map selection, mode/resolution/reset and calendar filters, time-wheel linking, calendar-tile DST linking, yearly small-multiple counts, and empty temporal views.
- Bokeh local server started and Python Bokeh client connected. Separate fresh sessions confirmed event selection response (one hour) and DST date filter response (25 hours) by pulling the server document. Direct Python callback tests exercised sequences of selections/resets.
- A standalone snapshot of the same initial Bokeh document rendered all charts in Chromium with no page errors. The screenshot is a rendering preview, not a recording of live interactions. Direct browser navigation to localhost/file URLs was blocked by the sandbox, so full live mouse interaction was not verified. A Python client test using repeated pull/patch in one session did not synchronize consistently; fresh-session server checks and direct callback tests were used instead. No claim of live browser usability testing is made.

## Revision verification (15 December 2026)

All 18 tests were rerun successfully on the included data; Bokeh document validation passed. Python 3.14 is not installed here, so the version-specific dependency change is not a verified 3.14 runtime test. Original CSV file hashes match the prior supplied CSVs. The additional temporal tabs use the same context and focus callback pipeline. The revised server started on port 8064 and a Bokeh client connected, confirming 24 time-wheel marks. Chromium rendered the updated snapshot and switched tabs without page errors; this is not a full live browser callback test.

## Local acceptance checks

1. Run `python app.py` and open printed local URL. All charts, two maps, toolbar, and controls appear.
2. Click an extreme bar; one paired hour and two zone-hours display. Check highlighted context and V6 hourly detail. Clear focus; overview returns.
3. Drag horizontally on V1 with active box-select tool. Check selection status and linked views. Clear focus and click heatmap cell; linked values use matching weekday and hour.
4. Test threshold changes, invalid thresholds (helpful message), hide a source (denominators unchanged), V5 modes, both-zone selection, map clicks, and reset filters.
5. Set both date controls to 2024-10-27; expect 25 paired hours. Switch to 2024-03-31; expect 23. Test empty filters, zoom, hover, labels, keyboard control access and color vision.
6. Compare outputs with EDA notebooks. Ask representative users to complete RQ tasks and log accuracy, completion time, issues and feedback. Document changes in FdS and final report.

Geography: simplified land-only boundaries, not official electricity polygons. Dot symbols are zone summaries, not individual observations. No performance benchmark or user test conducted.

## Persistent sidebar revision (16 December 2026)

- Reorganized the existing filter widgets into a left-side sticky, independently scrollable panel. Reset, clear selection, and selection status are at the top; calendar year remains in the calendar tab.
- Existing data, calculations, chart constructors and Python callbacks were retained. All 18 original automated tests passed again under Python 3.13/Bokeh 3.8.2/Pandas 2.2.3.
- Chromium rendered a standalone snapshot of the revised document at 1440 × 900. On scrolling the document to 1600 px and 2600 px, the sidebar remained at 12 px from the viewport top, while the charts scrolled independently. The sidebar itself scrolled to its last controls. No page errors were recorded. This verifies layout behavior, not live browser-to-server callbacks. Python 3.14 and local end-to-end testing remain to be confirmed.

## Final chart extension verification (16 December 2026)

22/22 automated tests passed on Python 3.13.5, Bokeh 3.8.2, Pandas 2.2.3 and NumPy 2.3.5. Four added tests check spiral monthly means and October 2024 linked selection (745 local hours), price-category counts, percentages and threshold/zone selection, monthly GWh totals, common scales and unchanged demand after source filtering, and empty scope. All original 18 tests still pass. Bokeh document validation passed; a live server client connected and inspected all three added sources. Chromium standalone document preview rendered the spiral tab, category maps and monthly panels at 1440 × 1000 with no page errors, no horizontal overflow and sticky sidebar at 12 px while scrolling. Preview is a layout check, not a live browser callback test. Python 3.14 and full local mouse-driven interaction/usability still need verification. Original data unchanged.

## Colour coding revision (16 December 2026)

24/24 unit and callback tests passed on Python 3.13.5, Bokeh 3.8.2, Pandas 2.2.3 and NumPy 2.3.5. Two new tests check stable distinct category keys, annual/seasonal bar encodings after filter changes, dot zone outlines, spiral season outlines/focus and monthly year/zone/season mappings. Bokeh document integrity check returned no errors or warnings. A standalone initial document rendered in Chromium without page errors. Both supplied CSVs match their original SHA-256 hashes. Live Python 3.14 browser operation and formal colour accessibility/usability testing remain unverified.
