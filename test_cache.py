import time
from core.cache import DataCache


def fetch_data():

    print("[SYSTEM] Collecting new data...")

    return {
        "timestamp": time.time()
    }


def main():

    cache = DataCache(ttl=5)

    print("=" * 60)
    print("DATA CACHE TEST")
    print("=" * 60)

    for second in range(11):

        expired = cache.is_expired()

        data = cache.get_or_update(fetch_data)

        source = "NEW DATA" if expired else "CACHE"

        print(
            f"Second {second:02d} | "
            f"Source: {source:<10} | "
            f"Data: {data['timestamp']:.2f}"
        )

        if second < 10:
            time.sleep(1)

    print("=" * 60)
    print("Cache test completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
