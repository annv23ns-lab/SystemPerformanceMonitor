# GUI architecture — Phases 4–6

## Responsibilities

`ui/app.py` creates the Qt application, applies the dark theme and starts the MainWindow event loop. `ui/main_window.py` coordinates sidebar navigation, snapshots, database status and shutdown. Qt widgets are updated on the GUI thread. `MonitoringController` is a QThread that collects snapshots through MonitorService, emits them to the window and periodically submits persistence work. ProcessWorker samples process data separately; slower partition/interface data is cached.

```mermaid
flowchart LR
    M[MonitoringController QThread] -->|Snapshot signal| W[MainWindow GUI thread]
    W --> B[ChartHistory numeric buffer]
    W --> P[Active page only]
    M --> Q[Bounded queue]
    Q --> D[DatabaseWriter thread]
    D --> SQL[(MySQL)]
    H[HistoryController QThread] --> SQL
    H -->|Results / error signals| HP[HistoryPage]
```

## Rendering design

- The sidebar selects one of nine pages. Seven pages implement monitoring/history features; Phase 5 implements Alerts and Settings without adding navigation entries.
- MainWindow retains the latest snapshot, appends numeric metrics to ChartHistory and updates only the active realtime page. History does not receive hidden realtime page updates.
- On navigation, the latest snapshot and bounded history restore charts without duplicate samples. CPU core history is restored when the number of cores changes.
- Realtime charts reuse existing curves, cached x-coordinates and bounded deques. Finite-data connections handle missing values; expensive antialiasing is disabled for realtime curves.
- ResponsiveMetricGrid uses two columns below its 900 logical-pixel breakpoint and four columns at or above it.
- ProcessTable uses QTableView, ProcessTableModel and ProcessFilterModel. Display strings and numeric sort roles are separate. Selection identity combines PID and creation time to avoid selecting a different process when a PID is reused.

## History

HistoryController executes repository queries off the GUI thread. HistoryPage supports last hour, last 24 hours, last seven days and custom ranges (maximum seven days). Local input times are converted to UTC for database queries. Results feed CPU, memory, aggregate disk and network charts and summary statistics. Empty and failed queries are represented explicitly. Relative ranges are refreshed before querying.

## Phase 5 additions

MonitoringController also coordinates AlertRuntime, an independent AlertWriter queue and live alert signals. Committed alert history uses a separate worker. MainWindow loads validated local alert rules at startup; Settings saves only for the next restart. History opens a report dialog that generates a structured report in a QThread and exports the same report object in a worker. See [Phase 5 architecture](ANALYTICS_ALERTS_ARCHITECTURE.md) and [report export](REPORT_EXPORT.md).

## Phase 6 additions

History opens a separate academic analytics dialog. A worker performs read-only repository queries and Pandas/NumPy analysis; Matplotlib rendering and PNG export run on the GUI thread and chart switching reuses the result. The Network page opens a local TCP demonstration dialog. Its receiver runs in a QThread, accepts short connections sequentially and publishes lock-protected state and bounded per-ID history. A GUI timer polls every 500 ms. No remote samples enter MySQL or the local alert engine. The nine sidebar entries remain unchanged. See [academic dashboard](ACADEMIC_ANALYTICS_DASHBOARD.md) and [local TCP dashboard](REMOTE_MONITORING_DASHBOARD.md).

## Lifecycle

Monitoring runs at a nominal one-second interval; process and database work have independent five-second intervals. On closing, MainWindow requests interruption and waits for monitoring, historical and alert-history workers and any active report dialog operation to finish. The academic dialog waits for active analysis. Remote dialog close and completion stop and join its worker before Qt destruction; Stop Server remains asynchronous. DatabaseWriter and AlertWriter attempt to flush accepted work within their shutdown policies. See [fault tolerance](DATABASE_FAULT_TOLERANCE.md) for durability limitations.

## Design tradeoffs

Active-page updates reduce unnecessary painting but moving between pages requires restoration work. Navigation RSS rose in the benchmark; no long-duration leak test has been performed. History queries remain unpaginated. The architecture is validated on Windows 11, not yet across all intended platforms.
