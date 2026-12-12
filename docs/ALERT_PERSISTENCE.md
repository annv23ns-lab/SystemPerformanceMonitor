# Alert persistence — Phase 5.5A

## Scope

Additive MySQL 8.4 migration `database/migrations/005_alert_events.sql` and `database/alert_repository.py`. Apply migration as a database administrator, never with the application account. The migration has no `USE` statement: explicitly select the intended schema. It creates one InnoDB table, with a foreign key to `systems`, unique event key, transition/value constraints and system/time and episode indexes. No snapshot FK is needed. `CREATE TABLE IF NOT EXISTS` is rerunnable but does not repair an incompatible existing table; inspect `SHOW CREATE TABLE` before accepting a migration. MySQL DDL implicitly commits. Back up the original schema and test the migration in a separate schema before applying it to the live database. Do not drop or truncate the eight existing monitoring tables.

After confirming the migration, append the SQL to `database/schema.sql` once so fresh installations also create the table. Keep the migration file for upgrades. Existing application privileges (SELECT, INSERT, UPDATE, DELETE on the application schema) should suffice; verify `SHOW GRANTS` locally, do not grant DDL privileges to the application account.

## Contract

- `AlertEvent` immutable payload: UUID hex keys, system ID, metric and resource identity, transition, current and previous severity, metric value, threshold, UTC timestamp (microseconds), observed span. A recovery has severity `normal`.
- `save_events` accepts up to 256 events atomically; IDs returned in input order. Same event key and identical payload returns existing ID, without resetting acknowledgement. Different payload raises `EventIdentityConflict`, and the transaction rolls back. Stable lock order is used. Never generate a new key on retry.
- `get_events` uses inclusive UTC bounds, optional metric/severity/episode filters, newest-first order, and a maximum of 1000 rows. Naive query datetimes are interpreted as UTC; event datetimes must be aware. Results are bounded, not a complete report or a count of every event.
- `acknowledge` is per warning/critical event, not per episode, and preserves the initial acknowledgement timestamp. It does not resolve an alert. Recovery rows cannot be acknowledged.
- `get_system_id` looks up the existing hostname. `register_system` reuses the existing `MonitoringRepository.save_system` convention and must run off the GUI thread.
- Database I/O is synchronous inside the repository, intended for a worker. It uses the existing `DatabaseConnection.transaction` by default. There is no automatic retry at this layer: errors propagate; a caller can explicitly resubmit unchanged event keys after deciding the retry policy. A commit error can leave the result unknown. No exactly-once guarantee.

## Verification

40 unit tests cover validation, bounded batches, idempotency SQL contract, rollback on conflict and execution failure, acknowledgement, filtered queries and simulated connection/commit failures. Mock tests do not certify real MySQL syntax, durability or outage recovery. The opt-in `test_alert_persistence.py --system-id 1` uses the real application connection and AlertService to generate four synthetic events in a single transaction, verifies queries and duplicate identity, then rolls the transaction back and checks all event keys are absent. Auto-increment gaps may remain. It does not perform a real committed write or real outage test. Do not run against an unapproved database.

## Remaining Phase 5.5B work

Integrate per-source monotonic/UTC metadata, identity resolution, a bounded independent event queue, retry/backoff and shutdown into the existing monitoring worker. Preserve snapshot writer behavior. Test actual committed writes, real outage/recovery, queue overflow and shutdown on a controlled test system. Engine state is currently session-local; persistent events are not a reconstructed active-alert state. Define restart reconciliation before exposing persistent active status; old incomplete episodes are not proof of ongoing alerts. Acknowledgement must never be conflated with recovery. No GUI changes, schema version bump or new dependency in 5.5A.
