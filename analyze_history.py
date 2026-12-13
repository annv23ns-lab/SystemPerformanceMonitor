"""Read-only CLI for the academic analytics service (timestamps are UTC)."""
import argparse
from datetime import datetime

from services.academic_analytics import AcademicAnalyticsService


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--system-id', type=int, required=True)
    parser.add_argument('--start', type=datetime.fromisoformat, required=True)
    parser.add_argument('--end', type=datetime.fromisoformat, required=True)
    parser.add_argument('--bucket-seconds', type=int, default=300)
    args = parser.parse_args()
    from database.historical_repository import HistoricalRepository
    try:
        result = AcademicAnalyticsService(HistoricalRepository()).analyze(
            args.system_id, args.start, args.end, bucket_seconds=args.bucket_seconds)
    except ValueError as exc:
        parser.error(str(exc))
    print('ACADEMIC HISTORICAL ANALYSIS (UTC)')
    print('System:', result.system_id, '| Range:', result.start, 'to', result.end)
    print('Source rows:', result.record_counts)
    print('Unique snapshots:', len(result.samples))
    print('Buckets:', len(result.bucket_means), '| Nonempty:', int(result.bucket_counts.gt(0).any(axis=1).sum()))
    def fmt(value):
        return 'N/A' if value is None else f'{value:.4f}'
    for name, stat in result.statistics.items():
        d = result.distributions[name]
        print(f'{name} [{stat.unit}] | valid={stat.sample_count} | missing/invalid={stat.invalid_samples}')
        print('  ' + ' | '.join(f'{f}={fmt(getattr(stat, f))}' for f in
              ('minimum', 'maximum', 'mean', 'median', 'p95', 'standard_deviation')))
        print(f'  Q1={fmt(d.q1)} | Q3={fmt(d.q3)}')
        if d.counts:
            print('  Histogram (10 percentage-point bins):', d.counts)
    print('\nPearson correlation (pairwise complete, N/A if undefined):')
    print(result.correlation.to_string(float_format=lambda v: f'{v:.4f}', na_rep='N/A'))
    print('\nPair counts:')
    print(result.pair_counts.to_string())
    print('\nRead-only analysis complete. No database writes requested.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
