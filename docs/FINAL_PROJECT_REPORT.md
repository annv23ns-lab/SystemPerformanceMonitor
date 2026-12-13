# System Performance Monitor — Final technical project report

Version: 1.0.0 release candidate | 2026-12-14 | Windows desktop application

## 1. Objective and scope

Build a Python desktop application to observe system resource utilization in real time, preserve historical samples in MySQL, analyze and visualize recorded data, evaluate threshold alerts and demonstrate TCP/IP communication. The application is an educational monitoring tool, not a remote administration or authenticated distributed monitoring platform.

## 2. Academic requirement mapping

| Requirement | Implementation | Verification reference |
|---|---|---|
| Desktop GUI | PySide6 Qt Widgets, PyQtGraph | GUI user guide, GUI testing report |
| Python resource collection | psutil; cached system data and background process worker | Core tests, final acceptance |
| NumPy | Array-based charts and distribution calculations | Academic analytics and visualization docs |
| Pandas | Snapshot alignment, grouping and tabular analysis | Academic analytics docs |
| Matplotlib | Resource and network trends, resource means, histogram, box plot and Pearson heatmap; PNG export | Academic visualization and final acceptance |
| MySQL | Pooled connections, parameterized queries, transactions, asynchronous snapshot/alert persistence | Database fault tolerance and alert persistence docs |
| TCP/IP socket | Opt-in localhost JSON telemetry and ACK, bounded receiver history | Network communication and final acceptance |
| Reporting | Summary TXT, CSV and XLSX using openpyxl | Report export docs |

## 3. System architecture and data model

The `core` modules collect CPU, RAM/swap, disk, network and process metrics. `MonitorService` coordinates collection and cache use. `MonitoringController` connects workers to GUI pages; independent bounded writers persist monitoring samples and alert events through repositories. History and reporting use separate read operations. Academic analysis aligns historical rows by snapshot ID and computes sample-weighted statistics, retaining missing data as gaps. The remote dialog uses a separate receiver worker and an in-memory per-label sample history, not the database writer. See the architecture diagram in the [README](../README.md).

MySQL schema: `systems`, `monitoring_snapshots`, `cpu_metrics`, `memory_metrics`, `disk_metrics`, `disk_io_metrics`, `network_metrics`, `process_metrics`, `alert_events`. The system and snapshot identifiers link the monitoring records; alert events have their own event identities. Fresh installs use `database/schema.sql`; an older installation lacking `alert_events` requires the documented additive migration. No new migration is needed from v0.6.0.

Default monitoring interval is 1 s; persistence and process refresh are 5 s; partition and interface caches are 10 s. Alert evaluation uses configurable warning/critical levels, confirmation and hysteresis. Acknowledgement does not mean recovery. The settings file is local and rules apply after restart.

## 4. Implementation roadmap

| Phase | Outcome |
|---|---|
| 1 | Development environment and repository |
| 2 | Resource monitoring, cache, process worker |
| 3 | MySQL persistence, history and asynchronous writer |
| 4 | Desktop GUI and responsiveness optimization |
| 5 | Analytics, alerts, settings and reports |
| 6 | NumPy/Pandas analysis, Matplotlib and local TCP |
| 7 | Audit, warning remediation, logs, selected cross-platform tests, final verification, Windows packaging and documentation; release pending |

## 5. Evaluation and evidence

Phase 3 database comparison used three 60-second repetitions per mode; mean monitoring-path blocking fell from 99.4836 to 1.0686 ms (98.93%). Phase 4 GUI comparison used five scenarios, three repetitions each per stage (60 s + 10 s warmup); mean GUI callback fell from 26.4601 to 2.8438 ms (89.25%), normalized CPU from 2.3498% to 1.6032% (31.77%) and RSS from 299.0055 to 287.3561 MiB (3.90%). The process refresh reduction target of 50% was not met (17.14% observed), and some History/Navigation metrics regressed. Phase 5 reduced evaluation used a short Overview smoke and single CLI timings on 85 snapshots. These historical measurements are not new v1.0.0 benchmarks. See [final performance evaluation](FINAL_PERFORMANCE_EVALUATION.md) for methodology, results and limitations.

The last full regression before packaging passed 604 tests with 90.97% statement coverage and 89% rounded combined coverage; targeted packaging tests passed 18/18. Final v1.0.0 regression: 610/610 passed in 45.92 s, exit code 0; 40 Matplotlib Qt high-DPI deprecation warnings, no constrained-layout warning. Statement coverage 5,049/5,533 = 91.25%; branch coverage 1,011/1,280 = 78.98%; combined coverage 6,060/6,813 = 88.95% (89% rounded). Coverage scope: config, core, database, services and ui; standalone root scripts are outside the measured scope. Both Windows executable bundles built successfully. Runtime acceptance saved 67/67 monitoring snapshots in two sessions, accepted 10/10 loopback TCP samples and exited normally. User-confirmed GUI/export results and independently supported log evidence are distinguished in the [acceptance report](FINAL_ACCEPTANCE_REPORT.md).

## 6. Deployment and demonstration

Use the complete Windows x64 one-folder GUI and client bundles; keep `_internal` directories. MySQL Server is external. Use a dedicated local account and private `.env` next to the executable; never ship the real `.env`. The source launch command is `python -m ui.app` from the root. The Windows release candidate is unsigned. See [Quick start](../packaging/QUICK_START.md) and [Windows packaging](WINDOWS_PACKAGING.md).

Suggested classroom sequence: open the GUI and resource pages; show database status and a History range; demonstrate the six analytics charts and export; preview a report and export CSV/XLSX; explain alert settings and acknowledgement; start the local TCP receiver and run the two packaged clients; stop the server and close the GUI, then inspect the shutdown log. No external machines or internet-facing listener are necessary.

## 7. Limitations and future work

The desktop was validated on the development Windows machine; clean-machine and full Linux GUI/MySQL validation remain open. TCP is localhost-only, opt-in, not authenticated and stores receiver samples in RAM. Alert runtime state is session-local. RAM queues do not guarantee recovery after abrupt termination; database shutdown grace is not a hard bound on blocked I/O. Academic queries cap ranges and results, but the row cap is checked after fetching; independent reads do not guarantee a single cross-query snapshot. Historical statistics are sample-weighted, not duration-weighted; missing values are not zero and correlation does not establish causation. Known library warnings remain. The packaged smoke did not generate new alert events or measure throughput under sustained load.

## 8. Conclusion

The project implements the planned academic desktop monitoring, database, analytics, visualization and local network demonstration requirements. It has passed targeted and broad regression checks and Windows runtime acceptance within the documented scope. Final release gates remain as listed in the acceptance report; no claim of published v1.0.0 or validated production deployment is made before completion.
