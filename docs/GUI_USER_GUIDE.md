# Desktop user guide

## Start

For the packaged Windows build, follow [Quick start](../packaging/QUICK_START.md) and launch the EXE directly. For source development use the following method.


Activate the project virtual environment, ensure the configured MySQL server is running and run `python -m ui.app` from the repository root. See the [README](../README.md) for setup. On Windows, `Get-Service -Name MySQL84` checks the tested service name.

## Navigate

| Page | Usage |
|---|---|
| Overview | View overall resource metrics, system information, charts and persistence status. |
| CPU | View aggregate utilization, frequency, core counts and per-core charts. |
| Memory | View RAM and swap usage, capacity and composition. |
| Disk | Inspect partition utilization and read/write throughput. |
| Network | Inspect interface details and upload/download throughput. |
| Processes | Select All Processes, Top CPU or Top Memory. Search by process name or PID; click column headers to sort. This is a monitoring view, not a process termination tool. |
| History | Select a system and time range, then load historical metrics. |
| Alerts | Live active alerts and session events; committed history and acknowledgement. |
| Settings | Edit and save local alert rules for the next restart. |

## History workflow

Select the monitored system, reload the systems list if necessary, choose Last Hour, Last 24 Hours, Last 7 Days or Custom, and click Load. Custom start must precede end and the range must not exceed seven days. Inputs and charts use local time; stored timestamps use UTC. Empty results indicate no matching records, not necessarily a connection failure. Query errors are displayed in the page.

## Academic analytics

Select History, system and range, then **Open Analytics Dashboard...**. Choose the bucket interval and click **Analyze data**. Select one of six charts; Histogram supports CPU, RAM, Swap or Disk. The table uses sample-weighted statistics; chart gaps mean unavailable data. Use Export PNG with a new filename. See [Analytics Dashboard](ACADEMIC_ANALYTICS_DASHBOARD.md).

## Local TCP monitoring demonstration

Select Network → **Open Remote Monitoring...** → **Start Server**. Use port 1400 by default. Run `python remote_monitor_client.py --client-id client-1 --count 10` in another activated terminal; repeat with client-2. In the Windows distribution use `SPMClient.exe` with the same arguments instead, from its own directory. Start the receiver before running either client. Select a client in the chart selector. Stop Server retains the display; starting again resets the session. Closing the dialog stops its receiver. Do not run the standalone receiver on the same port simultaneously. The demo is restricted to 127.0.0.1 and uses RAM only; IDs seen does not mean connected physical devices. See [Remote Monitoring Dashboard](REMOTE_MONITORING_DASHBOARD.md).

## Reports

On History, select the system and time range, then click **Generate performance report...**. Review the report and use Export CSV or Export Excel with a new filename. Missing data is not zero; historical thresholds are fixed defaults. See [report export](REPORT_EXPORT.md).

## Alerts and settings

Live Alerts shows session-local active state and recent events. Committed History loads bounded database results by time, metric and severity. Select a committed warning/critical event to acknowledge it; this does not resolve the alert. See [Alerts Dashboard](ALERTS_DASHBOARD.md).

Settings validates warning, critical, confirmation and hysteresis values. Save for the next restart; Restore defaults changes the draft until saved. Restart to apply. See [Application Settings](APPLICATION_SETTINGS.md).

## Database persistence

Overview reports successful, failed, pending and dropped snapshots, plus submitted count, last snapshot ID, write times, writer running state, in-flight work, retry attempts, recovered snapshots and last error. Pending counts waiting queue entries; in-flight is separate. A retrying state means a connection acquisition failed and the writer is attempting recovery. Monitoring can continue independently.

When MySQL is unavailable, restore its service and verify the application's status. Do not assume all samples are durable while queued. If the queue fills or retry/shutdown limits expire, data may be lost and counters should reflect it.

## Close

Use the normal window close button. During shutdown the UI may show Stopping and Flushing queue while workers finish. The application then exits and prints database and alert writer summaries in the launching terminal. Avoid force termination unless necessary, as unpersisted RAM queue contents may be lost.

## Troubleshooting

- Dependencies: `python -m pip check`.
- Database: verify server service, host/port and local `.env` settings; never share passwords in logs.
- History: confirm the system and time window; `python test_historical.py` is a separate diagnostic after collecting data.
- GUI tests: `python -m pytest -m gui -v`.
- Benchmark runs: close unnecessary applications and avoid interacting with the test window.
