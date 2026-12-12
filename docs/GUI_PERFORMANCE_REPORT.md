# GUI performance report — Phase 4

## Experimental method

Windows 11, ThinkPad P15 G2, 8 physical / 16 logical CPU cores, 15.71 GiB usable RAM, Python 3.14.10, PySide6 6.12.1, PyQtGraph 0.14.0 and MySQL 8.4.13. Baseline checkpoint `973b8ae` (`gui-baseline`); optimized working tree before release. Five scenarios (Overview, CPU, Processes, History, Navigation), three repetitions per stage, 60 s measurement and 10 s warm-up per independent GUI session. Nominal monitoring interval 1 s, process/database interval 5 s. Navigation cycles through six realtime pages every five seconds. History queries a fixed UTC window on 2026-12-11 from 00:00 to 15:00; final SQL verification found 85 snapshots in this window. The same benchmark script is used for both stages.

Raw data: [baseline](../benchmarks/gui_baseline_results.csv), [optimized](../benchmarks/gui_optimized_results.csv). Intermediate experiments are retained separately and excluded from the official comparison.

## Measures

Normalized application CPU divides process CPU percentage by logical core count; RSS is resident memory, not total system memory. GUI update measures the snapshot callback, not complete frame presentation or history query latency. Event delay measures excess over a nominal 100 ms timer interval. Database write mean includes session warm-up. P95 values below are means of per-run P95 values, not pooled percentiles. Each scenario has equal weight; reduction = (baseline - optimized) / baseline x 100. Values are rounded.

## Overall results

| Metric | Baseline | Optimized | Reduction |
|---|---:|---:|---:|
| Normalized CPU (%) | 2.3498 | 1.6032 | 31.77% |
| RSS (MiB) | 299.0055 | 287.3561 | 3.90% |
| Collection (ms) | 14.9633 | 13.7991 | 7.78% |
| GUI update (ms) | 26.4601 | 2.8438 | 89.25% |
| Mean run P95 GUI (ms) | 87.8266 | 11.2669 | 87.17% |
| Mean run P95 event delay (ms) | 18.6927 | 5.0223 | 73.13% |
| Database write (ms) | 59.2029 | 37.1121 | 37.31% |
| Shutdown (ms) | 195.3252 | 61.9939 | 68.26% |

## Scenario comparison

Each cell is baseline -> optimized, mean of three repetitions.

| Scenario | CPU (%) | RSS (MiB) | GUI update (ms) | P95 GUI (ms) | P95 event delay (ms) |
|---|---|---|---|---|---|
| Overview | 2.3878 -> 1.5922 | 303.1547 -> 270.9959 | 22.2281 -> 2.8706 | 77.8140 -> 10.9843 | 10.2606 -> 5.5476 |
| CPU | 2.6575 -> 1.5343 | 297.2366 -> 298.7552 | 47.4606 -> 5.0605 | 143.0226 -> 16.7581 | 57.6459 -> 4.5224 |
| Processes | 2.0987 -> 1.5341 | 282.2253 -> 258.2412 | 16.0408 -> 3.1012 | 62.3424 -> 14.2914 | 4.1338 -> 3.2039 |
| History | 2.0962 -> 1.6028 | 287.6153 -> 271.0174 | 21.6671 -> 0.2066 | 75.7117 -> 0.3251 | 4.4789 -> 6.5510 |
| Navigation | 2.5087 -> 1.7524 | 324.7956 -> 337.7710 | 24.9039 -> 2.9801 | 80.2424 -> 13.9755 | 16.9441 -> 5.2867 |

## Reliability and acceptance

| Metric | Baseline | Optimized |
|---|---:|---:|
| Valid runs | 15/15 | 15/15 |
| Monitoring samples | 900 | 900 |
| Successful writes during measurement | 180 | 180 |
| Successful writes including warm-up | 210 | 210 |
| Failed / dropped writes | 0 / 0 | 0 / 0 |
| Interval gaps | 2 | 0 |
| History queries / errors | 18 / 0 | 18 / 0 |
| Navigation events | 33 | 33 |
| Writers stopped | 15/15 | 15/15 |

Targets: CPU reduction >=20%, GUI average and P95 reduction >=30%, P95 event delay reduction >=20%, CPU dashboard GUI reduction >=30%: all met. Processes CPU reduction >=20%: met (26.90%). Separate process table refresh reduction >=50%: not met (15.7524 to 13.0525 ms, 17.14%). Hidden table updates: zero in Overview, CPU and History; Processes 12 per minute and Navigation 4 per minute after optimization. Regression testing: 186/186 passed. SQL verified the optimized suite increased stored snapshots from 716 to 926, with no duplicate timestamp groups.

## Interpretation and limitations

Active-page rendering, bounded chart history, reused plot curves and Model/View reduce unnecessary work. Observed changes are consistent with these mechanisms, but background load was not fully controlled across stages, so results are not causal estimates for individual optimizations. Database writes became faster under the observed conditions; the retry mechanism itself was not active during the optimized benchmark.

History query mean rose from 19.6313 to 20.5772 ms (+4.82%). History GUI callback reduction does not mean history querying became faster. History run 3 had P95 event delay 15.4703 ms and maximum 581.6221 ms; it remained valid and was retained. History mean P95 event delay rose 46.26%. Navigation RSS rose 3.99%; CPU page RSS rose 0.51%. No memory leak conclusion can be made from short sessions. The baseline also had two interval gaps despite its valid flags. Three repetitions per scenario are descriptive rather than sufficient for strong statistical inference.

For tighter future validation, use the baseline checkpoint and optimized commit in separate worktrees, identical power settings, display scaling, dependencies and comparable database contents; alternate stages and record background load. Do not overwrite the original CSVs. Long-duration and Linux tests remain pending.

## Reproduction

The original optimized command was:

```powershell
python -m benchmarks.benchmark_gui --stage optimized --duration 60 --warmup 10 --repetitions 3
```

The script writes `benchmarks/gui_optimized_results.csv`; preserve the original file and use a new output path for future runs. Verify 15 rows, three per scenario, valid flags, sample counts, database accounting, history data availability and shutdown. Close unnecessary apps, keep MySQL running, use AC power and avoid interaction during measurement.
