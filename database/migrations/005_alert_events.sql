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
