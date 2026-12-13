"""Opt-in transmission of three aggregate local resource metrics to localhost."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import time

import psutil
from services.telemetry_transport import PORT, submit_sample


def collect_sample(client_id):
    return {'version': 1, 'client_id': client_id,
            'collected_at': datetime.now(timezone.utc).isoformat(),
            'cpu_percent': psutil.cpu_percent(interval=0.2),
            'ram_percent': psutil.virtual_memory().percent,
            'disk_percent': psutil.disk_usage(Path.home().anchor).percent}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client-id', required=True)
    parser.add_argument('--port', type=int, default=PORT)
    parser.add_argument('--count', type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.count <= 60:
        parser.error('count must be between 1 and 60')
    try:
        for i in range(args.count):
            sample = collect_sample(args.client_id)
            reply = submit_sample(sample, args.port)
            print(f"ACK {i+1}/{args.count}: {reply['client_id']} | CPU {sample['cpu_percent']:.1f}% | "
                  f"RAM {sample['ram_percent']:.1f}% | Disk {sample['disk_percent']:.1f}%", flush=True)
            if i + 1 < args.count:
                time.sleep(2)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Client error: {exc}\n')
    except KeyboardInterrupt:
        parser.exit(130, 'Client stopped\n')


if __name__ == '__main__':
    main()
