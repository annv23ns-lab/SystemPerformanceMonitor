# Analytics & Alerts — Performance Evaluation Report (Phase 5.11)

**Date:** 2026-12-12  
**Branch:** `feature/analytics-alerts`  
**Release target:** v0.5.0 (measured before version bump)

## Scope and protocol change

The user elected to replace the originally proposed 15-run GUI suite and repeated feature benchmarks with a short Overview smoke measurement and one end-to-end CLI measurement per report operation. This report closes the reduced scope; it does not satisfy the original full protocol in [the performance plan](ANALYTICS_ALERTS_PERFORMANCE_PLAN.md). Phase 4 is a historical reference, not a freshly controlled baseline. The original Phase 4 CSV files were not used as output targets. The first Phase 5 attempt exited before measurement completion (exit code 1, 4/4 snapshot writes). Its cause is unconfirmed and it is excluded from numerical comparison, not treated as a valid measurement.

## Environment and evidence

Windows 11, ThinkPad P15 G2, Python 3.14.10, MySQL84 running, `pip check` clean. Monitoring/process/database intervals 1/5/5 s, partition/interface cache intervals 10 s, default alert rules. Existing GUI benchmark used unchanged, `--single --stage optimized --scenario overview --duration 15 --warmup 10`. The `optimized` stage is a label, not a source checkout. One successful measured run: 15.016 s, 15 CPU and 15 monitoring samples. Results supplied by the user in terminal output; no independent execution or inspection of the raw new CSV. Output outside repository: `phase5_final_smoke_20261212_161239.csv`.

## Observed Overview comparison

Phase 4 values are the mean of three 60-second Overview runs with 10-second warm-up, from the original terminal summary. Phase 5 values are one 15-second run, with the same warm-up. Relative change = (new − reference) / reference × 100. These are descriptive differences, not causal estimates or replicated measurements.

| Metric | Phase 4 Overview | Phase 5 Overview | Relative change |
|---|---:|---:|---:|
| Normalized process CPU (%) | 1.5922 | 1.2650 | -20.55% |
| RSS (MiB) | 270.9959 | 274.5690 | +1.32% |
| Collection mean (ms) | 14.1654 | 13.0880 | -7.61% |
| GUI callback mean (ms) | 2.8706 | 2.0262 | -29.42% |
| GUI P95 (ms) | 10.9843 | 7.1842 | -34.60% |
| Event delay P95 (ms) | 5.5476 | 5.8704 | +5.82% |
| Database session write mean (ms) | 39.9382 | 21.4709 | -46.24% |
| Shutdown (ms) | 78.8019 | 90.5553 | +14.92% |

The five proposed overhead guardrails (CPU +20%, RSS +15%, GUI mean/P95 +30%, event delay P95 +30%) are within bounds for this observed Overview comparison only. They are not verified for other scenarios. Phase 4 P95 figures are means of run-level P95s; Phase 5 P95s are from a single short run, not pooled samples. Peak normalized CPU 5.4375%, peak RSS 274.9258 MiB, collection P95 25.44 ms, max GUI update 7.1842 ms, event delay mean 1.2708 ms, max 51.8671 ms. GUI callbacks do not measure full rendering/presentation latency.

## Persistence and shutdown

- `valid=True`; display errors and snapshot interval gaps both zero.
- Measured database writes: 3; whole session including warm-up: 5 submitted, 5 successful, zero failed/dropped/pending/in-flight/retries, writer stopped, last snapshot ID 1128. Session average 21.4709 ms.
- Alert runtime: 75 accepted, 21 ignored frames, 1 skipped snapshot, zero evaluation errors, zero emitted events, zero active alerts. Writer stopped; zero failed/dropped/pending/in-flight. No event was generated, so this run does not measure alert persistence latency.
- Phase 5.10 separately validated real MySQL outage recovery (11 alert retries and 13 snapshot retries, 1 recovered event and 1 recovered snapshot) and database integrity. See [testing report](ANALYTICS_ALERTS_TESTING_REPORT.md).

## Report and export CLI measurements

Fixed inclusive UTC range 2026-12-11 00:00 to 15:00, system ID 1, previously verified 85 CPU/memory/network records and 170 disk records. One `Measure-Command` invocation per operation; each starts Python, connects to MySQL, creates the report and optionally writes a file. No warm-up or repeated samples; no export-only latency measurement. All exit codes zero.

| Operation | Elapsed (ms) | File size (bytes) |
|---|---:|---:|
| Report generation (stdout discarded) | 335.9748 | N/A |
| CSV generation and export | 291.7029 | 10357 |
| XLSX generation and export | 546.1283 | 10455 |

Files: `benchmark_report_20261212_161337.csv` and `.xlsx`, outside the repository. Different process startups and database/cache conditions can explain why CSV generation was faster than the text preview; these timings cannot be subtracted to obtain export-only cost. File sizes and exit codes were verified by the user, not independently opened during this evaluation.

## Conclusion and limitations

Reduced evaluation completed: one valid Overview run and three successful CLI operations. No failures or dropped submitted data in the valid run. The observed Overview metrics meet the proposed guardrails but the full Phase 4 comparison, active Alerts page, alert engine latency, committed history latency, sustained-load testing and repeated report/export measurements are deferred. Zero observed errors in short runs does not demonstrate long-term reliability or crash durability. The prior 481-test acceptance and coverage evidence remain separate from performance results. No new application source was required for this measurement.
