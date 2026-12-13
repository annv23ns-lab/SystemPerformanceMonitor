# Changelog

## 1.0.0 — Finalization and packaging (release candidate, 2026-12-14)

### Added
- Rotating application file logs and safe selected operational summaries.
- Windows x64 one-folder GUI and TCP client bundles using PyInstaller 6.22.3; explicit bundled resource and external configuration paths.
- Final verification, performance consolidation, packaging and handover documentation.
- Twenty additional automated test cases since v0.6.0 (610 total).

### Fixed
- Retired Matplotlib canvases no longer process deferred drawing; no constrained-layout warning in the finalization regression.
- Disk tests no longer require a physical partition to exist; added simulated Windows/Linux, unavailable and inaccessible partition cases.
- Missing QSS uses the default Qt theme.

### Verification
- Pre-packaging regression: 604 passed, 30 known warnings, 46.10 s; statement coverage 90.97%, combined coverage 89% rounded.
- Packaging-specific regression: 18 passed in 0.83 s, including six new cases. Final v1.0.0 regression: 610/610 passed in 45.92 s, exit code 0; 40 Matplotlib Qt high-DPI deprecation warnings, no constrained-layout warning. Statement coverage 5,049/5,533 = 91.25%; branch coverage 1,011/1,280 = 78.98%; combined coverage 6,060/6,813 = 88.95% (89% rounded). Coverage scope: config, core, database, services and ui; standalone root scripts are outside the measured scope.
- Windows GUI and client build succeeded; user accepted the main pages, six analytics charts, PNG/CSV/XLSX export, Alerts and Settings. Two packaged smoke sessions saved 67/67 snapshots, no failed/dropped/pending/in-flight snapshots; both exited 0. Local TCP accepted 10/10 samples, two IDs, zero rejects.

### Known limitations
- Unsigned Windows build; not yet tested on a clean machine without Python installed. MySQL is external. No schema migration from v0.6.0.
- Full Linux desktop support unverified. Local TCP only; no authenticated device identity or remote telemetry persistence.
- Known Matplotlib Qt high-DPI deprecation and occasional Qt ICC diagnostic; optional PyQtGraph OpenGL collection warning during build.
- No fresh full performance benchmark of the executable; no alert was emitted in the packaged smoke sessions. Historical benchmark limitations remain.

## 0.6.0 — Academic requirements integration

### Added
- Read-only historical analysis with Pandas and NumPy, aligned samples, quartiles, histograms, time buckets and pairwise Pearson correlation.
- Six Matplotlib charts, CLI PNG export and History Analytics Dashboard with cached chart switching.
- Local TCP JSON receiver and opt-in clients, bounded messages, validation and acknowledgements.
- Network Remote Monitoring dialog with per-client charts, bounded RAM history, start/stop and safe QThread shutdown.
- 109 additional automated tests (590 total) and academic integration documentation.

### Fixed
- Deprecated Matplotlib colormap mutation replaced with `with_extremes()`.
- Correlation heatmap layout and labels improved for wide canvases.
- Remote dialog close and restart lifecycle corrected to join the worker before destruction.

### Verification
- Windows full regression: 590 passed, 31 warnings, 51.06 s, exit code 0; dependency check clean.
- Local TCP CLI: 6/6 samples acknowledged, two client IDs, zero rejects, normal receiver shutdown.
- Local TCP GUI: 20/20 accepted and acknowledged, two IDs, zero rejects; 37/37 targeted regression tests after lifecycle fix.
- MySQL-backed academic GUI verified with up to 1,133 represented snapshots and 5,665 source rows in a selected 24-hour range.

### Known limitations
- Local TCP demonstration only; no LAN, authenticated device identities, encryption, remote commands or MySQL writes for client telemetry.
- Academic reads use separate transactions; gaps remain missing, sample-weighted means are not time-weighted and correlation is not causation.
- Known warnings: Qt high-DPI deprecation (30) and one Matplotlib constrained-layout warning during chart-switch test. ICC diagnostic may also occur outside pytest warnings summary.
- No fresh coverage or performance benchmark in Phase 6. Windows packaging and cross-platform validation remain Phase 7 work.


## 0.5.0 — Phase 5 (2026-12-12)

### Added
- Resource statistics and historical trend analysis, with explicit missing samples, gaps and bounded report ranges.
- Configurable CPU, RAM, swap and per-partition disk alerts with confirmation, hysteresis and recovery transitions.
- Additive alert-event migration, idempotent event identity, committed history and event acknowledgement.
- Independent background alert writer with bounded RAM queue and connection-acquisition retries.
- Live Alerts and Application Settings pages; local settings apply on restart.
- Structured performance reports, TXT CLI and GUI preview, CSV and XLSX export; openpyxl dependency.
- 295 additional automated tests (481 total), integration diagnostics and technical documentation.

### Verification
- 481 tests passed, statement coverage 90.40%, pure branch coverage 77.41%, combined 88.02%.
- Real MySQL outage: 1/1 synthetic alert and 36/36 submitted monitoring snapshots committed, no failed or dropped writes; synthetic cleanup and readback passed.
- SQL integrity checks across 1,119 snapshots found no missing CPU/memory/disk I/O/network rows or duplicate groups; persisted acknowledgement verified.
- Reduced performance evaluation: one valid 15-second Overview run, 1.265% normalized CPU, 274.569 MiB RSS, 2.0262 ms mean GUI callback; report and CSV/XLSX CLI operations each completed in under one second on the fixed 85-snapshot dataset.

### Known limitations
- No hot reload or active-alert reconstruction across restart; acknowledgement is not recovery.
- RAM-only queues and no universal recovery guarantee for ambiguous commits or abrupt termination.
- Summary exports, separate report transactions, bounded history; no raw process/disk I/O report statistics.
- Phase 5 full comparative suite was deferred in favor of a short smoke evaluation; no causal or long-duration performance claims. Linux validation and packaging remain pending.

## 0.4.0 — Phase 4 (2026-12-12)

### Added
- Desktop dashboard with Overview, CPU, Memory, Disk, Network, Processes and History pages; Alerts and Settings placeholders.
- Responsive metric grids, shared status widgets and database persistence statistics.
- Bounded chart history and active-page rendering; Qt Model/View process table with numeric sorting and search.
- Connection-acquisition retries, backoff, in-flight accounting and shutdown queue handling.
- 92 automated GUI tests and six database retry tests, bringing the suite to 186.
- GUI benchmark datasets and technical documentation.

### Verification
- 186 tests passed; 86% statement coverage across core, services, database, config and UI.
- 15/15 optimized benchmark runs valid; 210 successful writes including warm-up; no failed or dropped writes during the benchmark.
- Final SQL count: 926 snapshots, zero duplicate timestamp groups.

### Known limitations
- Process table update reduction 17.14%, below 50% target. Navigation RSS increased 3.99%; History event delay increased in the observed comparison.
- RAM-only database queue; no exactly-once guarantee for ambiguous commits; no long-duration memory leak validation.
- Linux compatibility, analytics, alerts, settings functionality, reporting and packaging remain pending.

## 0.3.0 — Phase 3
- Eight-table MySQL schema, pooled connections, transactional persistence, background database writer and historical repository.
- 88 automated tests passed; 91% coverage within the then-current scope.
- Asynchronous database benchmark reduced mean monitoring-thread blocking from 99.4836 to 1.0686 ms.
- Merged in pull request #2 (`00c1c0a`).

## 0.2.0 — Phase 2
- CPU, memory, disk, network and process monitoring; TTL cache and background process worker.
- Configurable real-time monitoring and snapshot timing.
- 38 automated tests passed; 83% coverage within the then-current scope.
- Merged in pull request #1 (`d1e4e81`).
