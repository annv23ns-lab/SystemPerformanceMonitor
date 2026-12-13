"""Local TCP receiver for the Chapter 6 demonstration."""
import argparse
from services.telemetry_transport import HOST, PORT, TelemetryServer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=PORT)
    args = parser.parse_args()
    try:
        with TelemetryServer(args.port) as server:
            print(f'SPM receiver listening on {HOST}:{server.port} (local only)', flush=True)
            def show(sample):
                print(f"{sample['client_id']} | CPU {sample['cpu_percent']:.1f}% | "
                      f"RAM {sample['ram_percent']:.1f}% | Disk {sample['disk_percent']:.1f}% | "
                      f"{sample['collected_at']}", flush=True)
            try:
                server.serve_forever(show)
            except KeyboardInterrupt:
                pass
            result = server.snapshot()
            print(f"Stopped | accepted={result['accepted']} rejected={result['rejected']} "
                  f"clients={len(result['clients'])}")
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Receiver error: {exc}\n')


if __name__ == '__main__':
    main()
