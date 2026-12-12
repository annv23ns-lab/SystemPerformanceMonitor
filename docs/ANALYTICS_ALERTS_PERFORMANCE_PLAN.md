# Analytics & Alerts — Performance Evaluation Plan (Phase 5.11)

**Status:** original proposed protocol; superseded by the user-approved reduced evaluation. See [actual results](ANALYTICS_ALERTS_PERFORMANCE_REPORT.md). Date: 2026-12-12.

## Objective

Measure the additional overhead of Phase 5 analytics, alerts, settings and reporting relative to the optimized Phase 4 implementation. Do not confuse the original unoptimized `gui-baseline` with the optimized Phase 4 reference. Preserve the original CSVs and use distinct output files for Phase 5.

## Reference and reproducibility

See [GUI_PERFORMANCE_REPORT.md](GUI_PERFORMANCE_REPORT.md). The optimized Phase 4 historical reference was measured on Windows 11 / ThinkPad P15 G2 (8 physical / 16 logical cores, 15.71 GiB usable RAM), Python 3.14.10, PySide6 6.12.1, PyQtGraph 0.14.0, MySQL 8.4.13, 5 scenarios x 3 repetitions, 10 s warm-up and 60 s measured per independent GUI session. Monitoring/process/database intervals 1/5/5 s. Fixed History range 2026-12-11 00:00–15:00 UTC, 85 snapshots. Navigation cycles the six realtime pages every 5 s.

Historical reference values (not Phase 5 measurements):

| Metric | Phase 4 optimized |
|---|---:|
| Normalized application CPU (%) | 1.6032 |
| RSS (MiB) | 287.3561 |
| Collection mean (ms) | 13.7991 |
| GUI callback mean (ms) | 2.8438 |
| Mean of run GUI P95 (ms) | 11.2669 |
| Mean of run event-delay P95 (ms) | 5.0223 |
| Database write session mean (ms) | 37.1121 |
| Shutdown mean (ms) | 61.9939 |
| History query mean (ms) | 20.5772 |

Prefer a fresh Phase 4 v0.4.0 reference using a separate Git worktree (never switch away from the dirty Phase 5 branch) and comparable database contents, same environment and script definitions. The historical optimized reference was measured before the release; label any new tag measurement separately. If only historical data is available, label comparisons descriptive and acknowledge different background load and database size. No old results are to be overwritten.

## A. Comparable GUI benchmark

Use the existing `benchmarks/benchmark_gui.py` after checking its actual arguments, metric definitions, output paths and compatibility with the Phase 5 controller and shutdown summaries. The prior command was `python -m benchmarks.benchmark_gui --stage optimized --duration 60 --warmup 10 --repetitions 3`; **do not run that command unchanged**, because it writes the official optimized CSV. Verify a new output path or adapt a separate copy first.

Run Overview, CPU, Processes, History and Navigation, 3 repetitions per scenario, 10 s warm-up + 60 s measurement. Total 15 valid runs per stage, 900 s measured, 150 s warm-up. Keep AC power, display scaling, power mode, foreground/background applications and dependencies comparable. Keep default alert rules active, MySQL running, no concurrent tests or synthetic threshold changes. Record actual app and system background load, current commit/dirty status, fixed history count, and DB row counts before/after. If fresh reference is measured, alternate stages or scenario blocks where practical and record order.

For each run retain CPU normalized by logical cores, process RSS, collection time, GUI callback time, event delay, database write metrics, History query latency, monitoring sample count, interval gaps, navigation count, both writer accounting and shutdown result. Keep raw measurements and invalid runs with reasons; never silently discard slow valid runs. P95 comparisons use the mean of individual run P95s as in Phase 4, not pooled P95. GUI callback is not complete frame presentation latency; session database mean may include warm-up.

Proposed guardrails (not user-approved performance guarantees): relative to a fresh comparable optimized reference where possible, CPU mean increase <=20%, RSS mean increase <=15%, GUI mean and mean-run-P95 increase <=30%, mean-run event-delay P95 increase <=30%, no new interval gaps or failed/dropped writes in the normal workload, complete writer shutdown. Report all scenario-level regressions, absolute deltas and threshold misses even when the overall mean passes. Database/History/shutdown times are measured, with regressions investigated rather than automatically attributed to Phase 5. Relative thresholds on small timings can be noisy; retain absolute changes too. Confirm or revise guardrails before collecting results, not after seeing them.

## B. Phase 5-specific measurements

The original benchmark does not exercise all new pages and actions. Separate workloads:

| Scenario | Proposed repetitions / measure |
|---|---|
| Alerts page idle/live | 3 x 60 s, same warm-up, CPU/RSS, GUI responsiveness and writer accounting |
| Committed history | 3 queries on fixed range containing known test event, latency and returned rows |
| Report generation | 3 calls for fixed 85-snapshot UTC range, elapsed time and result invariants |
| CSV and XLSX export | 3 each from an already generated report, elapsed time, file size and readback correctness; distinguish export-only from query+generation+export |
| Alert processing | Controlled synthetic independent observations, generation and optional commit latency separately; never stress CPU/RAM to force alerts |

Use monotonic elapsed timing for durations; explicitly separate waiting for confirmation samples, engine computation, queue waiting, DB commit and GUI update. Real acknowledgement delay is not engine latency. Avoid modifying real settings, creating duplicate alerts, or leaving test rows. Do not overwrite existing report files. Preserve output outside Git unless sanitized evidence is intentionally added.

## Acceptance and limits

Report actual results and pass/miss for the agreed guardrails; no values are predicted. Require 481 regression tests PASS after any benchmark-related application source change (prefer no application change), no unexplained database integrity failure and clean shutdown. Short runs do not prove long-term leak freedom. Cross-platform and high-load stress results remain separate. Existing database size differs from Phase 4 and SQL reads use separate transactions. The test script must be inspected before execution; this plan does not claim compatibility with undocumented CLI flags or a completed benchmark.
