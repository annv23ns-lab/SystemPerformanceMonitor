# Phase 6.5 — TCP Socket Communication (local demonstration)

Chapter 6 Part 2, PDF pages 5–8 (Lab 6-1) and 18–20 (Lab 6-7): the server creates an IPv4 TCP socket, binds, listens and accepts connections; the client connects, transmits bytes, receives an acknowledgement and closes. The implementation uses `sendall()` and bounded newline-delimited UTF-8 JSON instead of assuming a single `recv()` contains a complete message. Multiple client labels are supported through sequential short connections, not simultaneous persistent sessions.

## Run from repository root with existing virtual environment

Terminal 1: `python remote_monitor_server.py`

Terminal 2: `python remote_monitor_client.py --client-id client-1 --count 3`

Terminal 3: `python remote_monitor_client.py --client-id client-2 --count 3`

Stop the receiver with Ctrl+C after the clients finish. Expected six accepted samples and two client labels if both clients complete three transmissions. Use the same `--port` on both sides if 1400 is in use. Tests use an OS-assigned port.

## Design and limitations

- Explicit opt-in client execution; local CPU, RAM and disk usage percentages only. Disk means the volume containing the user's home directory, not the weighted aggregate disk metric in historical analytics.
- Receiver and client are restricted to IPv4 loopback 127.0.0.1. No firewall changes, public network exposure, remote control, process lists, credentials, or database writes. Client IDs are demonstration labels, not authenticated identities. A later LAN implementation needs explicit authorization, authenticated encrypted transport, and limited access before exposing metrics to another machine.
- JSON version 1, client ID, timezone-aware sample timestamp and three finite percentages in [0,100]. Maximum 4096 bytes per frame, three-second receive deadline, up to 16 distinct client labels; latest sample per label only. In-memory state is lost on exit.
- ACK means receiver accepted the sample in memory, not durable persistence. Lost ACK can leave an accepted sample; no automatic retry or delivery guarantee. No inference of remote machine identity or clock accuracy. Sequential server may be delayed by a slow client until the deadline.
- No GUI integration or database schema changes in this step. Phase 6.6 can consume the `snapshot()` interface separately. Loopback tests do not establish cross-machine communication.

## Tests

`python -m pytest tests/test_telemetry_transport.py -q`
