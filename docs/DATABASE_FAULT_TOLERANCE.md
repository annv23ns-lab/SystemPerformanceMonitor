# Database fault tolerance — Phase 4

## Persistence architecture

MySQL stores systems, monitoring snapshots, CPU, memory, disk partitions, disk I/O, network and process metrics in eight relational tables. A pooled connection and transaction group parent and child writes. DatabaseWriter accepts copies of snapshots through a bounded RAM queue (20 waiting entries plus separately tracked in-flight work). GUI monitoring continues independently of persistence.

The retry policy is intentionally conservative: connection acquisition errors before a transaction can be retried; ambiguous commit errors and other permanent failures are not automatically replayed. This avoids one obvious duplicate-write path but is not an exactly-once protocol. Retry uses backoff (initial 1 s, maximum 5 s), with a configured 90 s retry window per snapshot and 15 s shutdown grace. Blocking connection operations can extend actual elapsed shutdown; the grace is not a hard application exit guarantee.

## Accounting

Accepted submitted snapshots = successful + failed + pending + in-flight. Dropped snapshots count queue overflow separately. Retry attempts count attempts, not unique snapshots; recovered counts successful previously retried snapshots. A successful commit should not be reclassified merely because cleanup fails.

## Evidence

Before retry optimization an outage session ended with 49 submitted, 38 successful, 11 failed and zero pending/dropped. After optimization, a captured outage showed five submitted, four pending, one in-flight, four retry attempts and zero failed/dropped. Recovery was reported by the operator after restarting MySQL; detailed recovery counters were not retained. FIFO retry recovery is separately covered by automated tests.

Offline shutdown after optimization:

| Counter | At closing | Final |
|---|---:|---:|
| Submitted | 12 | 12 |
| Successful | 7 | 7 |
| Failed | 0 | 5 |
| Pending | 4 | 0 |
| In-flight | 1 | 0 |
| Dropped | 0 | 0 |
| Retry attempts | 4 | 6 |
| Writer running | Yes | No |

The application returned to the terminal. Five snapshots were not persisted; they were accounted for as failures. Elapsed offline shutdown time was not measured. Six new automated retry tests passed, including pre-transaction retry classification, commit error handling, cleanup after confirmed commit, FIFO recovery, permanent errors and shutdown accounting.

After fault tests, SQL reported 716 snapshots and zero missing CPU/memory/disk I/O/network rows or duplicate groups. After the optimized benchmark, SQL reported 926 snapshots, exactly 210 more, and zero duplicate groups. Benchmark sessions had 210 successful writes (including warm-up), zero failed/dropped/pending/in-flight and zero retries. Aggregate counts and timestamp-group checks do not prove exactly-once persistence under every failure mode.

## Limitations

RAM queue is not durable across crashes or forced termination. Long outages can exhaust queue/retry limits. Ambiguous commits may require reconciliation. Detailed network interface history and retention/pagination are not implemented. Future work: durable spool, idempotency identifiers, bounded I/O and measured outage recovery/exit latency.
