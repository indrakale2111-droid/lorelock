<#
.SYNOPSIS
    Builds (if needed) and starts the LoreLock Live Detective UI + FastAPI Contradiction Firewall.

.DESCRIPTION
    1. Cleans up any stale/orphaned LoreLock server processes from this workspace.
    2. Rebuilds frontend/dist automatically when missing, stale, or -RebuildFrontend is set.
    3. Launches backend.app.live_server on dual-stack loopback (127.0.0.1 + [::1]) on -Port
       (default 8080, automatically falling back to the next free port if another app owns 8080).
    4. Opens the Live UI in the default browser unless -NoBrowser is specified.
#>
[CmdletBinding()]
param(
    [int]$Port = 8080,
    [switch]$RebuildFrontend,
    [switch]$NoBrowser,
    [switch]$StrictPort
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Python virtual environment not found at '$VenvPython'. Run: python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

# 1. Clean up stale LoreLock uvicorn / live_server processes from previous sessions (best-effort)
try {
    $staleProcs = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue |
        Where-Object {
            $_.CommandLine -and (
                $_.CommandLine -match "backend\.app\.(main:app|live_server)"
            )
        }
    foreach ($proc in $staleProcs) {
        Write-Host "[LoreLock] Stopping stale LoreLock server process PID $($proc.ProcessId)..." -ForegroundColor Yellow
        Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
    }
    if ($staleProcs) {
        Start-Sleep -Milliseconds 350
    }
} catch {
    # Ignore WMI/process permission restrictions inside restricted environments
}

# 2. Ensure compiled React SPA bundle (frontend/dist) is present and up-to-date
$DistIndex = Join-Path $RepoRoot "frontend\dist\index.html"
$NeedsBuild = $RebuildFrontend.IsPresent -or (-not (Test-Path $DistIndex))

if (-not $NeedsBuild) {
    $distTime = (Get-Item $DistIndex).LastWriteTimeUtc
    $latestSrc = Get-ChildItem -Path (Join-Path $RepoRoot "frontend\src"), (Join-Path $RepoRoot "frontend\index.html"), (Join-Path $RepoRoot "frontend\package.json"), (Join-Path $RepoRoot "frontend\vite.config.js") -Recurse -File |
        Sort-Object LastWriteTimeUtc -Descending |
        Select-Object -First 1
    if ($latestSrc -and $latestSrc.LastWriteTimeUtc -gt $distTime) {
        $NeedsBuild = $true
    }
}

if ($NeedsBuild) {
    Write-Host "[LoreLock] Building React Noir Detective UI bundle (frontend/dist)..." -ForegroundColor Cyan
    Push-Location (Join-Path $RepoRoot "frontend")
    try {
        npm run build
        if ($LASTEXITCODE -ne 0) {
            throw "Frontend production build ('npm run build') failed with exit code $LASTEXITCODE."
        }
    } finally {
        Pop-Location
    }
}

# 3. Launch dual-stack Live UI + Contradiction Firewall
$ServerArgs = @("-m", "backend.app.live_server", "--port", "$Port")
if (-not $NoBrowser.IsPresent) {
    $ServerArgs += "--open-browser"
}
if ($StrictPort.IsPresent) {
    $ServerArgs += "--strict-port"
}

& $VenvPython @ServerArgs
exit $LASTEXITCODE
