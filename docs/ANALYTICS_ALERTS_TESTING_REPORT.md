# Analytics & Alerts — Testing Report (Phase 5.10)

**Date:** 2026-12-12  
**Branch:** `feature/analytics-alerts`  
**Release target:** v0.5.0 (application version remains v0.4.0 during validation)

## 1. Scope and evidence

This report records the supplied Windows terminal results, GUI observations, MySQL integration results and read-only SQL integrity checks through Phase 5.10. It is a validation checkpoint, not a claim that every execution path or operating condition is tested. Phase 5.11 performance measurements are separate.

Environment: Windows 11, ThinkPad P15 G2, Python 3.14.10, pytest 9.2.0, pytest-cov 7.1.0, pytest-qt 4.5.0, PySide6 / Qt 6.12.1 and MySQL Community Server 8.4.13. `pip check` reported no broken requirements during Phase 5.10. The coverage scope is `core`, `services`, `database`, `config`, `ui`; CLI scripts and tests are not included in that source coverage scope.

## 2. Automated regression tests

| Component | Tests passed |
|---|---:|
| Phase 1–4 existing suite | 186 |
| Analytics service | 37 |
| Trend service | 41 |
| Alert service | 56 |
| Alert repository | 40 |
| Alert runtime (initial) | 16 |
| Alerts dashboard | 10 |
| Alert settings | 24 |
| Settings page | 6 |
| Report service | 25 |
| Report export | 18 |
| Report dialog | 5 |
| Monitoring controller additional tests | 13 |
| Alert runtime additional tests | 4 |
| **Total** | **481** |

All 481 tests passed in the final statement-coverage run (27.13 s) and the branch-enabled run (26.09 s). The preceding 464-test suite passed before the 17 additional tests. The controller tests exercise `run()` synchronously with mocks and simulated time; they are not a complete concurrent QThread stress test.

The Alerts GUI initially encountered a `QWidget.metric()` name collision; Fix 01 renamed the combo box to `metric_combo` and updated test references. The subsequent 10 GUI tests and full regression suite passed. CSV/Excel export and report preview on the Windows machine were confirmed by the user; the generated workbook itself was not independently inspected in this review.

## 3. Coverage evaluation

| Metric | Phase 4 | Phase 5 before extra tests | Phase 5 final |
|---|---:|---:|---:|
| Tests passed | 186 | 464 | 481 |
| Statements | 2,896 | 4,514 | 4,514 |
| Covered statements | 2,496 | 3,955 | 4,081 |
| Missing statements | 400 | 559 | 433 |
| Statement coverage | 86.19% | 87.62% | 90.41% |

The 17 extra tests cover 126 additional statements without modifying application code or changing the measured source scope. Missing statements fell by 22.54% relative to the 464-test run. Statement coverage increased by 2.79 percentage points relative to that run and 4.22 points relative to Phase 4 (computed using unrounded ratios).

Final branch-enabled run: 1,018 branches, 788 covered, 230 missing; pure branch coverage = 77.41%. Combined coverage = (4,081 + 788) / (4,514 + 1,018) = 88.02%. The terminal rounded these statement/combined percentages to 90% and 88%. Branch coverage is not the same as combined coverage. Phase 4 did not measure branch coverage. The 118 `BrPart` entries are not the total number of missing branches.

| Module | Statements | Missing | Statement coverage (rounded) | Target |
|---|---:|---:|---:|---|
| `services/analytics_service.py` | 98 | 2 | 98% | >=90%, PASS |
| `services/trend_service.py` | 148 | 2 | 99% | >=90%, PASS |
| `services/alert_service.py` | 179 | 2 | 99% | >=90%, PASS |
| `services/report_service.py` | 80 | 0 | 100% | >=90%, PASS |
| `services/report_export.py` | 108 | 4 | 96% | >=90%, PASS |
| `services/alert_runtime.py` | 50 | 0 | 100% | improved from 88% |
| `services/alert_writer.py` | 159 | 8 | 95% | measured |
| `database/alert_repository.py` | 146 | 11 | 92% | measured |
| `ui/controllers/monitoring_controller.py` | 171 | 30 | 82% | improved from 12% |
| `ui/pages/alerts_page.py` | 228 | 10 | 96% | measured |
| `config/alert_settings.py` | 77 | 0 | 100% | measured |
| `ui/pages/settings_page.py` | 85 | 0 | 100% | measured |
| `ui/pages/report_dialog.py` | 143 | 22 | 85% | measured |

Overall statement target >=85% met. Remaining notable gaps include Network Page (61%), Process Monitor (46%), Process Worker (63%), MainWindow (78%) and application entry point (0%). Placeholder Page remains in scope (0%); no exclusion was made to inflate coverage. Coverage measures executed source paths, not absence of defects.

## 4. Integration validation

- Migration 005 was exercised on a separate test schema and then on the application schema after a successful 2,354,804-byte backup. Backup restore was not tested. Eight original tables retained their row counts after migration; `alert_events` was added as the ninth table. The application account retained its existing schema-scoped SELECT, INSERT, UPDATE and DELETE grants.
- Repository integration: four synthetic events inserted and queried, idempotent replay and acknowledgement preservation verified, identity conflict rejected, and all four test event keys absent after rollback.
- Realtime integration: six successful submissions produced five unique committed rows, read back in a separate transaction; synthetic system cleanup passed.
- Settings: temporary RAM warning threshold 40% applied after restart, real RAM activation recorded, live and committed history displayed; user confirmed restoration of the configuration after testing. No recovery event is inferred from a restart.
- Reports: fixed 2026-12-11 00:00–15:00 UTC window retained 85 CPU/memory/network records and 170 disk records. CPU mean 13.6506%, RAM mean 83.6565%, aggregate disk mean 51.9095%; 180 buckets, 175 empty, three internal gaps and two RAM high-load runs. Report TXT written and read back (4,868 bytes). Second window, 2026-12-12 07:45–08:00 UTC, contained 44 snapshots and one committed RAM warning. Report analysis uses fixed historical thresholds rather than current settings; coverage of time buckets is not uptime.

## 5. Local MySQL outage test

Test script: `test_alert_outage.py --allow-test-writes`, with independent GUI session and controlled stop/start of local MySQL84. The initial attempt was rejected because the event was committed without a retry; it is not counted as a successful fault test. The subsequent valid run registered synthetic system ID 1101, produced one synthetic CPU warning while the MySQL endpoint refused connections (error 2003 / Windows 10061), and restored service within the retry policy. No artificial CPU stress was used.

| AlertWriter metric | Offline observation | Recovered | Shutdown |
|---|---:|---:|---:|
| Submitted events | 1 | 1 | 1 |
| Successful writes | 0 | 1 | 1 |
| Failed / dropped | 0 / 0 | 0 / 0 | 0 / 0 |
| Pending / in-flight | 0 / 1 | 0 / 0 | 0 / 0 |
| Retry attempts | 0 | 11 | 11 |
| Recovered events | 0 | 1 | 1 |
| Evaluation errors | 0 | 0 | 0 |
| Status | retrying | ready | stopped |

The initial offline counter was captured before the first recorded retry. Committed readback, synthetic cleanup and local outage integration all reported PASS. At shutdown `is_running=False`, `last_error=None`.

Concurrent application DatabaseWriter: 36 submitted / 36 successful snapshots, 13 retries, one recovered snapshot, zero failed/dropped/pending/in-flight, last snapshot ID 1119, average write 19.24 ms, writer stopped. The live application AlertRuntime recorded 554 accepted and 162 ignored frames, one skipped snapshot during the session, no evaluation errors and no natural alert events. The synthetic alert was generated by the separate test script, not the GUI session.

This demonstrates pre-transaction connection recovery for the tested outage. Retry counts are not outage duration measurements. GUI responsiveness during the outage was not independently measured; no offline screenshot was supplied. Queues are RAM-only and no crash/power-loss durability or ambiguous-commit recovery guarantee is claimed.

## 6. Database integrity after outage

Read-only checks on `system_performance_monitor`, with the application closed:

| Table | Before Phase 5 migration | After Phase 5.10 |
|---|---:|---:|
| systems | 1 | 1 |
| monitoring_snapshots | 939 | 1119 |
| cpu_metrics | 939 | 1119 |
| memory_metrics | 939 | 1119 |
| disk_metrics | 1878 | 2238 |
| disk_io_metrics | 939 | 1119 |
| network_metrics | 939 | 1119 |
| process_metrics | 15386 | 18073 |
| alert_events | not present | 1 |
| Total rows | 21960 | 25908 |

- LEFT JOIN checks: missing CPU, memory, disk I/O and network records all zero across 1119 snapshots.
- Duplicate `(system_id, collected_at)` snapshot groups: zero.
- Duplicate alert `event_key` groups: zero.
- Synthetic systems matching `spm-test-alert-%`: zero.
- Disk row count equals twice the snapshot count in aggregate; the provided SQL does not establish two partitions in every individual snapshot or verify all process records individually.

### Persisted acknowledgement

Event ID 17, system ID 1, metric `ram`, event type `activation`, severity `warning`, observed value 58.9%, threshold 40%. Created `2026-12-12 07:53:06.454413` UTC; acknowledged `2026-12-12 08:38:04.497343` UTC. SQL confirms acknowledgement is stored while event type and severity are unchanged. The event is a deliberate threshold test and must be distinguished from normal operating alerts in subsequent analysis. The elapsed acknowledgement time is user/test timing, not software latency. A dedicated post-restart GUI acknowledgement check was not separately documented; database persistence was verified directly.

## 7. Acceptance and outstanding limits

Phase 5.10 passes the defined automated test, statement coverage, integration, acknowledgement persistence, controlled outage and queried integrity criteria. The final 481-test suite is the regression checkpoint for Phase 5.11/5.12. No source changes are needed to satisfy these criteria. Residual uncovered paths, sustained-load and cross-platform behavior, queue durability on abrupt shutdown, consistency across separate report transactions and performance overhead remain limitations. A formal benchmark is still required before release.

## 8. Reproduction

Run from the project root with the virtual environment active. Integration scripts may write synthetic rows only when explicitly enabled; use a local development database and restore the MySQL service promptly during the outage exercise.

```powershell
python -m pip check
python -m pytest -q --cov=core --cov=services --cov=database --cov=config --cov=ui --cov-report=term-missing --cov-report=html
python -m pytest -q --cov=core --cov=services --cov=database --cov=config --cov=ui --cov-branch --cov-report=term-missing
python -m coverage json -o "$HOME\SPM_Reports\phase5_coverage.json"
```

The supplied terminal evidence is the basis of this report; tests were not rerun on the author's machine during report preparation. Related documents: [architecture](ANALYTICS_ALERTS_ARCHITECTURE.md), [alert persistence](ALERT_PERSISTENCE.md), [realtime persistence](REALTIME_ALERT_PERSISTENCE.md), [report export](REPORT_EXPORT.md), [Phase 4 testing](GUI_TESTING_REPORT.md).
