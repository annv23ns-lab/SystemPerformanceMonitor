"""Read-only MySQL integration smoke test for historical trends."""
import argparse
from datetime import datetime, timedelta, timezone

from services.trend_service import TrendService
from test_analytics import utc_naive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--system-id', type=int, default=1)
    parser.add_argument('--start', type=utc_naive)
    parser.add_argument('--end', type=utc_naive)
    parser.add_argument('--bucket-seconds', type=int, default=300)
    parser.add_argument('--max-gap-seconds', type=int, default=15)
    args = parser.parse_args()
    if args.system_id <= 0 or (args.start is None) != (args.end is None):
        parser.error('positive system ID and both start/end (or neither) required')
    end = args.end if args.end is not None else datetime.now(timezone.utc).replace(tzinfo=None)
    start = args.start if args.start is not None else end - timedelta(days=1)
    options = dict(start=start, end=end, bucket_seconds=args.bucket_seconds,
                   max_gap_seconds=args.max_gap_seconds)
    try:
        TrendService.analyze([], **options)
    except ValueError as exc:
        parser.error(str(exc))
    from database.historical_repository import HistoricalRepository
    repository = HistoricalRepository()
    records = {name: getattr(repository, f'get_{name}_history')(args.system_id, start, end)
               for name in ('cpu', 'memory', 'disk', 'network')}
    print('HISTORICAL TREND INTEGRATION (READ ONLY)')
    print(f'System ID: {args.system_id} | UTC: {start} to {end}')
    for key, rows in records.items():
        print(f'{key}: {len(rows)} records')
    results = TrendService.resource_trends(**records, **options)
    for key, trend in results.items():
        print(f'\n{key} [{trend.unit}]')
        print(f'  Valid: {trend.sample_count} | Invalid: {trend.invalid_samples}')
        print(f'  Buckets: {len(trend.buckets)} | Empty: {trend.empty_buckets} | Without valid data: {trend.unavailable_buckets}')
        print(f'  First/last valid UTC: {trend.first_valid_at} / {trend.last_valid_at}')
        change = 'N/A' if trend.mean_change is None else f'{trend.mean_change:+.4f}'
        print(f'  First-to-last valid bucket mean change: {change}')
        print(f'  Internal gaps: {len(trend.gaps)} | Longest: {max((g.seconds for g in trend.gaps), default=0):.3f} s')
        print(f'  High-load runs: {len(trend.high_load_runs)} | Threshold: {trend.threshold}')
        for run in trend.high_load_runs[:5]:
            print(f'    {run.start} to {run.end}: {run.sample_count} samples, observed span {run.observed_seconds:.3f}s, peak {run.peak:.2f}')
        if len(trend.high_load_runs) > 5:
            print('    (first five runs shown)')
    if not all(results[k].sample_count for k in ('cpu', 'memory.ram', 'disk.aggregate')):
        print('Missing required valid observations. Check data and time range.')
        return 2
    print('\nTrend analysis completed. No database writes requested.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
