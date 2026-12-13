# Academic Analytics Dashboard (Phase 6.4)

## Usage

1. Start the application with `python -m ui.app`.
2. Select History, choose a system and a time range (maximum seven days).
3. Click **Open Analytics Dashboard...**. The dashboard supports an on-demand, read-only analysis with a five-minute bucket interval by default. For the fixed validation range use December 11, 2026 00:00–15:00 UTC (07:00–22:00 in UTC+7).
4. Choose one of six charts. Histogram additionally supports CPU, RAM, Swap, or Disk. Use the Matplotlib navigation toolbar to pan, zoom, and restore the view.
5. Click **Export PNG** and select a new filename. Existing files are not overwritten. The export reuses the displayed figure; no database query is required.
6. Choose a different bucket interval and click Analyze data to repeat the query for the displayed selection. To change system or range, close the dashboard, change the History filters, and reopen it.

## Design

The dashboard is a separate nonmodal PySide6 dialog accessible from History. This deliberately preserves the nine existing sidebar pages, indices and benchmark scenarios. Matplotlib Qt imports and the dialog are initialized lazily, only when first requested. `AnalyticsWorker` queries the existing HistoricalRepository and runs Pandas/NumPy analysis off the GUI thread. Qt widgets, the Matplotlib Qt canvas, and PNG export remain on the GUI thread. Rendering/export may briefly block the GUI; there is no continuous Matplotlib refresh. Chart switching and exporting reuse the last successful analysis, and rerunning a query clears stale results. No new schema or DB writes are introduced by this feature; normal monitoring writes continue while SPM is running.

The table shows sample-weighted statistics; network rates are in B/s, and network trend plots use MiB/s. Missing data is not zero. Bucket coverage counts buckets with at least one valid observation, not uptime. The correlation chart shows pair counts and does not imply causation. The existing academic analysis bounds apply (seven days, 200,000 cumulative source rows after queries, 10,080 buckets). Query reads are separate transactions. Shutdown waits for an active analytics operation; an in-progress database query is not forcibly interrupted.

The visualization compatibility update uses `Colormap.with_extremes()` instead of the pending-deprecated `set_bad()` API. This preserves the masked-data color.

## Validation

- Run `python -m pytest tests/test_academic_visualization.py tests/test_academic_analytics_dialog.py -v` (39 tests: 30 visualization and nine GUI tests).
- Run `python -m pytest -q` (590 tests at the Phase 6 checkpoint).
- Manually verify History -> Analytics with the fixed dataset (85 snapshots, 425 source rows, 180 five-minute buckets, five with data), all six charts, PNG export, and normal shutdown.
- Verify empty range behavior and that switching charts does not query MySQL again. A fresh analysis is requested only through opening the dashboard or Analyze data.

Windows verification: 39/39 targeted tests passed after the heatmap layout fix. All six charts were observed in the GUI and the corrected heatmap was accepted by the user. Manual PNG/toolbar interaction is not independently evidenced; automated export checks and CLI PNG generation passed. One constrained-layout warning remains during chart switching; see the Phase 6 report.
