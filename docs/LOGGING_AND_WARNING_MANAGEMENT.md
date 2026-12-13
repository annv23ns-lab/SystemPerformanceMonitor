# Phase 7.2 – Logging and warning management

Base: v0.6.0 (31a9dfb). No database schema or monitoring cadence changes.

## Application logging

The GUI entry point `python -m ui.app` configures the application-owned `spm`
logger. Windows logs are written to `%LOCALAPPDATA%/SystemPerformanceMonitor/logs/spm.log`;
Linux (or Windows without LOCALAPPDATA) uses `~/.spm/logs/spm.log`.
Existing stdout remains enabled if available. An unavailable log directory is
reported on startup, and the application can continue. The rotating UTF-8 log
uses a 2 MiB threshold and three backups (approximately 8 MiB total, subject to
record size). This is single-process logging, not a multiprocess log collector.

Application startup/exit, selected monitoring and history failures, and numeric
writer shutdown summaries are recorded. Raw exception messages, database
credentials, `.env`, process names and telemetry payloads are not deliberately
written to this log. Existing GUI error messages are unchanged. This is not a
complete crash dump or a capture of Qt's native stderr messages.

## Chart lifecycle

When a chart is replaced, its old Canvas is retired before hiding and deferred
Qt deletion. Retired canvases reject new and queued draws; their layout engine
is disabled. The active chart and exported PNG retain constrained layout. A
regression test observes rapid chart switching and checks the layout warning;
a second verifies that a retired Canvas no longer delegates drawing.

## Known warnings

- `AA_UseHighDpiPixmaps`: third-party Matplotlib Qt backend deprecation. Keep
  visible; do not edit site-packages or globally suppress warnings.
- `constrained_layout not applied`: suspected obsolete Canvas draw; candidate
  fix must be verified on Windows with the Qt regression tests and manual GUI.
- `qt.gui.icc`: native Qt color profile warning, outside application log scope.
  Investigate only if appearance is affected.

Linux validation in the authoring environment: 70 non-GUI tests passed
(logging 7, academic analytics 33, academic visualization 30). Pytest reported
one unknown `qt_api` option because pytest-qt/PySide6 are not installed there.
Windows GUI validation remains required. Packaging, resource lookup and
cross-platform partition behavior are separate Phase 7 tasks.
