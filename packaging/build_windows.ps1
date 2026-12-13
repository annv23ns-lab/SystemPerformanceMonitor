# Run with the project's virtual environment active on Windows.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$dist = Join-Path $root 'dist\phase7'
$work = Join-Path $root 'build\phase7'
$specs = Join-Path $work 'specs'
if (Test-Path -LiteralPath $dist) {
    throw "Build output already exists: $dist. Rename or move it before rebuilding; it may contain your private .env."
}
if ($env:OS -ne 'Windows_NT') { throw 'Run this build on Windows.' }
New-Item -ItemType Directory -Force -Path $specs | Out-Null
Push-Location $root
try {
    python -m PyInstaller --version
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller unavailable in the selected Python environment.' }
    $common = @('--onedir', '--noupx', '--noconfirm', '--paths', $root,
                '--distpath', $dist, '--workpath', $work, '--specpath', $specs)
    $theme = (Join-Path $root 'ui\themes\dark.qss') + ':ui/themes'
    $gui = @('--windowed', '--name', 'SystemPerformanceMonitor',
             '--add-data', $theme,
             '--hidden-import', 'matplotlib.backends.backend_qtagg',
             '--collect-data', 'mysql.connector',
             '--collect-submodules', 'mysql.connector.plugins',
             '--collect-submodules', 'mysql.connector.locales',
             '--exclude-module', 'PyQt5', '--exclude-module', 'PyQt6',
             '--exclude-module', 'PySide2',
             (Join-Path $root 'ui\app.py'))
    python -m PyInstaller @common @gui
    if ($LASTEXITCODE -ne 0) { throw 'GUI build failed.' }
    $client = @('--console', '--name', 'SPMClient', (Join-Path $root 'remote_monitor_client.py'))
    python -m PyInstaller @common @client
    if ($LASTEXITCODE -ne 0) { throw 'Client build failed.' }
    $app = Join-Path $dist 'SystemPerformanceMonitor'
    $clientDir = Join-Path $dist 'SPMClient'
    foreach ($file in @((Join-Path $app 'SystemPerformanceMonitor.exe'),
                        (Join-Path $app '_internal\ui\themes\dark.qss'),
                        (Join-Path $clientDir 'SPMClient.exe'))) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Expected build file missing: $file" }
    }
    New-Item -ItemType Directory -Force -Path (Join-Path $app 'database\migrations') | Out-Null
    Copy-Item -LiteralPath (Join-Path $root '.env.example') -Destination $app
    Copy-Item -LiteralPath (Join-Path $root 'database\schema.sql') -Destination (Join-Path $app 'database')
    Copy-Item -LiteralPath (Join-Path $root 'database\migrations\005_alert_events.sql') -Destination (Join-Path $app 'database\migrations')
    Copy-Item -LiteralPath (Join-Path $root 'packaging\QUICK_START.md') -Destination $dist
    if (Get-ChildItem -LiteralPath $dist -Recurse -Force -File | Where-Object { $_.Name -eq '.env' }) {
        throw 'Unexpected private .env found in build output. Do not distribute this build.'
    }
    Write-Host "Build output: $dist"
    Write-Host 'Build completed. Runtime acceptance is still required.'
} finally {
    Pop-Location
}
