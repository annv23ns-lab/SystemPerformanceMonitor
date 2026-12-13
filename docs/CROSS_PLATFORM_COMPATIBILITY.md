# Cross-platform compatibility (Phase 7.3)

## Scope

Windows 11 is the release target. Linux container tests are a partial portability check, not a Linux desktop release or certification. The production monitoring implementation and database schema remain unchanged by this update.

## Disk availability

The source audit found that `test_disk_partitions` assumed at least one physical partition. In the Linux container, `psutil.disk_partitions(all=False)` returns an empty list. This is a valid observation. Keep `all=False` to avoid including virtual filesystems indiscriminately; do not substitute synthetic capacity or zero usage for missing measurements.

The live disk test continues to check the returned list and fields when present. Deterministic tests exercise Windows-style and Linux-style partition metadata, no physical partitions, an inaccessible mount followed by an accessible mount, unavailable disk I/O counters and a complete monitoring snapshot without physical partitions. Existing GUI and repository tests already cover an empty partition list (`test_disk_empty`, `test_save_empty_disk`).

## Validation

Linux container, Python 3.13.5, pytest 9.0.2: 44/44 selected core and monitoring tests passed (0.18 seconds). `psutil.disk_partitions(all=False)` returned zero entries. One pytest configuration warning (`qt_api`) is due to the absence of pytest-qt in this environment. PySide6 and MySQL Connector are not installed; GUI and database integration were not exercised here. Windows-style paths were simulated, not tested on a second Windows machine.

Run on the target Windows machine:

```powershell
python -X faulthandler -m pytest tests/test_disk_monitor.py tests/test_monitor_service.py -v
$LASTEXITCODE
```

Expected: 18 passed, exit code 0. The six additional test cases raise the expected full-suite count from 598 to 604. Confirm in the final regression suite. No dependency changes or new database migrations are required.
