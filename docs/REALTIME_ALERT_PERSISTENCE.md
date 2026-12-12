# Realtime Alert Persistence (Phase 5.5B)

## Scope

The monitoring QThread evaluates CPU, RAM, swap and disk capacity on each fresh source frame. The existing snapshot writer remains unchanged. `AlertRuntime` adapts snapshots to the independent state machine and submits immutable events to `AlertWriter`, a single background thread. Database registration and all event writes occur outside the GUI and monitoring threads. `AlertWriter` uses the same connection pool and `AlertRepository` transaction contract. One event per transaction; no dependency on the five-second snapshot-write interval.

## Capture identity

`MonitorService.get_snapshot()` includes `alert_source`, with `(UTC ISO 8601 timestamp, monotonic seconds)` for CPU, memory (RAM and swap), and disk partitions. Disk identity uses `DataCache.last_updated`, not the surrounding snapshot timestamp. Cached partitions are ignored by the engine; an empty fresh partition list signals missing observations. Duplicate mountpoints in a single frame are invalid evidence. Swap total zero means unavailable. The metadata is JSON-compatible and is not stored by the existing MonitoringRepository.

## Registration and queue

The alert writer registers the local system using the existing hostname upsert and exposes the returned system ID. Before registration completes, observations are skipped and counted; no synthetic ID is used. Transient acquisition failures during registration retry with 1–5 second backoff until stopped. Other registration errors stop the alert writer for that session. After registration the engine continues to evaluate even if alert persistence temporarily fails. The FIFO queue holds up to 256 pending events plus one in-flight event. Full queues reject new submissions and increment `dropped_events`; the engine state is not rolled back. A successful write may be an idempotent replay, not necessarily a new row.

Only `RetryableConnectionError` (pre-transaction acquisition failure) is retried automatically, with a 90-second retry window per dequeued event and 1–5 second backoff. Execution or uncertain commit errors are reported as failed writes and not replayed automatically. A failed count does not prove an uncertain commit did not occur. The same event key is retained across retries. Pool exhaustion is not separately classified as retryable in this version. Error text may be superseded by a later successful write; cumulative failure counters remain.

Shutdown requests both writer drains with overlapping 15-second grace windows; alert registration retry is interruptible. An active blocking database call is not forcibly canceled. Pending or in-flight events may remain unresolved when the grace period ends. RAM queues are not durable, and active episodes are not restored on restart. This version is not a guarantee of exactly-once delivery or no lost alerts. The connection pool has three connections; concurrency and contention require measurement on the target system.

## Controller integration

New Qt signals: `alert_events_ready` (tuple of immutable AlertEvent), `active_alerts_ready` (tuple of immutable ActiveAlert), `alert_statistics` (dictionary), `alert_error` (string). No dashboard is connected in this step. A monitoring snapshot collection failure does not emit fabricated alert evidence. The worker prints alert statistics at shutdown. A successful run should show `submitted_events = successful_writes + failed_writes + pending_events + in_flight_events`; dropped events are separate from accepted submissions. `skipped_snapshots` counts observations before registration. A normal run can produce zero events if no resource crosses a threshold for the required samples.

## Verification

`python -m pytest tests/test_alert_runtime.py -v` tests registration, retry, no replay of uncertain commit, queue overflow, shutdown, CPU transitions, disk cache, missing swap and capture metadata. `python test_realtime_alerts.py --allow-test-writes` creates a uniquely named synthetic system, exercises the real worker and database with generated observations, verifies committed rows from a separate transaction, verifies replay deduplication, then removes only the synthetic system and its test events. It refuses cleanup if unexpected data exists or the worker is still running. Do not run during production monitoring. A failure may leave the uniquely named synthetic system; retain its name for targeted inspection. AUTO_INCREMENT gaps are expected. The script does not generate physical CPU/RAM load or modify real monitoring data. The GUI smoke test and real MySQL outage/recovery checks are separate validation steps.
