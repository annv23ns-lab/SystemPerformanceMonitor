# Final performance evaluation — Phase 7.5

**Date:** 2026-12-14 (Vietnam local date)
**Branch:** `feature/finalization-packaging`
**Release target:** v1.0.0 (packaged; runtime accepted; release pending)

## Scope and evidence

This is a consolidation of historical measurements, not a new benchmark of v1.0.0. It preserves the earlier experiments and uses the Phase 7.2 runtime log and Phase 7.4 regression results as separate integration evidence. The user previously elected not to repeat the 15-scenario GUI suite. The executable smoke validation is recorded separately below.

Evidence retained in the v0.6.0 source archive:
- [Database benchmark raw CSV](../benchmarks/database_benchmark_results.csv)
- [GUI baseline raw CSV](../benchmarks/gui_baseline_results.csv) and [optimized raw CSV](../benchmarks/gui_optimized_results.csv)
- [Phase 4 GUI performance report](GUI_PERFORMANCE_REPORT.md)
- [Phase 5 reduced performance report](ANALYTICS_ALERTS_PERFORMANCE_REPORT.md)
- [Academic integration report](ACADEMIC_INTEGRATION_REPORT.md)

Additional evidence: user-supplied Phase 7.2 `spm.log` and Phase 7.4 terminal output. These logs are not bundled with this report.

## 1. Database persistence — Phase 3

Three 60-second runs per mode; nominal monitoring period 1 s, persistence period 5 s. All six runs valid, with 60 monitoring samples and 12 successful writes per run, zero failed/dropped/pending snapshots and zero missed deadlines. The following values are arithmetic means recomputed from the committed CSV.

| Metric (ms) | Synchronous | Asynchronous | Reduction |
|---|---:|---:|---:|
| Collection mean | 15.0976 | 14.1930 | 5.99% |
| Blocking mean | 99.4836 | 1.0686 | 98.93% |
| Mean run P95 blocking | 210.8559 | 2.1574 | 98.98% |
| Database write mean | 99.4816 | 45.5044 | 54.26% |

Blocking time refers to the monitoring path, not time until durable storage. The asynchronous database writer still takes time to commit data. P95 values are averages of individual run P95s, not pooled percentiles. The synchronous run-to-run variation was large; the results describe this experiment, not a guaranteed speedup on all hardware.

## 2. GUI optimization — Phase 4

Windows 11, ThinkPad P15 G2, 8 physical / 16 logical CPU cores, 15.71 GiB usable RAM, Python 3.14.10, PySide6 6.12.1, PyQtGraph 0.14.0 and MySQL 8.4.13. Five scenarios (Overview, CPU, Processes, History, Navigation), three repetitions per stage, 60 s measurement plus 10 s warm-up per session. Baseline checkpoint `973b8ae`; optimized working tree before v0.4.0 release.

| Metric | Baseline | Optimized | Reduction |
|---|---:|---:|---:|
| Normalized application CPU (%) | 2.3498 | 1.6032 | 31.77% |
| RSS (MiB) | 299.0055 | 287.3561 | 3.90% |
| Collection (ms) | 14.9633 | 13.7991 | 7.78% |
| GUI callback mean (ms) | 26.4601 | 2.8438 | 89.25% |
| Mean run P95 GUI (ms) | 87.8266 | 11.2669 | 87.17% |
| Mean run P95 event delay (ms) | 18.6927 | 5.0223 | 73.13% |
| Database write mean (ms) | 59.2029 | 37.1121 | 37.31% |
| Shutdown (ms) | 195.3252 | 61.9939 | 68.26% |

Both stages had 15/15 valid runs, 900 monitoring samples and 210 successful database writes including warm-up, with no failed or dropped writes. Interval gaps changed from 2 to 0. The separate process-table refresh target of 50% reduction was not met (17.14% observed). History query mean increased 4.82%; History mean run P95 event delay increased 46.26%. Navigation RSS increased 3.99% and CPU-page RSS increased 0.51%. These regressions remain part of the evidence.

Normalized CPU divides process CPU by logical cores. GUI callback duration is not full frame presentation latency. P95 values are mean run-level P95s. Background load was not fully controlled, and results do not isolate the causal effect of individual optimizations.

## 3. Analytics, alerts and reporting — Phase 5

The original full protocol was reduced to one valid 15-second Overview smoke run with 10-second warm-up and one CLI measurement per report operation. The first aborted run is excluded, as documented in the Phase 5 report. Phase 4 comparison uses three 60-second Overview runs only; it is descriptive, not a controlled equivalent-duration experiment.

| Metric | Phase 4 Overview | Phase 5 Overview | Relative change |
|---|---:|---:|---:|
| Normalized CPU (%) | 1.5922 | 1.2650 | -20.55% |
| RSS (MiB) | 270.9959 | 274.5690 | +1.32% |
| Collection mean (ms) | 14.1654 | 13.0880 | -7.61% |
| GUI callback mean (ms) | 2.8706 | 2.0262 | -29.42% |
| GUI P95 (ms) | 10.9843 | 7.1842 | -34.60% |
| Event delay P95 (ms) | 5.5476 | 5.8704 | +5.82% |
| Database session mean (ms) | 39.9382 | 21.4709 | -46.24% |
| Shutdown (ms) | 78.8019 | 90.5553 | +14.92% |

Five of five snapshots were successfully written across the whole session; no failed/dropped/pending/in-flight writes. No alert event was emitted, so alert persistence latency was not measured.

Report/export CLI measurements on the fixed historical dataset of 85 snapshots:

| Operation | End-to-end elapsed (ms) |
|---|---:|
| Report generation | 335.9748 |
| CSV generation and export | 291.7029 |
| XLSX generation and export | 546.1283 |

Each timing includes Python startup, connection and data querying; single observations cannot be subtracted to estimate export-only latency.

## 4. Academic integration and finalization — Phases 6 and 7

Phase 6 verified 6/6 CLI TCP samples and 20/20 GUI TCP samples with zero rejected samples. These are loopback functional demonstrations, not latency, throughput or LAN scalability benchmarks.

Phase 7.2 runtime log dated 2026-12-14: approximately 61.19 seconds elapsed from startup log to exit log; 12 submitted and 12 successfully written snapshots, zero failed/dropped/pending/in-flight/retries; mean database write 31.9626 ms; writer stopped; application exit code 0. No alert event was submitted, and evaluation errors were zero. This is a normal-use smoke session, not a controlled benchmark or proof of sustained reliability.

Phase 7.4: 604/604 tests passed in 46.10 s under coverage instrumentation, exit code 0, dependency check passed. Statement coverage: 5,017 / 5,515 = 90.97%. Combined statement and branch coverage: 89% as rounded by the terminal report. Independent branch coverage is not derivable exactly from the supplied summary. Thirty known Matplotlib Qt deprecation warnings remain; no layout warning was reported in this run. Coverage excludes the standalone root CLI scripts from its specified package scope. Test runtime is not application runtime.

## 5. Conclusion and remaining limits

The historical evidence supports reduced monitoring-path blocking and GUI callback time in the measured environments. It also documents trade-offs and missed targets rather than treating every metric as improved. Phase 7.5 is completed by consolidation only: no new 15-run benchmark, no new sustained-load experiment, no causal claim for individual changes, no controlled v1.0.0 executable benchmark, and no assertion of LAN or full Linux support.

Phase 7.6 validated the packaged Windows executable, resource/configuration discovery, local monitoring, database connectivity and clean shutdown on the development PC; historical numbers should remain clearly labelled by phase and should not be relabelled as v1.0.0 benchmark results.

## 6. Packaged runtime smoke evidence — Phase 7.6

| Metric | Session 1 | Session 2 | Combined |
|---|---:|---:|---:|
| Startup-to-exit log duration (s) | 30.921 | 303.903 | 334.824 |
| Submitted / successful | 6 / 6 | 61 / 61 | 67 / 67 |
| Mean DB write (ms) | 59.2002 | 81.8766 | 79.8459 |
| Failed / dropped / pending / in-flight | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| Exit code | 0 | 0 | — |

Combined write mean is weighted by successful snapshots. This was normal-use functional testing with different durations and workloads, not a controlled benchmark. No comparative executable CPU/RSS measurement or alert persistence latency was obtained. The two loopback clients were run sequentially, 5 ACKs each, with zero rejected samples. See [acceptance report](FINAL_ACCEPTANCE_REPORT.md).

## 7. Final regression — v1.0.0 candidate

Final v1.0.0 regression: 610/610 passed in 45.92 s, exit code 0; 40 Matplotlib Qt high-DPI deprecation warnings, no constrained-layout warning. Statement coverage 5,049/5,533 = 91.25%; branch coverage 1,011/1,280 = 78.98%; combined coverage 6,060/6,813 = 88.95% (89% rounded). Coverage scope: config, core, database, services and ui; standalone root scripts are outside the measured scope. Test runtime is not an executable performance benchmark. No new benchmark was run.
