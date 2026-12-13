# Final acceptance report — v1.0.0 candidate

Date: 2026-12-14 (Vietnam local time). Branch: `feature/finalization-packaging`; base: `31a9dfb` (v0.6.0). Windows runtime acceptance completed; Git release not yet published.

## Test evidence

| Stage | Result | Scope |
|---|---|---|
| Phase 6 regression | 590/590, 51.06 s | Historical v0.6.0 |
| Phase 7.2 targeted | 60/60, 15.53 s | Logging, Matplotlib and monitoring controller |
| Phase 7.3 targeted | 18/18, 1.23 s | Disk and monitor service on Windows |
| Phase 7.4 regression | 604/604, 46.10 s, exit 0 | Before packaging; Windows, coverage enabled |
| Phase 7.6 targeted | 18/18, 0.83 s, exit 0 | Runtime paths, theme, database connection, logging |
| Final regression | 610/610, 45.92 s, exit 0 | After all packaging changes |

Python 3.14.10; pytest 9.2.0; PySide6/Qt 6.12.1; MySQL 8.4.13; PyInstaller 6.22.3. Phase 7.4 covered 5,017 of 5,515 statements (90.97%), 89% combined statement/branch coverage (rounded), 1,278 branches and 148 partial branches. Exact independent branch coverage was not supplied. This coverage is not from the final 610-test suite. The targeted runs overlap and must not be added to derive unique test counts.

Final v1.0.0 regression: 610/610 passed in 45.92 s, exit code 0; 40 Matplotlib Qt high-DPI deprecation warnings, no constrained-layout warning. Statement coverage 5,049/5,533 = 91.25%; branch coverage 1,011/1,280 = 78.98%; combined coverage 6,060/6,813 = 88.95% (89% rounded). Coverage scope: config, core, database, services and ui; standalone root scripts are outside the measured scope.

Final JSON also reports 484 missing statements, 269 missing branches, 149 partial branches and zero excluded lines. Dependency check passed; application version verified as 1.0.0. No file named `.env` was found in the original distribution by the supplied recursive name check; this is not a full secret audit.

## Runtime acceptance

Both one-folder builds succeeded on Windows x64. The GUI was launched from a copy outside the repository, with TEMP as working directory and the virtual environment deactivated. A private local `.env` was supplied only to that copy. Evidence: user terminal/build logs, application log, Remote Monitoring screenshot and user confirmation of GUI tests.

| Item | Result | Evidence |
|---|---|---|
| Startup, version 1.0.0, DB connection | PASS | Startup log and writes |
| Dark theme, remote dashboard | PASS | Screenshot |
| Overview, CPU, Memory, Disk, Network, Processes | PASS | User confirmation |
| History query and all six analytics charts | PASS | User confirmation |
| PNG, CSV and XLSX exports | PASS | User confirmation; individual output files not inspected |
| Alerts and Settings | PASS | User confirmation; no new alert event emitted in packaged sessions |
| TCP | PASS | 10 ACKs, two client IDs, zero rejects, both client exits 0 |
| File logging and graceful shutdown | PASS | Both process exit codes 0 and shutdown logs |

### TCP details

The first attempts failed with WinError 10061 when no receiver was listening. After manually starting the server, PowerShell confirmed 127.0.0.1:1400 in Listen state. The two clients ran sequentially, five samples each. The screenshot shows both IDs, 10 accepted, zero rejected and five samples for client-1. The final sample for client-1: CPU 6.7%, RAM 71.3%, disk 65.3%; client-2: CPU 9.8%, RAM 71.6%, disk 65.3%. These are labels on one host, not two authenticated devices. No LAN or MySQL remote-telemetry persistence was tested or provided.

### Database and shutdown

Session 1: 01:00:05.273–01:00:36.194 local, 6/6 successful, last snapshot ID 1449, mean DB write 59.2002 ms. Session 2: 01:02:32.019–01:07:35.922, 61/61 successful, last ID 1510, mean 81.8766 ms. Both had zero failed, dropped, pending, in-flight and retry attempts; writers stopped and exit code 0. Combined 67/67; weighted mean 79.8459 ms. Snapshot ID is not a row count. These were smoke sessions, not a workload benchmark. No new alert events were generated.

## Limits and release gates

- Windows runtime accepted on the development PC, not a clean Windows machine. Full Linux GUI/MySQL not validated; selected Linux core tests only.
- Thirty Matplotlib high-DPI deprecation warnings in Phase 7.4 and 40 in the final suite; no constrained-layout warning in either run. Occasional Qt ICC diagnostic; optional PyQtGraph OpenGL build warning. No blanket warning suppression.
- No long-duration reliability test or new full benchmark; no guaranteed durable RAM queues or universal recovery from ambiguous commits.
- Final full regression completed; remaining gates: inspect staged diff, validate clean release archive (no populated `.env`, logs or dumps), review third-party redistribution notices/requirements, merge and publish the verified tag. Do not imply release or clean-machine validation before evidence exists.
