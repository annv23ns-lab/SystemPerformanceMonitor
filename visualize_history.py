"""Generate six PNG charts from historical MySQL records; all timestamps are UTC."""
import argparse
from datetime import datetime
from pathlib import Path

from services.academic_analytics import AcademicAnalyticsService
from services.academic_visualization import AcademicVisualizationService, CHARTS, PERCENT_METRICS


def export_analysis(analysis, output_dir, *, metric='cpu'):
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=False)
    paths = []
    for chart in CHARTS:
        figure = AcademicVisualizationService.create_figure(analysis, chart, metric=metric)
        try:
            filename = f'histogram_{metric}.png' if chart == 'histogram' else f'{chart}.png'
            paths.append(AcademicVisualizationService.save_png(figure, folder / filename))
        finally:
            figure.clear()
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--system-id', type=int, required=True)
    parser.add_argument('--start', type=datetime.fromisoformat, required=True)
    parser.add_argument('--end', type=datetime.fromisoformat, required=True)
    parser.add_argument('--bucket-seconds', type=int, default=300)
    parser.add_argument('--metric', choices=PERCENT_METRICS, default='cpu')
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        parser.error('Output directory already exists; choose a new directory')
    from database.historical_repository import HistoricalRepository
    try:
        result = AcademicAnalyticsService(HistoricalRepository()).analyze(
            args.system_id, args.start, args.end, bucket_seconds=args.bucket_seconds)
        files = export_analysis(result, args.output_dir, metric=args.metric)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print('MATPLOTLIB HISTORICAL VISUALIZATION (UTC)')
    print('Source rows:', result.record_counts)
    print('Unique snapshots:', len(result.samples))
    for path in files:
        print(f'{path.name}: {path.stat().st_size} bytes')
    print(f'Exported {len(files)} PNG files to {args.output_dir}')
    print('Read-only analysis complete. No database writes requested.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
