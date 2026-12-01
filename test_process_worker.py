import time

from services.process_worker import ProcessWorker


def main():

    worker = ProcessWorker()

    print("=" * 70)
    print("PROCESS WORKER - MULTITHREADING TEST")
    print("=" * 70)

    worker.start()

    start_time = time.monotonic()

    try:

        for sample in range(16):

            elapsed = time.monotonic() - start_time

            snapshot = worker.get_snapshot()

            data = snapshot["data"]

            if snapshot["error"]:
                print(
                    f"[{elapsed:05.2f}s] "
                    f"ERROR: {snapshot['error']}"
                )

            elif data is None:

                print(
                    f"[{elapsed:05.2f}s] "
                    "Waiting for process data..."
                )

            else:

                print(
                    f"[{elapsed:05.2f}s] "
                    f"Processes: "
                    f"{data['collected_processes']} | "
                    f"Collection: "
                    f"{snapshot['collection_time_ms']} ms"
                )

                print(
                    "          Updated:",
                    snapshot["updated_at"]
                )

            if sample < 15:
                time.sleep(1)

    except KeyboardInterrupt:
        print("\nStopping worker...")

    finally:
        worker.stop()

    print("=" * 70)
    print("Worker running:", worker.is_running())
    print("Process worker test completed!")
    print("=" * 70)


if __name__ == "__main__":
    main()
