# Phase 5.9 — CSV and Excel Export

## Scope
The exporter consumes the immutable `PerformanceReport` from Phase 5.8, without
re-querying MySQL or recomputing analytics. CSV and XLSX expose all report summary
fields, not raw snapshots, individual alerts, bucket series, or process records.
The original `generate_report.py` TXT interface is unchanged.

- CSV: UTF-8 with BOM, comma-separated, long-form columns `Section, Item, Field,
  Unit, Value`. Import with an explicit comma delimiter if needed. CSV has no
  native cell types; import large identifier fields as text when using Excel.
- XLSX: `Summary`, `Statistics`, `Trends`, `Alerts`, `Notes` sheets. Numeric
  metrics remain numeric; four-decimal display does not round stored values.
  UTC times and system IDs are explicit text. Missing/disabled results are blank.
  Header styles, filters and frozen panes assist navigation.
- All limits and analysis caveats of ReportService still apply (seven days,
  200,000 records checked after fetch, 64 series, newest 999 alerts and explicit
  truncation flag). History high-load thresholds remain fixed analysis defaults.
- No hostname, database credentials or raw process data are exported. System ID
  and disk mountpoints remain as report identifiers. Formula-like text is
  protected in CSV and written as string cells in XLSX. CSV is not a typed
  workbook; use the XLSX version for faithful Excel cell types.
- Exclusive creation prevents overwriting. Payload is prepared in memory before
  creating the file; ordinary write failures attempt to remove the partial file.
  This is not a durable transactional filesystem guarantee during a crash.

## Dependency
`python -m pip install -r requirements-export.txt` (openpyxl 3.1.5).
Include `-r requirements-export.txt` in the main requirements file so fresh
installations get the Excel dependency. Import of openpyxl is lazy in the exporter.

## CLI (UTC)
```
python export_report.py --system-id 1 --start 2026-12-11T00:00:00 --end 2026-12-11T15:00:00 --output report.csv
python export_report.py --system-id 1 --start 2026-12-11T00:00:00 --end 2026-12-11T15:00:00 --output report.xlsx
```
Use new filenames in an existing folder outside the repository. Each CLI invocation
creates a separate report; generated timestamps and data may differ if the source
changes. GUI exports both formats from the same generated report object.

## GUI
Select a system and date range on History (local time). Choose **Generate
performance report...**. Preset ranges are refreshed, custom ranges are converted
using History's existing UTC conversion. The dialog freezes the requested range,
loads a report in a QThread, and previews the existing TXT representation. Both
export buttons serialize the frozen report in the background. Close and reopen the
dialog to select another range or refresh. The worker must finish before closing
this dialog or the main application; operations are not forcibly terminated.
There is no new navigation entry, migration, or change to monitoring thresholds.

## Tests
```
python -m pytest tests/test_report_export.py tests/test_report_dialog.py -v
python -m pytest -q
```
The exporter suite verifies CSV/XLSX readback, missing values, numeric typing,
formula-like text, no overwrite, failure, truncation and CLI behavior. GUI tests
mock the report generator and exporter, including worker shutdown. Real MySQL,
Windows/Python 3.14, Qt and Excel application smoke testing are required locally.
