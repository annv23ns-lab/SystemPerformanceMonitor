
-- ============================================
-- SYSTEM PERFORMANCE MONITOR
-- Database Schema
-- MySQL 8.4 LTS
-- ============================================

CREATE DATABASE IF NOT EXISTS system_performance_monitor
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE system_performance_monitor;

-- ============================================
-- 1. SYSTEMS
-- ============================================

CREATE TABLE IF NOT EXISTS systems (
    system_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    hostname VARCHAR(255) NOT NULL,
    os VARCHAR(100) NOT NULL,
    os_release VARCHAR(100),
    os_version VARCHAR(255),
    architecture VARCHAR(50),
    processor VARCHAR(255),
    created_at TIMESTAMP(3) DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uq_system_hostname (hostname)
) ENGINE=InnoDB;

-- ============================================
-- 2. MONITORING SNAPSHOTS
-- ============================================

CREATE TABLE IF NOT EXISTS monitoring_snapshots (
    snapshot_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    system_id BIGINT UNSIGNED NOT NULL,
    collected_at DATETIME(3) NOT NULL,
    boot_time DATETIME(3),
    uptime_seconds BIGINT UNSIGNED,
    collection_time_ms DOUBLE NOT NULL,

    total_processes INT UNSIGNED,
    collected_processes INT UNSIGNED,
    process_is_ready BOOLEAN NOT NULL DEFAULT FALSE,
    process_updated_at DATETIME(3),
    process_collection_time_ms DOUBLE,
    process_error TEXT,

    module_collection_times JSON,

    CONSTRAINT fk_snapshot_system
        FOREIGN KEY (system_id)
        REFERENCES systems(system_id)
        ON DELETE CASCADE,

    INDEX idx_system_collected_at (system_id, collected_at)
) ENGINE=InnoDB;

-- ============================================
-- 3. CPU METRICS
-- ============================================

CREATE TABLE IF NOT EXISTS cpu_metrics (
    snapshot_id BIGINT UNSIGNED PRIMARY KEY,

    physical_cores INT UNSIGNED,
    logical_cores INT UNSIGNED,

    usage_percent DOUBLE NOT NULL,
    per_core_usage JSON,

    frequency_current_mhz DOUBLE,
    frequency_min_mhz DOUBLE,
    frequency_max_mhz DOUBLE,

    CONSTRAINT fk_cpu_snapshot
        FOREIGN KEY (snapshot_id)
        REFERENCES monitoring_snapshots(snapshot_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- ============================================
-- 4. MEMORY METRICS
-- ============================================

CREATE TABLE IF NOT EXISTS memory_metrics (
    snapshot_id BIGINT UNSIGNED PRIMARY KEY,

    ram_total BIGINT UNSIGNED NOT NULL,
    ram_used BIGINT UNSIGNED NOT NULL,
    ram_available BIGINT UNSIGNED NOT NULL,
    ram_free BIGINT UNSIGNED NOT NULL,
    ram_usage_percent DOUBLE NOT NULL,

    swap_total BIGINT UNSIGNED NOT NULL,
    swap_used BIGINT UNSIGNED NOT NULL,
    swap_free BIGINT UNSIGNED NOT NULL,
    swap_usage_percent DOUBLE NOT NULL,

    CONSTRAINT fk_memory_snapshot
        FOREIGN KEY (snapshot_id)
        REFERENCES monitoring_snapshots(snapshot_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- ============================================
-- 5. DISK METRICS
-- ============================================

CREATE TABLE IF NOT EXISTS disk_metrics (
    disk_metric_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    snapshot_id BIGINT UNSIGNED NOT NULL,

    device VARCHAR(512),
    mountpoint VARCHAR(1024) NOT NULL,
    filesystem VARCHAR(100),

    total_bytes BIGINT UNSIGNED NOT NULL,
    used_bytes BIGINT UNSIGNED NOT NULL,
    free_bytes BIGINT UNSIGNED NOT NULL,
    usage_percent DOUBLE NOT NULL,

    CONSTRAINT fk_disk_snapshot
        FOREIGN KEY (snapshot_id)
        REFERENCES monitoring_snapshots(snapshot_id)
        ON DELETE CASCADE,

    INDEX idx_disk_snapshot (snapshot_id)
) ENGINE=InnoDB;

-- ============================================
-- 6. DISK IO METRICS
-- ============================================

CREATE TABLE IF NOT EXISTS disk_io_metrics (
    snapshot_id BIGINT UNSIGNED PRIMARY KEY,

    read_speed DOUBLE,
    write_speed DOUBLE,

    read_count BIGINT UNSIGNED,
    write_count BIGINT UNSIGNED,

    total_read BIGINT UNSIGNED,
    total_write BIGINT UNSIGNED,

    CONSTRAINT fk_disk_io_snapshot
        FOREIGN KEY (snapshot_id)
        REFERENCES monitoring_snapshots(snapshot_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- ============================================
-- 7. NETWORK METRICS
-- ============================================

CREATE TABLE IF NOT EXISTS network_metrics (
    snapshot_id BIGINT UNSIGNED PRIMARY KEY,

    upload_speed DOUBLE,
    download_speed DOUBLE,

    total_sent BIGINT UNSIGNED,
    total_received BIGINT UNSIGNED,

    packets_sent BIGINT UNSIGNED,
    packets_received BIGINT UNSIGNED,

    CONSTRAINT fk_network_snapshot
        FOREIGN KEY (snapshot_id)
        REFERENCES monitoring_snapshots(snapshot_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- ============================================
-- 8. PROCESS METRICS
-- ============================================

CREATE TABLE IF NOT EXISTS process_metrics (
    process_metric_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    snapshot_id BIGINT UNSIGNED NOT NULL,

    pid INT UNSIGNED NOT NULL,
    name VARCHAR(512) NOT NULL,

    cpu_percent DOUBLE,
    memory_percent DOUBLE,
    memory_rss BIGINT UNSIGNED,

    status VARCHAR(50),
    threads INT UNSIGNED,
    create_time DATETIME(6),

    is_top_cpu BOOLEAN NOT NULL DEFAULT FALSE,
    is_top_memory BOOLEAN NOT NULL DEFAULT FALSE,

    CONSTRAINT fk_process_snapshot
        FOREIGN KEY (snapshot_id)
        REFERENCES monitoring_snapshots(snapshot_id)
        ON DELETE CASCADE,

    INDEX idx_process_snapshot (snapshot_id),
    INDEX idx_process_pid (pid),

    UNIQUE KEY uq_snapshot_pid (snapshot_id, pid)
) ENGINE=InnoDB;

-- Phase 5.5A: additive migration. Select the intended schema before SOURCE.
-- MySQL 8.4; DDL implicitly commits. Do not run inside a data transaction.
CREATE TABLE IF NOT EXISTS alert_events (
    event_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    event_key CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    system_id BIGINT UNSIGNED NOT NULL,
    episode_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    metric ENUM('cpu','ram','swap','disk') NOT NULL,
    resource_key VARCHAR(1024) COLLATE utf8mb4_0900_bin NOT NULL,
    event_type ENUM('activation','severity_change','recovery') NOT NULL,
    severity ENUM('normal','warning','critical') NOT NULL,
    previous_severity ENUM('normal','warning','critical') NOT NULL,
    metric_value DOUBLE NOT NULL,
    threshold DOUBLE NOT NULL,
    created_at DATETIME(6) NOT NULL COMMENT 'UTC observation timestamp',
    observed_span_seconds DOUBLE NOT NULL,
    acknowledged_at DATETIME(6) NULL COMMENT 'UTC acknowledgement timestamp',
    CONSTRAINT fk_alert_system FOREIGN KEY (system_id)
        REFERENCES systems(system_id) ON DELETE CASCADE,
    CONSTRAINT uq_alert_event_key UNIQUE (event_key),
    CONSTRAINT ck_alert_value CHECK (metric_value BETWEEN 0 AND 100),
    CONSTRAINT ck_alert_threshold CHECK (threshold BETWEEN 0 AND 100),
    CONSTRAINT ck_alert_span CHECK (observed_span_seconds >= 0),
    CONSTRAINT ck_alert_transition CHECK (
        (event_type = 'activation' AND previous_severity = 'normal' AND severity IN ('warning','critical')) OR
        (event_type = 'severity_change' AND previous_severity IN ('warning','critical') AND severity IN ('warning','critical') AND previous_severity <> severity) OR
        (event_type = 'recovery' AND previous_severity IN ('warning','critical') AND severity = 'normal')
    ),
    INDEX idx_alert_system_time (system_id, created_at, event_id),
    INDEX idx_alert_system_episode (system_id, episode_id, created_at, event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
