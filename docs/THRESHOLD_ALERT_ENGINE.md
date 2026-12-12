# Threshold Alert Engine — Phase 5.4

Status: standalone engine implemented; live monitoring adapter, database persistence and UI integration are pending. No database migration or new dependencies.

## Contract

`AlertService(system_id, rules=None, max_disk_resources=128)` owns state for one positive numeric system ID. Use a single worker/owner; it is not thread-safe. `evaluate(metric, observations, observed_at=..., monotonic_time=...)` accepts one complete fresh source frame and returns a tuple of immutable events. Scalar keys are `cpu`, `ram`, `swap`; disk keys are mountpoints. `observed_at` must be timezone-aware and is normalized to UTC; `monotonic_time` must be the original source capture time, not polling or DB write time. In particular, repeated disk cache reads must reuse the same capture time or not call evaluate. A fresh empty scalar frame or omitted previously tracked disk indicates missing evidence; swap without capacity must be passed as unavailable (`None`), not zero. Unknown metric/key configuration raises an error. This engine does not derive source timestamps or inspect raw monitoring snapshots. The live adapter must verify producer freshness before integration.

## Defaults and transitions

| Metric | Warning | Critical | Maximum source gap |
|---|---:|---:|---:|
| CPU | 85 | 95 | 3 s |
| RAM | 85 | 95 | 3 s |
| Swap | 80 | 90 | 3 s |
| Disk | 90 | 100 | 30 s |

All rules default to three consecutive valid observations and five percentage points of hysteresis. Values must be finite numbers in [0,100], excluding bool and numeric strings. Threshold equality qualifies for activation/escalation (`>=`); recovery and downgrade use strict `<`. Rules require 0 < warning < critical <= 100, 0 < hysteresis < warning, a finite positive maximum gap and 1–100 confirmation samples. Custom validated rules can be passed at construction; runtime rule changes are deferred.

- Normal: activate Critical if the critical streak qualifies, else Warning if the warning streak qualifies.
- Warning: escalate to Critical on a qualifying critical streak; recover to Normal after three values strictly below warning minus hysteresis.
- Critical: recover directly if the recovery streak qualifies; otherwise downgrade to Warning after three values strictly below critical minus hysteresis.
- Independent streaks preserve qualifying critical samples across Warning activation. Repeated high readings do not generate repeat events.
- Duplicate or out-of-order monotonic frames are ignored per metric. A gap strictly larger than the rule's limit, invalid observations or missing resources reset confirmation streaks. Active states survive missing evidence; no false recovery. `data_available` describes the latest accepted frame, not wall-clock freshness. A future adapter should explicitly report missing frames and expose freshness if the source stops entirely.

## Events and bounded state

An activation starts a random UUID episode. Severity changes and recovery share its episode ID; each event has its own UUID event key. Event fields include system ID, metric, resource key, event type, old/new severity, observed value, threshold used, aware UTC creation time and elapsed monotonic seconds since activation confirmation. Recovery has severity `normal`, with the old severity recorded separately. Elapsed span can include gaps; it is not proof of continuous high load. UUID keys are stable for the returned event object; replaying inputs in another process does not recreate the same keys. A future persistence layer must retain the original event for retries.

`active_alerts()` returns immutable views of active episodes and last valid measurements. There are at most three scalar states and the configured disk state limit. Absent normal disk states are reclaimed; active absent states remain, and additional valid resources are rejected when capacity is full. Counters expose accepted/ignored frames, invalid/missing observations, rejected resources, gap resets and emitted events. No internal event queue is retained; callers must consume returned events. No acknowledgement, durable state, restart reconstruction, DB writer, notification channel or runtime settings are implemented yet.

## Validation

Run `python -m pytest tests/test_alert_service.py -v` and `python test_alerts.py`. The simulation uses synthetic observations with no deliberate hardware load and no MySQL connection. CPU transitions, missing partitions and cached disk frames are checked. Run the full test suite on the target Windows environment. In Phase 5.5/5.6, inspect current monitor source timestamps, repository system-ID lookup and worker ownership before wiring this engine into the live application. The real-time sampling period is not the five-second persistence period; three observations are not a fixed time duration.
