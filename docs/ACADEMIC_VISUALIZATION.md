# Academic visualization – Phase 6.3

This module consumes the existing `AcademicAnalysis` from Phase 6.2. It does not query SQL, modify database records, replace PyQtGraph or start a GUI. It uses Matplotlib's object-oriented Figure API with no pyplot or global backend selection. A future Qt page can attach FigureCanvasQTAgg; PNG export uses Agg. Create and render figures on the owning thread; Matplotlib is not assumed thread-safe.

## Charts

| Chart key | Meaning |
|---|---|
| resource_trends | CPU, RAM, swap and aggregate disk bucket means, in percent |
| network_trends | Upload/download bucket means, converted from B/s to MiB/s |
| resource_means | Sample-weighted means, with sample counts; unavailable series shown as N/A |
| histogram | One selected percentage metric, using the NumPy fixed 10-bin distribution |
| boxplot | Four percentage metrics, Tukey whiskers, 1.5 IQR; outlier markers omitted but all valid observations remain in the calculation |
| correlation | Pairwise Pearson coefficients, fixed scale -1 to +1, paired sample count per cell; undefined values masked and labeled N/A |

Time series use UTC bucket start timestamps, with markers and gaps for NaN buckets. No interpolation; a bucket mean is not a raw measurement. Zero is valid. The correlation figure is descriptive, not causal. The source row limit and range restrictions are inherited from Phase 6.2. The figure objects are fresh and owned by the caller.

## Dependencies and usage

Add `-r requirements-visualization.txt` to the root `requirements.txt` exactly once. The included dependency file pins Matplotlib 3.11.2, as installed and imported successfully in the Windows project environment. Transitive dependencies are resolved by pip. NumPy and Pandas are already required by the project.

```powershell
python -m pytest tests/test_academic_visualization.py -v
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$out = "$HOME\SPM_Reports\Phase6_Charts_$stamp"
python visualize_history.py --system-id 1 --start '2026-12-11T00:00:00' --end '2026-12-11T15:00:00' --bucket-seconds 300 --metric cpu --output-dir "$out"
Get-ChildItem "$out" -Filter '*.png'
```

The CLI requires a new output directory. It loads one analysis and creates six separate PNG files (1350 x 810 px by default). Files are opened exclusively and an existing PNG is never overwritten. A failed render removes its own partial output; a failed suite may leave previously completed charts in the new directory. Choose another directory on rerun. `--metric` selects CPU, RAM, swap or disk for the histogram only. The export is not a database backup or a transactionally consistent database snapshot.

The module API is `AcademicVisualizationService.create_figure(result, 'correlation')` and `AcademicVisualizationService.save_png(figure, path, dpi=150)`. Save on the owning thread; prefer a separate figure for background export. DPI must be an integer 72–300. The path must have a PNG suffix, and its parent must already exist. The save method restores the original canvas. No Qt integration is included in this step.

## Validation scope

Tests exercise all six chart types on populated and empty synthetic datasets, missing bucket gaps, network units, missing means, histogram boundary 100, correlation masking and pair counts, source-frame preservation, input validation, PNG signatures, no-overwrite protection, canvas restoration and partial-write cleanup. The full application and live MySQL CLI are to be verified on Windows. No new schema or migration is needed.
