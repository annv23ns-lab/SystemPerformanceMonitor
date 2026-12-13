# System Performance Monitor – v1.0.0 Windows quick start

Keep both complete folders; their `_internal` contents are required. Python and VS Code are not needed on the target computer. MySQL Server is a separate installation. This unsigned Windows x64 build passed runtime acceptance on the development Windows 11 machine. Clean-machine compatibility has not yet been verified.

## Configure MySQL

- Existing v0.6.0 installation: use the existing database and grants; no migration is required. Copy your private `.env` locally next to `SystemPerformanceMonitor.exe`. Never share this file.
- Fresh installation: install MySQL 8.4, use an authorized administrator to execute `SystemPerformanceMonitor/database/schema.sql` once, and create a dedicated local database account with SELECT, INSERT, UPDATE and DELETE permissions on `system_performance_monitor` only. Set its own password. Copy `.env.example` to `.env` beside the executable and enter the connection settings. Do not use a root account for normal monitoring. Do not reset an existing database.
- Explicit DB environment variables take precedence over the file. The program does not search the current working directory for `.env`.

## Run

Open `SystemPerformanceMonitor/SystemPerformanceMonitor.exe` from Explorer. Check Overview and database status. Use History for Analytics and report export. Logs are in `%LOCALAPPDATA%/SystemPerformanceMonitor/logs/spm.log`. Close the app normally so workers can flush pending writes.

## Local TCP demo

Open Network > Open Remote Monitoring... > Start Server. Default port 1400. In PowerShell from this distribution root:

```powershell
.\SPMClient\SPMClient.exe --client-id client-1 --count 10
.\SPMClient\SPMClient.exe --client-id client-2 --count 10
```

Run the commands only after the GUI says Listening on 127.0.0.1:1400. If WinError 10061 appears, check that the receiver is running on the matching port. Use separate terminals if desired. Both IDs represent programs on the same machine. No LAN or internet access is required. Stop Server after the demo; data is in memory only. Do not launch a second server on port 1400.

## Troubleshooting

- MySQL not connected: verify the service is running, the `.env` filename is exact (not `.env.txt`), the schema exists and the dedicated account credentials are correct. Existing environment variables override the file.
- Application does not open: keep `_internal` beside the EXE and consult the local log. Do not launch a second instance to diagnose a running instance.
- History empty: choose a system and a time range containing stored samples.
- Reports: choose a new writable output filename outside the application folder.
- Alert settings apply on restart; do not confuse acknowledging an alert with its recovery.

## Sharing

Share the complete distribution only after release approval and review of third-party redistribution requirements. Use the original clean build, not a configured smoke-test copy. Never ship local logs, database dumps or credentials. The MySQL data and alert settings are not part of this package. Do not bypass organizational security controls if the unsigned executable is blocked; consult the administrator.
