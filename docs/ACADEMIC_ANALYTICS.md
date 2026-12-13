# Academic analytics – Phase 6.2

Baseline: v0.5.0 (`1538d27`); development branch: `feature/academic-integration`.

## Purpose

Extend the existing read-only historical analysis with meaningful Pandas and NumPy usage for the academic requirements. The existing analytics, trend, report, alert and realtime services are unchanged. Matplotlib and the GUI will consume this result in subsequent steps.

## API and methodology

`AcademicAnalyticsService(HistoricalRepository()).analyze(system_id, start, end, bucket_seconds=300)` returns an `AcademicAnalysis`. `analyze_records` accepts the same four historical datasets directly for testing. Naive times denote UTC; aware timestamps are normalized to UTC. DataFrame timestamps and bucket indices are UTC-aware. The requested range includes both endpoints. The maximum range is seven days, 10,080 buckets and 200,000 cumulative source rows (checked after each existing fetchall, not a database-side limit). Queries use separate transactions, not an atomic point-in-time read.

- Pandas creates the data frames, validates unique keys, joins CPU, RAM/swap, disk and network by snapshot ID, aggregates disk capacity by snapshot, sorts observations and computes time-bucket means and counts. The result includes only IDs represented by at least one source dataset. Repeated timestamps for distinct IDs remain separate samples. Conflicting timestamps or duplicate non-disk IDs raise an error.
- Disk aggregate is 100 × sum(used bytes) / sum(total bytes), not a mean of partition percentages. A duplicate mountpoint or invalid capacity invalidates the entire aggregate. A completely absent partition cannot be inferred. Per-partition analysis remains available through the original Phase 5 service, not this new six-metric view.
- Numeric validation reuses `AnalyticsService._number`; strings, booleans, nonfinite values and out-of-range percentages are unavailable. Swap without positive capacity is unavailable. Missing values remain NaN, not zero. Summary counts include absent values for the union of represented snapshots, so invalid counts may differ from the per-dataset Phase 5 reports on incomplete data. The canonical sample-weighted summary uses existing `AnalyticsService.summarize` (nearest-rank P95 and population standard deviation).
- NumPy computes linear-interpolated Q1/median/Q3 and ten fixed percentage bins for CPU, RAM, swap and disk (0–100, last bin includes 100). Network rates remain in B/s and have quartiles but no histogram in this version.
- Pandas groups by start-anchored time intervals, keeping empty buckets (NaN mean, zero count). The last interval includes the requested end. No interpolation or time weighting.
- Pearson correlation uses pairwise complete samples from the aligned frame; at least two valid paired observations are required and constant inputs have undefined correlation (NaN). NumPy computes the paired valid observation counts via a mask matrix product. Correlation does not imply causation; small sample sizes are unstable.
- DataFrames inside the result are mutable; consumers should treat them as read-only. The result retains raw aligned samples in memory. No database mutation, no polling, no GUI or plotting dependencies in this service.

## Validation

```powershell
python -m pytest tests/test_academic_analytics.py -q
python -m pytest tests/test_academic_analytics.py tests/test_analytics_service.py tests/test_trend_service.py -q
python analyze_history.py --system-id 1 --start "2026-12-11T00:00:00" --end "2026-12-11T15:00:00"
```

The integration command uses the existing database configuration and historical repository. For the previously recorded fixed range, expect 85 CPU/memory/network rows, 170 disk rows, 85 represented snapshots, and 180 five-minute buckets. Check that actual data and sample counts agree; no fabricated correlation values are expected. A successful CLI execution does not by itself validate the GUI or Matplotlib.
