# System Performance Monitor

![Python](https://img.shields.io/badge/Python-3.14-blue)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-lightgrey)
![Tests](https://img.shields.io/badge/Tests-38%20Passed-brightgreen)
![Coverage](https://img.shields.io/badge/Coverage-83%25-brightgreen)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)

## 1. Project Overview

System Performance Monitor is a Python-based desktop application
designed to monitor, analyze, and visualize computer system
performance in real time.

The application aims to support Windows and Linux operating
systems and provide historical performance analysis through
a MySQL database.

This project is developed for academic and educational purposes.

## 2. Project Objectives

- Monitor computer resources in real time.
- Collect CPU, memory, disk, network, and process information.
- Visualize system performance through an interactive dashboard.
- Store historical performance data in MySQL.
- Detect abnormal resource utilization.
- Generate performance analysis and reports.
- Support cross-platform development.
- Minimize monitoring overhead.

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Psutil | System resource monitoring |
| PySide6 | Desktop graphical user interface |
| PyQtGraph | Realtime data visualization |
| MySQL | Historical data storage |
| MySQL Connector Python | Database connectivity |
| Pandas | Data processing and analysis |
| NumPy | Numerical computation |
| Python-dotenv | Environment configuration |
| Threading | Background monitoring |
| Pytest | Automated testing |
| Pytest-cov | Code coverage analysis |
| Git & GitHub | Source code management |
| Visual Studio Code | Development environment |

## 4. Implemented Features

### CPU Monitoring

- Total CPU utilization.
- Per-core CPU utilization.
- Physical and logical CPU core count.
- CPU frequency information.

### Memory Monitoring

- Total RAM capacity.
- Used and available RAM.
- Memory utilization percentage.
- Swap memory information.

### Disk Monitoring

- Disk partition information.
- Total, used, and free storage capacity.
- Disk utilization percentage.
- Disk read and write speed.

### Network Monitoring

- Network interface information.
- Interface connection status.
- IPv4 and IPv6 information.
- MAC address information.
- Upload and download speed.
- Total network traffic.

### Process Monitoring

- Running process information.
- Process ID and name.
- CPU and memory utilization.
- Process status and thread count.
- Top processes by CPU usage.
- Top processes by memory usage.

### Realtime Monitoring

- Centralized MonitorService.
- Configurable monitoring intervals.
- TTL-based data caching.
- Background process monitoring.
- Multithreading.
- Graceful worker shutdown.
- Snapshot performance measurement.

## 5. System Architecture

```mermaid
flowchart TD
    A[CPU Monitor] --> F[Monitor Service]
    B[Memory Monitor] --> F
    C[Disk Monitor] --> F
    D[Network Monitor] --> F
    E[Process Monitor] --> G[Process Worker]
    G --> F

    H[Data Cache] <--> F
    I[Application Settings] --> F

    F --> J[System Snapshot]

    J -.-> K[Desktop Dashboard]
    J -.-> L[MySQL Database]
    J -.-> M[Analytics Service]
    J -.-> N[Alert Service]

    M -.-> O[Report Service]
```

Solid connections represent implemented components.
Dashed connections represent planned integrations.

## 6. Project Structure

```text
SystemPerformanceMonitor/
│
├── config/
│   ├── __init__.py
│   └── settings.py
│
├── core/
│   ├── __init__.py
│   ├── cache.py
│   ├── cpu_monitor.py
│   ├── memory_monitor.py
│   ├── disk_monitor.py
│   ├── network_monitor.py
│   └── process_monitor.py
│
├── database/
│   ├── __init__.py
│   ├── connection.py
│   ├── repository.py
│   └── schema.sql
│
├── services/
│   ├── __init__.py
│   ├── monitor_service.py
│   ├── process_worker.py
│   ├── analytics_service.py
│   ├── alert_service.py
│   └── report_service.py
│
├── ui/
│   ├── __init__.py
│   ├── main_window.py
│   ├── pages/
│   └── widgets/
│
├── assets/
│   ├── icons/
│   └── styles/
│
├── tests/
│   ├── __init__.py
│   ├── test_cpu_monitor.py
│   ├── test_memory_monitor.py
│   ├── test_disk_monitor.py
│   ├── test_network_monitor.py
│   ├── test_process_monitor.py
│   ├── test_data_cache.py
│   └── test_monitor_service.py
│
├── main.py
├── test_realtime.py
├── pytest.ini
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

The database, analytics, reporting, and UI directories
include components planned for subsequent development phases.
Additional manual test scripts are omitted from this tree.

## 7. Installation

### Prerequisites

- Python 3.14
- Git
- Visual Studio Code (recommended)

MySQL Server will be required for database-related features
in a subsequent development phase.

### Clone Repository

```bash
git clone https://github.com/annv23ns-lab/SystemPerformanceMonitor.git
cd SystemPerformanceMonitor
```

### Create Virtual Environment

```bash
python -m venv .venv
```

### Activate Virtual Environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux:

```bash
source .venv/bin/activate
```

### Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Verify Dependencies

```bash
python -m pip check
```

## 8. Running Realtime Monitoring

Run the current realtime monitoring demonstration:

```bash
python test_realtime.py
```

The program collects and displays system performance
information periodically in the terminal.

The full desktop GUI is currently under development.

## 9. Monitoring Configuration

Application settings are defined in:

`config/settings.py`

| Parameter | Default Value |
|---|---|
| Monitoring interval | 1 second |
| Process monitoring interval | 5 seconds |
| Disk partition cache | 10 seconds |
| Network interface cache | 10 seconds |
| Database interval (planned) | 5 seconds |
| CPU alert threshold | 85% |
| RAM alert threshold | 85% |
| Disk alert threshold | 90% |
| Swap alert threshold | 80% |
| Top process limit | 10 |
| Chart maximum points | 60 |

Alert thresholds are configured for future alert functionality.

## 10. Performance Optimization

The monitoring system implements two optimization techniques:

### Data Caching

Frequently unchanged information is temporarily stored
in memory to reduce repeated system queries.

### Multithreading

Process monitoring runs in a separate background thread,
allowing the main monitoring loop to continue without
waiting for process collection.

## 11. Performance Evaluation

### Test Environment

| Component | Specification |
|---|---|
| Operating System | Windows 11 |
| Architecture | AMD64 |
| Physical CPU Cores | 8 |
| Logical CPU Cores | 16 |
| RAM | 15.71 GiB |

### Benchmark Results

| Metric | Before Optimization | After Optimization |
|---|---:|---:|
| Average snapshot latency | 1343.53 ms | 21.61 ms |
| Minimum snapshot latency | 1230.65 ms | 6.17 ms |
| Maximum snapshot latency | 1512.86 ms | 180.58 ms |
| Target monitoring interval | 3 seconds | 1 second |
| Data caching | No | Yes |
| Multithreading | No | Yes |

### Optimization Results

- Average snapshot latency reduction: 98.39%.
- Snapshot response speed improvement: approximately 62.17 times.
- Realtime monitoring samples: 20.
- Missed deadlines: 0.
- Background worker shutdown: successful.

These results measure snapshot response latency.
They do not represent an equivalent improvement in
the execution speed of the process scanning operation.

## 12. Automated Testing

Run all automated tests:

```bash
python -m pytest
```

Run tests with code coverage:

```bash
python -m pytest --cov=core --cov=services.monitor_service --cov=services.process_worker --cov-report=term-missing --cov-report=html
```

### Testing Results

| Metric | Result |
|---|---:|
| Total Test Cases | 38 |
| Passed | 38 |
| Failed | 0 |
| Pass Rate | 100% |
| Statements | 277 |
| Covered Statements | 231 |
| Missing Statements | 46 |
| Statement Coverage | 83% |

### Coverage by Module

| Module | Coverage |
|---|---:|
| DataCache | 100% |
| CPUMonitor | 100% |
| MemoryMonitor | 100% |
| DiskMonitor | 90% |
| NetworkMonitor | 98% |
| ProcessMonitor | 46% |
| MonitorService | 98% |
| ProcessWorker | 63% |
| Overall Coverage | 83% |

Current automated testing and performance benchmarks
have been verified on Windows 11.

Linux compatibility testing and additional process-related
test coverage remain future tasks.

## 13. Development Roadmap

### Phase 1 — Environment Setup

- [x] Python environment
- [x] Virtual environment
- [x] Required libraries
- [x] Project directory structure
- [x] Git and GitHub setup

### Phase 2 — System Monitoring

- [x] CPU Monitor
- [x] Memory Monitor
- [x] Disk Monitor
- [x] Network Monitor
- [x] Process Monitor
- [x] Monitor Service
- [x] Application Settings
- [x] Data Caching
- [x] Multithreading
- [x] Realtime Monitoring
- [x] Automated Testing
- [x] Code Coverage
- [ ] GitHub Integration and Merge

### Phase 3 — MySQL Database

- [ ] MySQL Server setup
- [ ] Database design
- [ ] Entity Relationship Diagram
- [ ] Database schema
- [ ] Database connection
- [ ] Repository implementation
- [ ] Historical data storage
- [ ] Database testing

### Phase 4 — Desktop GUI

- [ ] Main window
- [ ] Dashboard
- [ ] Realtime charts
- [ ] CPU monitoring page
- [ ] Memory monitoring page
- [ ] Disk monitoring page
- [ ] Network monitoring page
- [ ] Process management page
- [ ] Application settings page

### Phase 5 — Analytics and Alerts

- [ ] Historical performance analysis
- [ ] Resource utilization statistics
- [ ] Threshold-based alerts
- [ ] Performance reports
- [ ] Data export

### Phase 6 — Finalization

- [ ] Cross-platform testing
- [ ] Integration testing
- [ ] GUI testing
- [ ] Performance evaluation
- [ ] Application packaging
- [ ] User documentation
- [ ] Final project report

## 14. Git Workflow

The project uses feature branches to separate development
tasks from the main branch.

```text
main
 ├── feature/system-monitoring
 ├── feature/database-integration
 ├── feature/desktop-gui
 └── feature/analytics-alerts
```

Planned feature branches will be created when their
corresponding development phases begin.

Changes should be reviewed and merged into the main
branch through Pull Requests.

## 15. Project Status

Current version: 0.2.0

Current phase: System Monitoring

Status: In Development

## 16. Repository

GitHub:
https://github.com/annv23ns-lab/SystemPerformanceMonitor

---

System Performance Monitor — Academic Python Desktop Project
## Phase 3 – MySQL Database

**Status: Completed**

Phase 3 introduces persistent storage and historical data retrieval using MySQL Community Server 8.4 LTS.

### Implemented Features

- MySQL database schema with eight relational tables.
- Environment-based database configuration.
- Dedicated database user with restricted privileges.
- Thread-safe MySQL connection pooling.
- Automatic transaction commit and rollback.
- System snapshot persistence.
- CPU, memory, disk, network, and process metrics storage.
- Periodic database writes.
- Background database writer using threading and queue.
- Historical data retrieval.
- Automated unit testing.
- Database performance benchmarking.

### Database Architecture

| Table | Description |
|---|---|
| systems | Monitored system information |
| monitoring_snapshots | System monitoring snapshots |
| cpu_metrics | CPU utilization and frequency |
| memory_metrics | RAM and swap utilization |
| disk_metrics | Disk partition utilization |
| disk_io_metrics | Disk read/write statistics |
| network_metrics | Network traffic statistics |
| process_metrics | Top CPU and memory processes |

### Database Configuration

Create a local `.env` file using `.env.example` as a template.

The application uses a dedicated MySQL account instead of the root account. Sensitive credentials are excluded from Git version control.

### Automated Testing

| Metric | Result |
|---|---:|
| Total test cases | 88 |
| Passed | 88 |
| Failed | 0 |
| Pass rate | 100% |
| Statement coverage | 91% |
| Execution time | 2.11 seconds |

Coverage scope: core, services, config, and database packages.

### Database Performance Benchmark

**Test Environment**

- Operating System: Windows 11
- Python: 3.14.10
- MySQL Server: 8.4.13 LTS
- CPU: 8 physical cores / 16 logical cores
- RAM: 16 GB
- Monitoring interval: 1 second
- Database interval: 5 seconds
- Benchmark duration: 60 seconds per run
- Repetitions: 3 runs per architecture

**Benchmark Results**

| Metric | Synchronous | Asynchronous |
|---|---:|---:|
| Valid runs | 3/3 | 3/3 |
| Monitoring samples | 180 | 180 |
| Successful database writes | 36 | 36 |
| Average collection time | 15.0976 ms | 14.1930 ms |
| Average blocking time | 99.4836 ms | 1.0686 ms |
| Mean maximum blocking time | 210.8559 ms | 2.1574 ms |
| Mean P95 blocking time | 210.8559 ms | 2.1574 ms |
| Average database write time | 99.4816 ms | 45.5044 ms |
| Failed writes | 0 | 0 |
| Dropped snapshots | 0 | 0 |
| Missed deadlines | 0 | 0 |

**Performance Improvement**

- Main thread blocking time reduction: 98.93%.
- Main thread blocking time improvement: approximately 93.10x.
- Successful database write rate: 100%.

The asynchronous architecture separates database operations from the monitoring thread. This significantly reduces monitoring-thread blocking while preserving data persistence reliability under the tested conditions.

Raw benchmark results are available in `benchmarks/database_benchmark_results.csv`.

### Known Limitations

- Long-duration stability testing has not yet been performed.
- Automatic retry and reconnection handling require further testing and improvement.
- Historical queries do not yet support pagination or aggregation.
- Database retention policies have not yet been implemented.
- Repeated process samples may be stored across snapshots.
- Detailed network-interface history is not yet stored.
- Benchmark results are specific to the tested environment.
- P95 values use the nearest-rank method with a small sample size.

### Phase 3 Completion

The database layer is ready for integration with the desktop GUI in Phase 4.