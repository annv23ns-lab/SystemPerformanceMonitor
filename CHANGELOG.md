# Changelog

## 0.5.0 — release candidate (2026-12-12)

### Added
- Resource statistics and historical trend analysis, with explicit missing samples, gaps and bounded report ranges.
- Configurable CPU, RAM, swap and per-partition disk alerts with confirmation, hysteresis and recovery transitions.
- Additive alert-event migration, idempotent event identity, committed history and event acknowledgement.
- Independent background alert writer with bounded RAM queue and connection-acquisition retries.
- Live Alerts and Application Settings pages; local settings apply on restart.
- Structured performance reports, TXT CLI and GUI preview, CSV and XLSX export; openpyxl dependency.
- 295 additional automated tests (481 total), integration diagnostics and technical documentation.

### Verification
- 481 tests passed, statement coverage 90.41%, pure branch coverage 77.41%, combined 88.02%.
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
