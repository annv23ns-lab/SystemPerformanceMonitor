
from dataclasses import dataclass


@dataclass(frozen=True)
class AppSettings:

    # Application
    APP_NAME: str = "System Performance Monitor"
    APP_VERSION: str = "1.0.0"

    # Monitoring intervals (seconds)
    MONITOR_INTERVAL: float = 1.0
    PROCESS_INTERVAL: float = 5.0
    PARTITION_INTERVAL: float = 10.0
    NETWORK_INTERFACE_INTERVAL: float = 10.0
    DATABASE_INTERVAL: float = 5.0

    # Process settings
    TOP_PROCESS_LIMIT: int = 10

    # Alert thresholds
    CPU_THRESHOLD: float = 85.0
    RAM_THRESHOLD: float = 85.0
    DISK_THRESHOLD: float = 90.0
    SWAP_THRESHOLD: float = 80.0

    # Realtime chart
    CHART_MAX_POINTS: int = 60

    # Window settings
    WINDOW_WIDTH: int = 1280
    WINDOW_HEIGHT: int = 800


settings = AppSettings()
