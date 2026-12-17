# EnerScope — Python visual analytics dashboard

**SDU Data Visualization final project · Denmark DK1/DK2 · 2022–2024**

This is a Python application, not an exported HTML dashboard or a BI-tool report. Bokeh runs a local server; every data filter, aggregation, selection, and chart update is implemented in Python. No API keys, internet tiles or additional datasets are needed at runtime. Both supplied CSVs are bundled unchanged.

## Run in VS Code (Windows)

1. Extract the ZIP and open the extracted `EnerScope_Final` folder (the folder containing `app.py`) with **File → Open Folder** in VS Code.
2. Open **Terminal → New Terminal**. Use Python 3.14 (or 3.13/3.12); choose that interpreter in VS Code. The dependency file selects Pandas 2.3.3 on Python 3.14 and 2.2.3 on earlier versions. Tests here ran on 3.13; Python 3.14 itself was not available. Optional but recommended: create a virtual environment. The commands below avoid PowerShell activation policy issues:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

If Python 3.13 or 3.12 is installed instead, use that version in the command. Alternatively, using your selected existing interpreter:

```powershell
python -m pip install -r requirements.txt
python app.py
```

The app opens `http://127.0.0.1:8050/` in your browser. If it does not open automatically, copy that URL into Chrome or Edge. Keep the terminal running. Stop with Ctrl+C. For a different port: `python app.py --port 8051`. If needed: `python app.py --no-browser` then open the printed URL manually.

## Persistent filter sidebar

The left filter panel stays visible when scrolling the main chart page on desktop. Scroll inside the panel to access additional controls. Reset and Clear linked selection appear at the top. On narrow screens (900 px or less), the panel stacks above the charts. Calendar year remains in its calendar tab. All filter callbacks and data definitions are unchanged.

## Latest extension: seasonal spiral, price dots and monthly balance

- **RQ1:** Under the temporal tabs choose **Seasonal spiral**. Each turn represents a calendar year, each marker a month. Colour is mean absolute hourly price spread; radius is time. Click a month to link that interval to all RQs. Peaks differ by year, so the view explores recurrence rather than assuming it.
- **RQ2:** Three price-category dot maps compare the proportions of valid hourly prices in DK1 and DK2. Dot area, not diameter, scales with proportion. The thresholds are the same adjustable thresholds used for production composition. The maps preserve both zones; click a dot to select its zone for energy views. Coordinates are representative and not plant measurements.
- **RQ3:** Six monthly grouped-bar panels compare selected generation and gross demand by year and zone. All panels share a zero-based GWh scale. Missing bins remain blank; date/season/focus can create partial monthly sums. Source filtering never changes demand.
- The desktop sidebar is sticky and scrollable; the existing filters, callbacks and data remain intact. Select **Clear linked selection** to restore the current date/season context.

## Project contents

```
EnerScope_Final/
  advanced_views.py              # seasonal spiral, price-category maps and monthly balance
  app.py                         # local Python Bokeh server entry point and styles
  dashboard.py                   # visual mapping, layout, shared selection, Python callbacks
  data_model.py                  # validation, temporal and analytical transformations
  temporal_views.py              # time wheel, calendar tiles and yearly small multiples
  requirements.txt               # runtime dependencies
  data/
    processed/
      energy_features.csv        # original 52,608 zone-hour rows
      rq1_price_spread_features.csv # original 26,304 paired-hour rows
    zone_geometry.json           # bundled simplified Danish land geometry
  geometry_source/               # attribution, licenses, optional map regeneration
  tests/test_dashboard.py        # actual-data + callback regression tests
  DESIGN_RATIONALE.md            # mapping to updated lecture readings and chart guide
  VERIFICATION.md                # technical test evidence and remaining evaluation
```

Do not change the column names or move the CSVs away from `data/processed` unless you update `data_model.py`. You can copy these source files into your existing repository without deleting your notebooks. The data are loaded relative to the source file, so the app does not depend on your original Windows file path.

## Explore the three research questions

| Research question | Views and interactions |
|---|---|
| RQ1: When do DK1 and DK2 have the largest price differences, and how do these differences change over time? | V1 paired price timeline, V2 top 20 signed spread bars, V3 weekday × hour heatmap, annual/season companion chart. |
| RQ2: How does production composition differ in high- and low-price periods? | V4 production shares by low/moderate/high price category and zone, V5 seasonal composition heatmap, V6 production time series. |
| RQ3: How do sources contribute relative to demand across DK1 and DK2? | V5 switch to RQ3 mode, V6 synchronized stacked step-area production and demand views, V7 seasonal source-specific generation/demand bars. |
| Chart guide: spatial context | Area-level choropleth of selected metric relative to the two-zone mean, and representative zone-symbol map of price category. Both selectable. |

### Recommended walkthrough

- Start at the full overview; observe map labels and default mean spread of 8.22 EUR/MWh.
- Click the first extreme event bar (29 August 2022, 06:00 CEST). The focus reports one paired hour and two zone-hours, and V6 automatically shows the single hour. The nonselected price context is grey; focused heatmap cells are outlined.
- Clear linked selection. Drag horizontally across several timeline points with the box-select tool active. The selection becomes a half-open interval using UTC bin boundaries. Production, demand, map summaries and seasonal summaries use the same underlying selected hours.
- Clear selection and click a weekday/hour cell; recurring hours across the date window become the focus. V2 and V3 preserve the date/season context while marking selected observations.
- Change the low and high price thresholds. V4 and V5 (RQ2 mode) recompute hourly categories. The symbol map also updates. Thresholds never silently change the time selection.
- Switch the composition heatmap to RQ3 mode and select an analysis source. V7 compares that source relative to gross demand in both zones. Select a map region to filter energy views; paired price views keep both zones.
- Change dates or season to start a new focus, or click Reset filters. Each plot's reset tool restores its view extent if you panned/zoomed.

### Data and interpretation rules

* The UTC key is used for linking; Danish local dates, weekday, seasons and hour are derived using Europe/Copenhagen. DST days contain 23 or 25 hourly observations. The timeline x axis is UTC; hover labels give Danish local bin starts.
* Signed spread = DK1 − DK2; absolute spread = magnitude. The top-event chart ranks hourly absolute differences, never daily means. Negative electricity prices are valid. Context heatmap is the mean of hourly signed or absolute spreads, not the difference between group means for the absolute measure.
* Default thresholds are pooled full-study Q25 = 53.73 and Q75 ≈ 148.80750275 EUR/MWh (display rounded to two decimals). Low ≤ Q25; moderate > Q25 and ≤ Q75; high > Q75. User thresholds must satisfy lower < upper. Bins can have unequal counts and ties.
* Energy categories: wind, solar, thermal, hydro. These are **classified production**; unknown production and separately recorded self-consumption are excluded. Thermal is not equivalent to fossil fuel. Production shares are ratios of summed valid volumes with an all-four-source denominator. Hiding a source does not renormalize shares.
* Gross demand is compared with classified local generation using sums over the same valid observations. Ratios above 100% are meaningful. This is not a trace of consumed electricity, an import estimate or unmet demand. No causal inference is made.
* Prices use mean hourly prices within a temporal bin. Energy totals sum valid MWh in the selected bin; count is shown in hover. For readability, V6 uses daily rather than hourly for >4,000 valid hours per selected zone, and weekly rather than daily over >400 valid dates. A focused interval of at most 48 hours uses hourly detail. All zone panels use the same binning and axes. Partial bins are explicitly labelled, with no interpolation or missing-to-zero conversion. Missing composition groups are grey or absent, not a genuine zero.
* Choropleth fill represents deviation from the unweighted mean of the two selected zone metrics, not absolute values. Exact zone values and signed difference are labelled; scale is symmetric about zero and updates with the focus. One zone symbol summarizes the zone's mean-price category; its tooltip also reports counts of hours in each price category. There are no fabricated within-zone measurements. The land map is simplified, not an official electricity boundary map (see `geometry_source/NOTICE.md`).

## New in this revision: Chart Guide temporal exploration tabs

Below the RQ1 price charts, three additional views implement the chart guide's time wheel, tile map and yearly small multiples. They share the original date/season scope and linked focus. The wheel radius gives the mean absolute hourly spread; click a marker to select all matching local hours. The calendar tile map lays out real days by month and day of month; select a year and click a day to link it to generation and demand (including 23/25-hour DST days). The yearly small multiples compare monthly mean absolute spreads with identical scales, grey context and blue focus. Missing observations appear as gaps or grey cells, not zero. Calendar colour limits are shared across years for the current date/season context.

The chart guide lists possible techniques, not an instruction to use every chart. Streamgraphs, horizon charts, circular silhouettes, spirals and 3D helices were not added because they duplicate the existing tasks, sacrifice a clear baseline or introduce unnecessary complexity. The radial wheel already demonstrates radial-axis techniques. The spatial symbol map shows zone-level price classes, not fabricated plant locations.

## Run automated tests

```powershell
python -m unittest discover -s tests -v
```

If using the virtual environment commands, replace `python` with `.\.venv\Scripts\python.exe`.

## Evaluation and limitations

Read `VERIFICATION.md`. The tests and live Python client smoke checks succeeded. Browser snapshot rendering was checked separately, but direct localhost browser navigation was blocked in the development sandbox, so the real mouse/keyboard interaction test must be done in VS Code locally. Human-centered evaluation, formal color-vision/accessibility checks and final report remain group tasks. Do not claim user feedback or usability scores until collected.

## Colour coding update

The sidebar includes a labelled key for seasons, years and zones; colours remain consistent under filtering. Where a chart uses colour for magnitude or production source, category identity is shown using outlines, titles and labels rather than replacing that scale. No dependency or data changes are required. If port 8050 is occupied, run `python app.py --port 8051`.
