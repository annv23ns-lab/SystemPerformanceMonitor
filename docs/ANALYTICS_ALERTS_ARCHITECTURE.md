# Phase 5 — Analytics and Alerts Architecture

**Status:** Proposed design for implementation  
**Starting version:** v0.4.0  
**Starting commit:** `78667ab`  
**Development branch:** `feature/analytics-alerts`  
**Target version:** v0.5.0

## 1. Scope and compatibility

Phase 5 extends the existing Windows-verified Python/PySide6 monitoring application with historical statistics, trend analysis, threshold-based alerts, alert history, configurable alert rules and report/export functionality. The existing monitoring, GUI, and persistence paths remain operational. The 186 passing tests and Phase 4 benchmark CSVs form the regression baseline; the observed improvements do not establish a fully controlled causal comparison.

The initial database has eight tables: `systems`, `monitoring_snapshots`, `cpu_metrics`, `memory_metrics`, `disk_metrics`, `disk_io_metrics`, `network_metrics`, and `process_metrics`. The current analytics, alert and report service files are empty. Phase 5.1 is design only: no application code, database schema, privileges, dependencies or configuration values are changed.

## 2. Component design

```mermaid
flowchart TD
    M[Monitor Service] --> S[Realtime snapshots]
    S --> G[Existing GUI]
    S --> W[Existing Database Writer]
    W --> D[(MySQL monitoring tables)]
    S --> A[Alert evaluation]
    A --> Q[Bounded alert persistence queue]
    Q --> R[Alert repository]
    R --> E[(Proposed alert events table)]
    D --> H[Historical repository / query worker]
    H --> N[Analytics service]
    N --> V[Analytics results in History]
    N --> P[Report service / export worker]
    E --> B[Alerts dashboard]
    E --> P
    C[Validated settings] --> A
```

Arrows describe the intended data flow, not existing Phase 5 implementations. The monitoring controller should evaluate alerts once per new sample outside the GUI thread. Heavy historical queries, statistics and export run in background workers; results are delivered to GUI widgets through Qt signals. Database failures must not stop real-time monitoring. Preserve active-page rendering and existing bounded chart history. Avoid adding unbounded queues or retaining full process lists for analytics.

## 3. Analytics contract

`services/analytics_service.py` should start with pure, deterministic operations on already-loaded historical records. Database access, Qt widgets and filesystem writes are separate concerns. The initial statistics API returns a sample count, minimum, maximum, arithmetic mean, median, P95, and optionally population standard deviation for each selected numeric metric. Specify nearest-rank P95 (rank = ceil(0.95 * n), one-based); use the same convention in documentation and tests. Missing, non-numeric, NaN and infinite values are excluded and counted as invalid; zero is a valid observation. Empty inputs have count zero and unavailable statistics (`None`), not artificial zeros. Reject booleans as numeric measurements. Define an explicit metric range policy in implementation rather than silently clipping observations.

| Metric | Stored field | Unit / treatment |
|---|---|---|
| CPU utilization | `cpu_metrics.usage_percent` | % |
| RAM utilization | `memory_metrics.ram_usage_percent` | % |
| Swap utilization | `memory_metrics.swap_usage_percent` | %; unavailable if `swap_total = 0` |
| Disk utilization | `disk_metrics.usage_percent` | % per mountpoint; aggregate via sum(used)/sum(total), not mean of percentages |
| Disk read/write throughput | `disk_io_metrics.read_speed`, `write_speed` | bytes/s; verify producer units before implementation |
| Network throughput | `network_metrics.upload_speed`, `download_speed` | bytes/s; verify producer units before implementation |
| Collection time | `monitoring_snapshots.collection_time_ms` | ms |
| Process metrics | `process_metrics` | historical top-process subset; not a complete historical process census |

Calculate disk aggregate per snapshot before calculating statistics over time. Track sample count and missing data per series. Use UTC at persistence and query boundaries, and local time for display. Specify inclusive time-range bounds to match the existing historical API when integrating. Avoid multiplying rows by joining disk and process records directly to the same aggregate. For the first GUI integration, reuse the History page and existing maximum custom range (7 days, subject to code verification). For larger datasets, add bounded queries/aggregation in a later measured iteration. Statistics describe sampled observations, not continuous time-weighted utilization. Trend analysis (5.3) will define time buckets, gaps and sustained-load detection separately.

## 4. Alert engine contract

The starting threshold defaults are inherited from application settings: CPU 85%, RAM 85%, Disk 90%, Swap 80%. Proposed behavior below is a design decision, not yet implemented:

- Evaluate CPU/RAM/Swap per fresh real-time snapshot and Disk per mountpoint using fresh partition data (do not count repeated cached partition readings as independent observations).
- Enter a warning state at or above the threshold for three consecutive valid observations. Enter critical at or above threshold + 10 percentage points, capped at 100%, for three valid observations. Apply a 5-percentage-point hysteresis margin below the relevant threshold for recovery or de-escalation. Use three consecutive valid observations to confirm recovery/de-escalation. Define and test exact equality and severity transition rules before implementation.
- Track alert identity by system, metric and resource key (e.g., disk mountpoint). Emit one event for activation, severity change and recovery rather than an event every second. Acknowledgement is a user action distinct from recovery.
- Missing/invalid samples do not cause new alerts or false recovery. Reset confirmation streaks when observation continuity is broken; retain active state until valid evidence supports transition. A missing partition or unavailable swap is not a measured zero.
- Use monotonic time for elapsed durations and UTC timestamps for persisted events. Keep alert evaluation independent of the 5-second database snapshot schedule.
- Provide bounded state/queue handling and visible error/drop counters. A RAM-only queue is not durable; do not claim exactly-once delivery or guaranteed retention during outages.

These defaults are intentionally configurable later and must be validated against synthetic sequences. No machine-learning anomaly detector is included in this release scope.

## 5. Persistence and migration plan (5.5)

Add an alert-event table through a separate, versioned, additive migration, also update the fresh-install schema at that step. Do not drop or truncate any Phase 4 table. Proposed fields: event ID, stable client-generated event key (unique), system ID (foreign key), episode identifier, metric/resource key, event type, severity, observed value, threshold, event timestamp (UTC), optional acknowledgement timestamp. Define indexes for system/time and episode queries. Alert events must not require a corresponding persisted snapshot, because alert evaluation is more frequent than database snapshot writes. Resolve system identity using the existing system repository conventions; verify this path before integration. Decide restart-state reconstruction and acknowledgement storage semantics during 5.5; do not silently duplicate activation events after restart.

Use a privileged migration session only for DDL. Keep the application account restricted to the necessary data operations; verify existing grants rather than expanding privileges by default. Back up the database before migration and test on a separate schema first. Preserve the existing transaction and conservative retry semantics; only retry operations with a defined safe policy, and use the unique event key to prevent duplicate inserts where applicable. Exactly-once behavior is not implied by this design.

## 6. UI and settings plan

Reuse the History page for statistical summaries and trend charts first. Implement the existing Alerts and Settings placeholders in 5.6 and 5.7. Alerts should display active/historical events, severity, metric/resource, timestamps, acknowledgement state, and persistence status; use filters and bounded results. Settings should validate thresholds and confirmation parameters before application. Proposed persistence is a local JSON settings file, with safe defaults if absent, validation on load, and an atomic replacement on save. Do not include DB credentials in this settings file or commit user-specific runtime configuration. Keep the existing `.env` configuration mechanism and `APP_VERSION` at 0.4.0 during development.

## 7. Reporting and export plan

Reports use a selected system and time range, include metric units, data counts, generation time, statistics and alert summary, and identify missing data. Use the same calculated statistics as the GUI to avoid inconsistent results. CSV and Excel exports operate on bounded result sets in a background task. Verify the Excel writer dependency before 5.9 and record it in requirements if needed. Treat text from process names and other external fields as text in spreadsheet exports to avoid formula interpretation. Report failures without blocking monitoring; avoid automatically exporting secrets, host identifiers or other sensitive data unless explicitly included by the user.

## 8. Implementation roadmap and acceptance gates

| Step | Work | Acceptance evidence |
|---|---|---|
| 5.1 | Architecture | Reviewed design; no runtime changes |
| 5.2 | Resource Statistics Service | Deterministic tests for normal, empty, invalid, single and repeated observations; explicit units/P95 |
| 5.3 | Historical Trend Analysis | Correct buckets, time ranges, gaps and sustained-load tests |
| 5.4 | Threshold Alert Engine | State transitions, confirmation, hysteresis, invalid/missing data, no repeated alerts |
| 5.5 | Alert Persistence | Non-destructive migration, event identity, read/write/retry and outage tests |
| 5.6 | Alerts Dashboard | Filtering, active/history views, acknowledgement, no GUI blocking |
| 5.7 | Application Settings | Validated persistence, defaults, runtime update behavior |
| 5.8 | Performance Report Generation | Consistent report summaries and error handling |
| 5.9 | CSV and Excel Export | Correct units, rows, file handling and safe text export |
| 5.10 | Automated Testing | Existing 186 tests plus new tests pass |
| 5.11 | Performance Evaluation | Repeat comparable Phase 4 workloads; document overhead and alert latency |
| 5.12 | Documentation and GitHub Merge | Verified docs, PR, main synchronization and v0.5.0 release |

Performance targets proposed for later validation: no missed monitoring intervals under nominal comparable load; no database or display errors in nominal tests; measure alert evaluation time and end-to-end detection latency separately. Confirm the alert rule timing at each source cadence, rather than assuming all resources update every second. Compare against the Phase 4 optimized benchmark in comparable conditions; set quantitative overhead thresholds before 5.11. Do not alter raw benchmark records or existing tags.

## 9. Known boundaries

Phase 4 had 186 passing tests and 86% rounded statement coverage on Windows. GitHub CI, Linux compatibility, long-duration memory stability, durable retry queues and complete coverage of worker execution remain open limitations. Phase 5 design choices are provisional until implemented and tested; the architecture does not itself certify new features. No database migration or dependency installation is required in 5.1.
