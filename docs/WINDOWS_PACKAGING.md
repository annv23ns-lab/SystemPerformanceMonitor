# Windows packaging (Phase 7.6)

Candidate app version: 1.0.0. The Git release is not published until final acceptance. The build tool is pinned to PyInstaller 6.22.3 in requirements-build.txt. Install it in the existing Windows virtual environment, run pip check, and execute `powershell -NoProfile -File .\packaging\build_windows.ps1` (subject to local script execution policy).

The builder uses two one-folder bundles: windowed SystemPerformanceMonitor and console SPMClient. PyInstaller's standard dependency hooks and explicit MySQL dynamic module/data collection are used; Windows runtime compatibility must be checked, not inferred from the build. The QSS resource is packaged under `_internal/ui/themes`. Mutable `.env` stays outside `_internal`, next to the GUI executable. The build refuses to overwrite the existing dist/phase7 directory and does not copy the real `.env`. Database SQL files and the configuration example are copied separately. Build and dist are ignored by Git.

Validate startup from a different working directory; theme, local resource monitoring, MySQL writes, History, Analytics and PNG, CSV/XLSX report export, alerts/history and settings, TCP with both packaged clients, graceful shutdown, and log file. Check process exit and successful writes with zero pending/dropped/failed for a normal connected run. Do not claim fresh-machine compatibility until tested on a clean Windows installation. Keep logs and `.env` out of the distribution archive. No LAN listening, database migration, or service installation is added.

Known warnings from Matplotlib/Qt remain documented; no warning filters are introduced. Build on Windows rather than cross-compiling from Linux. See QUICK_START.md for target-machine setup.

## Runtime acceptance (2026-12-14)

Both Windows x64 one-folder builds succeeded. GUI folder 225.95 MiB, client folder 19.53 MiB (rounded); GUI EXE 19,378,957 bytes, client EXE 2,239,402 bytes. The optional PyQtGraph OpenGL hook warning did not prevent the 2D GUI acceptance. A separate copy outside the repository was launched with the virtual environment inactive and TEMP as the working directory. The private `.env` was copied to that test copy only. All required GUI functions were accepted by the user, 67/67 snapshots were saved and 10/10 TCP samples acknowledged. Both sessions exited 0. See [final acceptance](FINAL_ACCEPTANCE_REPORT.md). The clean build must be used for distribution, with third-party license/notice obligations reviewed before sharing.
