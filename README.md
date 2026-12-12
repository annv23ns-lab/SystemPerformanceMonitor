# System Performance Monitor

![Version](https://img.shields.io/badge/version-0.5.0-blue)
![Python](https://img.shields.io/badge/Python-3.14-blue)
![Tests](https://img.shields.io/badge/tests-481%20passed-brightgreen)
![Coverage](https://img.shields.io/badge/statement%20coverage-90%25-brightgreen)

Academic Python desktop application for real-time system monitoring, MySQL persistence and historical visualization. Version 0.5.0 targets the Phase 5 analytics and alerts release; publication follows merge and release verification. Windows 11 is the verified platform; Linux compatibility remains a development goal.

## Features

- CPU: total and per-core utilization, core counts and frequency.
- Memory: RAM and swap capacity and utilization.
- Disk: partition capacities and read/write throughput.
- Network: interface information, addresses, traffic and throughput.
- Processes: searchable, numerically sortable table; top CPU and memory views.
- Overview: consolidated metrics, real-time charts and database writer statistics.
- History: system and time-range selection, CPU/RAM/disk/network charts and summary statistics.
- Background monitoring, cached system information, bounded chart history and active-page rendering.
- MySQL transactions, connection pooling, asynchronous persistence, bounded retry and graceful shutdown.

- Analytics: sample-weighted min/max/mean/median/P95/population standard deviation, historical buckets, missing-data gaps and high-load runs.
- Alerts: CPU, RAM, swap and per-partition disk threshold evaluation, hysteresis and sample confirmation, independent asynchronous event persistence, live status and committed history with acknowledgement.
- Settings: validated local alert rules, applied after restart.
- Reports: TXT preview and CLI, CSV and five-sheet Excel export from History, with explicit limits and missing-data semantics.

Packaging and cross-platform validation remain planned for Phase 6.

## Architecture

```mermaid
flowchart TD
    Core[CPU / RAM / Disk / Network] --> Monitor[MonitorService]
    Process[Process Worker] --> Monitor
    Cache[TTL Cache] <--> Monitor
    Monitor --> Controller[MonitoringController]
    Controller --> Window[MainWindow / Active Dashboard]
    Window --> Buffer[ChartHistory]
    Controller --> Writer[DatabaseWriter / RAM Queue]
    Writer --> Repo[Repository / Transactions]
    Repo --> DB[(MySQL)]
    Controller --> Alerts[AlertRuntime / AlertService]
    Alerts --> AW[AlertWriter / RAM Queue]
    AW --> AR[AlertRepository]
    AR --> DB
    Alerts --> Window
    DB --> AH[Committed alert history]
    AH --> Window
    Settings[Local alert settings] --> Controller
    DB --> Historical[HistoricalRepository]
    Historical --> History[HistoryController]
    History --> Page[HistoryPage]
    Historical --> Report[ReportService / Analytics and Trends]
    AR --> Report
    Report --> Export[Report preview / CSV / XLSX]
```

## Installation

Requires Python 3.14, Git and MySQL Community Server 8.4 (tested with Python 3.14.10 and MySQL 8.4.13). GUI uses PySide6 and PyQtGraph; monitoring uses psutil. See `requirements.txt` for pinned dependencies.

```powershell
git clone https://github.com/annv23ns-lab/SystemPerformanceMonitor.git
cd SystemPerformanceMonitor
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

On Linux the activation command is `source .venv/bin/activate`; full Linux validation is pending.

### Database setup

1. Start MySQL Server. On the tested Windows machine the service is `MySQL84`.
2. For a fresh installation, review and execute `database/schema.sql` with an authorized administrative account in MySQL Workbench. Do not reset an existing database merely to upgrade the GUI.
3. Configure a dedicated application account with SELECT, INSERT, UPDATE and DELETE permissions limited to `system_performance_monitor`.
4. Copy `.env.example` to `.env` and populate the fields specified in the template using local credentials. Keep `.env` out of version control; do not use the root account in the application.
5. Verify connectivity and, after collecting data, run `python test_historical.py`.

For an existing v0.4.0 database, back up the database and apply `database/migrations/005_alert_events.sql` to the selected application schema using an authorized administrator if the alert table does not yet exist. Inspect the resulting table and verify grants; do not recreate or truncate existing monitoring tables. See [alert persistence](docs/ALERT_PERSISTENCE.md). If already migrated and verified, do not repeat the migration merely to release the application.

### Run

```powershell
python -m ui.app
```

The existing terminal demonstration is available via `python test_realtime.py`.

## Configuration

Settings live in `config/settings.py`. Default monitoring interval: 1 s; process and database intervals: 5 s; partition and network interface caches: 10 s; top process limit: 10; chart history: 60 samples. Default alert warning/critical thresholds: CPU 85/95%, RAM 85/95%, swap 80/90%, disk 90/100%, three confirmation samples and five percentage-point hysteresis. Settings saves local JSON at `%LOCALAPPDATA%/SystemPerformanceMonitor/alert_settings.json` on Windows (fallback `~/.spm/alert_settings.json`); restart required. Historical trend thresholds are independent fixed defaults. See [settings](docs/APPLICATION_SETTINGS.md).

## Reports and alerts

Use History → **Generate performance report...** for the selected system and range. Preview the report and export to a new CSV/XLSX filename. Range maximum seven days. The CLI accepts UTC timestamps:

```powershell
python generate_report.py --system-id 1 --start "2026-12-11T00:00:00" --end "2026-12-11T15:00:00"
python export_report.py --system-id 1 --start "2026-12-11T00:00:00" --end "2026-12-11T15:00:00" --output report.xlsx
```

Replace system ID and range with local data. Reports are summaries, not raw snapshot exports; queries use separate transactions. Acknowledgement marks a committed warning/critical event as seen, not resolved. Alert state is session-local and RAM queues are not durable across abrupt termination.

## Repository layout

```text
config/       Application settings
core/         Resource monitors and cache
database/     Schema, connections and repositories
services/     Monitoring, workers and persistence
ui/           App, controllers, pages, models, widgets and themes
tests/        Automated tests
benchmarks/   Benchmark scripts and raw CSV results
docs/         Technical reports and user guide
main.py       CLI entry point
```

## Testing and performance

```powershell
python -m pytest -q
python -m pytest -m gui -v
python -m pytest --cov=core --cov=services --cov=database --cov=config --cov=ui --cov-report=term-missing --cov-report=html
```

Phase 5 verification: 481/481 tests passed, 4,081/4,514 statements covered (90.41%), 788/1,018 branches covered (77.41%), combined coverage 88.02%. Controlled MySQL outage recovery and committed acknowledgement were verified. A reduced performance evaluation used one valid 15-second Overview run after 10-second warm-up and three single CLI timings. See the Phase 5 reports below; these results are not a full replicated benchmark.

Historical Phase 4 verification: 186/186 tests passed (92 GUI tests); statement coverage 2,496/2,896 = 86.19% (reported as 86%). GUI benchmark: 15 valid runs per stage, five scenarios, three repetitions, 60 s measurement and 10 s warm-up each.

| Metric (mean across runs) | Baseline | Optimized | Reduction |
|---|---:|---:|---:|
| Normalized application CPU (%) | 2.3498 | 1.6032 | 31.77% |
| GUI snapshot update (ms) | 26.4601 | 2.8438 | 89.25% |
| Mean run P95 GUI update (ms) | 87.8266 | 11.2669 | 87.17% |
| Mean run P95 event delay (ms) | 18.6927 | 5.0223 | 73.13% |
| RSS (MiB) | 299.0055 | 287.3561 | 3.90% |

These are observed comparisons, not fully controlled causal estimates. Process-table refresh did not meet its individual 50% reduction target. History latency and Navigation memory have regressions; see the performance report.

## Documentation

- [GUI architecture](docs/GUI_ARCHITECTURE.md)
- [User guide](docs/GUI_USER_GUIDE.md)
- [Testing report](docs/GUI_TESTING_REPORT.md)
- [Performance report](docs/GUI_PERFORMANCE_REPORT.md)
- [Database fault tolerance](docs/DATABASE_FAULT_TOLERANCE.md)
- [Phase 5 architecture](docs/ANALYTICS_ALERTS_ARCHITECTURE.md)
- [Alert engine](docs/THRESHOLD_ALERT_ENGINE.md)
- [Realtime alert persistence](docs/REALTIME_ALERT_PERSISTENCE.md)
- [Alerts dashboard](docs/ALERTS_DASHBOARD.md)
- [Application settings](docs/APPLICATION_SETTINGS.md)
- [Historical trend analysis](docs/HISTORICAL_TREND_ANALYSIS.md)
- [Performance report generation](docs/PERFORMANCE_REPORT_GENERATION.md)
- [Report export](docs/REPORT_EXPORT.md)
- [Phase 5 testing report](docs/ANALYTICS_ALERTS_TESTING_REPORT.md)
- [Phase 5 performance evaluation](docs/ANALYTICS_ALERTS_PERFORMANCE_REPORT.md)
- [Changelog](CHANGELOG.md)

## Roadmap

| Phase | Status |
|---|---|
| 1 Environment | Complete |
| 2 Monitoring core | Complete / merged |
| 3 MySQL persistence | Complete / merged |
| 4 Desktop GUI | Complete / v0.4.0 |
| 5 Analytics and alerts | Implemented and validated; v0.5.0 release pending |
| 6 Finalization | Planned |

Use feature branches and pull requests. GUI baseline checkpoint: `973b8ae` (local tag `gui-baseline`). Do not commit credentials, virtual environments or generated coverage artifacts.
