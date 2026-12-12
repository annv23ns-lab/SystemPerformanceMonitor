# GUI testing report — Phase 4

## Environment and method

Windows 11, Python 3.14.10, PySide6/Qt 6.12.1, pytest 9.2.0, pytest-qt 4.5.0, pytest-cov 7.1.0. GUI tests use Qt fixtures, simulated snapshots and mocked workers/repositories where appropriate. Live MySQL fault and benchmark tests are separate integration evidence.

| Group | Cases | Passed |
|---|---:|---:|
| Existing core/service/database | 88 | 88 |
| Database retry | 6 | 6 |
| GUI environment | 4 | 4 |
| Reusable widgets | 18 | 18 |
| Charts/history buffer | 18 | 18 |
| Process model/view | 17 | 17 |
| Dashboard/history integration | 21 | 21 |
| MainWindow/shutdown | 14 | 14 |
| Total | 186 | 186 |

GUI-only: 92 passed, 94 deselected in 18.98 s. Final regression: 186 passed in 16.35 s. Coverage run: 186 passed in 21.95 s. These times describe individual runs, not performance guarantees.

## Coverage

Command:

```powershell
python -m pytest --cov=core --cov=services --cov=database --cov=config --cov=ui --cov-report=term-missing --cov-report=html
```

Total statements 2,896; missed 400; covered 2,496; statement coverage 86.19% (tool display 86%). This is statement coverage, not branch coverage. Earlier Phase 2/3 results (83%/91%) used narrower scopes and are not directly comparable.

| Module | Statements | Missed | Coverage |
|---|---:|---:|---:|
| ui/app.py | 26 | 26 | 0% |
| ui/controllers/monitoring_controller.py | 134 | 118 | 12% |
| ui/controllers/history_controller.py | 49 | 13 | 73% |
| ui/main_window.py | 193 | 26 | 87% |
| ui/pages/overview_page.py | 124 | 1 | 99% |
| ui/pages/cpu_page.py | 113 | 1 | 99% |
| ui/pages/memory_page.py | 124 | 1 | 99% |
| ui/pages/disk_page.py | 175 | 7 | 96% |
| ui/pages/network_page.py | 232 | 90 | 61% |
| ui/pages/process_page.py | 147 | 6 | 96% |
| ui/pages/history_page.py | 314 | 25 | 92% |
| ui/models/process_table_model.py | 67 | 3 | 96% |
| ui/widgets/process_table.py | 70 | 0 | 100% |
| ui/widgets/chart_history.py | 52 | 15 | 71% |
| ui/widgets/database_status_card.py | 57 | 0 | 100% |
| services/database_writer.py | 144 | 4 | 97% |
| database/connection.py | 63 | 10 | 84% |
| database/historical_repository.py | 53 | 0 | 100% |
| database/repository.py | 79 | 1 | 99% |
| core/process_monitor.py | 39 | 21 | 46% |
| services/process_worker.py | 54 | 20 | 63% |

Selected modules only; totals include all measured packages. Empty planned service files have zero statements and are not implemented features.

## Functional acceptance

Tests cover metric clamping, responsive layouts, status states, chart buffers/NaN, numeric sorting, PID/name search, selection preservation, history statistics/ranges/errors, active-page rendering, navigation and mocked shutdown. Compilation and dependency checks passed. SQL verification after optimized benchmark found 926 snapshots, 926 CPU/memory/disk I/O/network records each, 1,852 disk records and 15,194 process records; zero duplicate groups by system and timestamp. The benchmark history window contained 85 snapshots.

## Remaining risks

Mocked workers do not cover the real controller's full lifecycle. Entry point, monitoring controller, process scanning, network page and process worker need further automated coverage. Manual integration evidence supplements but does not increase statement coverage. Long-duration stability, memory leaks, Linux and fault shutdown timing remain unverified. Generated htmlcov and .coverage are local artifacts, not source deliverables.
