# System Performance Monitor

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Python](https://img.shields.io/badge/Python-3.14-blue)
![Regression](https://img.shields.io/badge/regression-610%20passed-brightgreen)

Academic Python desktop application for real-time system monitoring, MySQL persistence and historical visualization. Version 1.0.0 completes Windows packaging and finalization. The candidate passed runtime acceptance on the development Windows 11 machine; the Git release is pending. Linux core compatibility has been partially tested, not full desktop support.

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

- Academic analytics: Pandas alignment and time grouping, NumPy distribution statistics, six Matplotlib charts, on-demand History dialog and PNG export.
- Local TCP communication: opt-in CPU/RAM/disk samples, JSON messages and acknowledgements, multiple client labels and a Network dialog with bounded in-memory charts.

Windows one-folder packages contain the GUI and a separate local TCP client. Rotating application logs, explicit runtime configuration paths and safe theme fallback are included.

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
    Historical --> Academic[AcademicAnalyticsService / Pandas and NumPy]
    Academic --> Charts[Analytics dialog / Matplotlib]
    Client[Opt-in local telemetry clients] -->|TCP JSON / loopback| Receiver[Telemetry receiver / QThread]
    Receiver --> Remote[Remote dialog / bounded RAM history]
```

## Windows executable (recommended for users)

Extract the complete Windows x64 distribution, retaining both `_internal` directories. MySQL 8.4 is installed separately. Follow [Quick start](packaging/QUICK_START.md) for database setup, then open `SystemPerformanceMonitor.exe`. Python and VS Code are not required by the bundled runtime. Do not ship a populated `.env`, logs or database dumps. The unsigned build was accepted on the development machine; a clean Windows machine has not yet been tested.

## Installation from source

Requires Python 3.14, Git and MySQL Community Server 8.4 (tested with Python 3.14.10 and MySQL 8.4.13). GUI uses PySide6 and PyQtGraph; monitoring uses psutil. Academic analysis uses NumPy, Pandas and Matplotlib (via requirements-visualization.txt). See `requirements.txt` for pinned dependencies.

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

Run the module from the repository root, not `python ui/app.py` or the VS Code Run Python File action on that file.

The existing terminal demonstration is available via `python test_realtime.py`.

## Build on Windows

With the source environment activated:

```powershell
python -m pip install -r requirements-build.txt
python -m pip check
powershell -NoProfile -File .\packaging\build_windows.ps1
```

Output: `dist/phase7/`. The script refuses to overwrite an existing distribution. The actual `.env` is never copied by the builder. See [Windows packaging](docs/WINDOWS_PACKAGING.md).

## Configuration

Settings live in `config/settings.py`. Default monitoring interval: 1 s; process and database intervals: 5 s; partition and network interface caches: 10 s; top process limit: 10; chart history: 60 samples. Default alert warning/critical thresholds: CPU 85/95%, RAM 85/95%, swap 80/90%, disk 90/100%, three confirmation samples and five percentage-point hysteresis. Settings saves local JSON at `%LOCALAPPDATA%/SystemPerformanceMonitor/alert_settings.json` on Windows (fallback `~/.spm/alert_settings.json`); restart required. Historical trend thresholds are independent fixed defaults. See [settings](docs/APPLICATION_SETTINGS.md).

## Reports and alerts

Use History → **Generate performance report...** for the selected system and range. Preview the report and export to a new CSV/XLSX filename. Range maximum seven days. The CLI accepts UTC timestamps:

```powershell
python generate_report.py --system-id 1 --start "2026-12-11T00:00:00" --end "2026-12-11T15:00:00"
python export_report.py --system-id 1 --start "2026-12-11T00:00:00" --end "2026-12-11T15:00:00" --output report.xlsx
```

Replace system ID and range with local data. Reports are summaries, not raw snapshot exports; queries use separate transactions. Acknowledgement marks a committed warning/critical event as seen, not resolved. Alert state is session-local and RAM queues are not durable across abrupt termination.

## Academic analytics and local TCP demonstration

In History, select a system and time range (up to seven days), open **Open Analytics Dashboard...**, select a bucket and click **Analyze data**. Choose Resource trends, Network trends, Resource means, Histogram, Box plot or Pearson correlation. Use **Export PNG** with a new filename. Charts use UTC; missing samples are not filled with zero. See [academic analytics](docs/ACADEMIC_ANALYTICS.md) and [dashboard guide](docs/ACADEMIC_ANALYTICS_DASHBOARD.md).

In Network, open **Open Remote Monitoring...** and click **Start Server** on port 1400. With the GUI receiver running, execute these commands in separate terminals with the virtual environment active:

```powershell
python remote_monitor_client.py --client-id client-1 --count 10
python remote_monitor_client.py --client-id client-2 --count 10
```

Select a client to view up to 60 samples. Stop Server or close the dialog to stop the receiver. Alternatively run `python remote_monitor_server.py` instead of the GUI receiver, not both on the same port. This is an opt-in, IPv4 loopback-only demonstration on one machine, not authenticated remote device monitoring. Client IDs are labels, and ACK confirms acceptance in RAM, not MySQL persistence. No LAN exposure, no new database migration. See [network communication](docs/NETWORK_COMMUNICATION.md) and [remote dashboard](docs/REMOTE_MONITORING_DASHBOARD.md).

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
packaging/    Windows build and quick start
main.py       CLI entry point
```

## Testing and performance

```powershell
python -m pytest -q
python -m pytest -m gui -v
python -m pytest --cov=core --cov=services --cov=database --cov=config --cov=ui --cov-report=term-missing --cov-report=html
```

Final v1.0.0 regression: 610/610 passed in 45.92 s, exit code 0; 40 Matplotlib Qt high-DPI deprecation warnings, no constrained-layout warning. Statement coverage 5,049/5,533 = 91.25%; branch coverage 1,011/1,280 = 78.98%; combined coverage 6,060/6,813 = 88.95% (89% rounded). Coverage scope: config, core, database, services and ui; standalone root scripts are outside the measured scope. Earlier pre-packaging regression: 604/604; targeted packaging checks: 18/18. The executable accepted 67/67 database snapshots across two smoke sessions and 10/10 loopback TCP samples. See [final verification](docs/FINAL_ACCEPTANCE_REPORT.md) and [performance evaluation](docs/FINAL_PERFORMANCE_EVALUATION.md).

Phase 6 verification: 590/590 tests passed in 51.06 s on Windows 11 / Python 3.14.10, exit code 0; 31 known warnings (30 Qt deprecation, one constrained layout). No new coverage measurement or benchmark was run. See [Phase 6 verification](docs/ACADEMIC_INTEGRATION_REPORT.md).

Historical Phase 5 verification: 481/481 tests passed, 4,081/4,514 statements covered (90.40%), 788/1,018 branches covered (77.41%), combined coverage 88.02%. Controlled MySQL outage recovery and committed acknowledgement were verified. A reduced performance evaluation used one valid 15-second Overview run after 10-second warm-up and three single CLI timings. See the Phase 5 reports below; these results are not a full replicated benchmark.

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
- [Academic analytics](docs/ACADEMIC_ANALYTICS.md)
- [Matplotlib visualization](docs/ACADEMIC_VISUALIZATION.md)
- [Analytics dashboard](docs/ACADEMIC_ANALYTICS_DASHBOARD.md)
- [TCP communication](docs/NETWORK_COMMUNICATION.md)
- [Remote monitoring dashboard](docs/REMOTE_MONITORING_DASHBOARD.md)
- [Phase 6 verification](docs/ACADEMIC_INTEGRATION_REPORT.md)
- [Final project technical report](docs/FINAL_PROJECT_REPORT.md)
- [Final acceptance report](docs/FINAL_ACCEPTANCE_REPORT.md)
- [Final performance evaluation](docs/FINAL_PERFORMANCE_EVALUATION.md)
- [Windows packaging](docs/WINDOWS_PACKAGING.md)
- [Quick start](packaging/QUICK_START.md)
- [Logging and warnings](docs/LOGGING_AND_WARNING_MANAGEMENT.md)
- [Cross-platform compatibility](docs/CROSS_PLATFORM_COMPATIBILITY.md)
- [Changelog](CHANGELOG.md)

## Roadmap

| Phase | Status |
|---|---|
| 1 Environment | Complete |
| 2 Monitoring core | Complete / merged |
| 3 MySQL persistence | Complete / merged |
| 4 Desktop GUI | Complete / v0.4.0 |
| 5 Analytics and alerts | Complete / v0.5.0 |
| 6 Academic requirements integration | Complete / v0.6.0 |
| 7 Finalization and packaging | Implemented; Windows runtime accepted; release pending |

Use feature branches and pull requests. GUI baseline checkpoint: `973b8ae` (local tag `gui-baseline`). Do not commit credentials, virtual environments or generated coverage artifacts.
