"""Generate a read-only performance report; optionally save a new UTF-8 text file."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

from services.report_service import ReportService
from services.trend_service import utc_naive


def parse_time(value):
    try:
        return utc_naive(datetime.fromisoformat(value))
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Expected ISO-8601 datetime') from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--system-id', type=int, default=1)
    parser.add_argument('--start', type=parse_time)
    parser.add_argument('--end', type=parse_time)
    parser.add_argument('--output', type=Path, help='New .txt file (never overwrite)')
    args = parser.parse_args()
    if (args.start is None) != (args.end is None):
        parser.error('Provide both start and end, or neither')
    if args.output is not None and args.output.suffix.lower() != '.txt':
        parser.error('Output must be a .txt file')
    end = args.end if args.end is not None else datetime.now(timezone.utc).replace(tzinfo=None)
    start = args.start if args.start is not None else end - timedelta(days=1)
    try:
        from database.historical_repository import HistoricalRepository
        from database.alert_repository import AlertRepository
        report = ReportService(HistoricalRepository(), AlertRepository()).generate(args.system_id, start, end)
        text = ReportService.render_text(report)
        if args.output is not None:
            with args.output.open('x', encoding='utf-8', newline='\n') as handle:
                handle.write(text)
        print(text, end='')
    except Exception as exc:
        # Do not dump connection settings or credentials into reports/logs.
        print(f'Report failed ({type(exc).__name__}). Check system ID, range, database connectivity and output path.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
