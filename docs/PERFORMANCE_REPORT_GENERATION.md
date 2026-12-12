# Phase 5.8 — Performance Report Generation

## Scope

`ReportService` orchestrates the existing `HistoricalRepository`, `AlertRepository`, `AnalyticsService` and `TrendService`. The synchronous service is intended to run in a CLI or background worker, never directly on the GUI thread. It returns immutable report dataclasses for reuse by future export and GUI work. `generate_report.py` previews a text report or saves a new UTF-8 `.txt` file (exclusive creation, no overwrites). No schema or dependency changes. No database writes are requested by the report.

## Report content

- System ID (no hostname or credentials), requested inclusive UTC range and generation timestamp.
- CPU, RAM, swap, aggregate disk, disk per mountpoint and upload/download series, with explicit units and descriptive statistics from AnalyticsService.
- Trend bucket coverage, invalid counts, first/last valid observations, first-to-last bucket mean change, internal gaps and high-load run counts from TrendService. A partition absent in a disk snapshot is counted as unavailable in trends; descriptive stats only include observed rows.
- Committed alert counts by transition type and resulting severity, acknowledgement among warning/critical events, distinct episodes represented. Recovery is an event, not a count of currently active alerts. Alerts generated with temporary test thresholds remain included if in range; they are not automatically distinguishable from operational alerts. Historical trend high-load thresholds remain fixed defaults (CPU/RAM 85%, swap 80%, disk 90%), distinct from configurable real-time alert rules.

## Bounds and failure handling

Positive range up to seven days, inclusive endpoints; default 300-second buckets, 15-second gap threshold, three observations for historical high-load runs. TrendService enforces 10,080 buckets per series. Cap report input at 200,000 cumulative rows, checked **after** each existing fetchall; this is not a database-side row/memory bound. Shorten the time range on failure. Cap metric series at 64. Fetch at most 1,000 alert events, summarize newest 999 with an explicit truncation indicator if the extra row is present. An empty dataset is valid and represented with N/A, not zero-valued measurements. Errors propagate to the caller; CLI returns nonzero without dumping connection error details. Each repository call uses its own transaction; simultaneous writes may make datasets differ. For repeatable acceptance tests, close the app and use a fixed historical interval. Disk I/O, collection time, process metrics, GUI report controls, CSV and Excel are outside this implementation. Text output uses exclusive creation, but interrupted disk writes may leave a partial file.

## Example

```powershell
python generate_report.py --system-id 1 --start "2026-12-11T00:00:00" --end "2026-12-11T15:00:00"
python -m pytest tests/test_report_service.py -v
```

Specify both dates or neither (default last 24 hours UTC). Offset-free CLI timestamps mean UTC. `--output` accepts a new `.txt` path in an existing directory. Keep generated reports outside the repository. To include the manual RAM warning from December 12, 2026, use a separate time window that contains 07:53:06 UTC; record that it was a threshold test, not an operational incident. Acknowledgement and recovery are distinct and no active state is reconstructed from report history.
