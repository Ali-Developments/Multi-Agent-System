<#
.SYNOPSIS
    Unified one-command startup script for the Agentic AI Virtual Software Workplace Simulator.
.DESCRIPTION
    Safely starts PostgreSQL 17, runs Alembic migrations, starts the FastAPI backend (:8000),
    background workflow worker, Vite frontend (:5173), and optionally the LiveKit Voice worker.
    Detects already-running services to avoid duplicates and never deletes database data.
#>
param(
    [switch]$WithVoice,
    [switch]$SkipMigrate
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$PidFile = Join-Path $Root "artifacts\runtime-pids.json"
New-Item -ItemType Directory -Force -Path (Join-Path $Root "artifacts") | Out-Null

function Test-PortListening {
    param([int]$Port)
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    return $null -ne $conn
}

Write-Host "=== Nile Software Systems - Virtual Workplace Startup ===" -ForegroundColor Green

# 1. Check prerequisites
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Backend virtual environment not found at $VenvPython. Run .\scripts\setup.ps1 first."
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker CLI not found. Install and start Docker Desktop."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "npm not found. Install Node.js 20+."
}
if (-not (Test-Path (Join-Path $Root ".env"))) {
    Copy-Item (Join-Path $Root ".env.example") (Join-Path $Root ".env")
    Write-Warning "Created .env from .env.example. Make sure LLM_API_KEY or GROQ_API_KEY is set."
}

# 2. Start PostgreSQL 17 container and wait for readiness
if (-not (Test-PortListening -Port 55432)) {
    Write-Host "[1/5] Starting PostgreSQL 17 container on 127.0.0.1:55432..." -ForegroundColor Cyan
    docker compose up -d postgres | Out-Null
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        docker compose exec -T postgres pg_isready -U workplace *> $null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw "PostgreSQL did not become ready within 30 seconds." }
} else {
    Write-Host "[1/5] PostgreSQL already listening on 127.0.0.1:55432." -ForegroundColor DarkGray
}

# 3. Apply Alembic migrations safely
if (-not $SkipMigrate) {
    Write-Host "[2/5] Applying Alembic migrations (upgrade head)..." -ForegroundColor Cyan
    & $VenvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw "Alembic migration failed." }
}

$StartedPids = @{}

# 4. Start FastAPI Backend (:8000)
if (-not (Test-PortListening -Port 8000)) {
    Write-Host "[3/5] Starting FastAPI backend on http://127.0.0.1:8000..." -ForegroundColor Cyan
    $proc = Start-Process -FilePath $VenvPython `
        -ArgumentList "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $Root -PassThru -WindowStyle Minimized
    $StartedPids["backend"] = $proc.Id
} else {
    Write-Host "[3/5] FastAPI backend already listening on http://127.0.0.1:8000." -ForegroundColor DarkGray
}

# 5. Start Durable Workflow Worker
$existingWorker = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match "scripts\.worker" }
if (-not $existingWorker) {
    Write-Host "[4/5] Starting background workflow worker (scripts.worker)..." -ForegroundColor Cyan
    $wproc = Start-Process -FilePath $VenvPython `
        -ArgumentList "-m", "scripts.worker" `
        -WorkingDirectory $Root -PassThru -WindowStyle Minimized
    $StartedPids["worker"] = $wproc.Id
} else {
    Write-Host "[4/5] Background workflow worker already running." -ForegroundColor DarkGray
}

# 6. Start Vite Frontend (:5173)
$FrontendDir = Join-Path $Root "frontend"
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "Installing frontend npm dependencies..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    npm ci
    Pop-Location
}
if (-not (Test-PortListening -Port 5173)) {
    Write-Host "[5/5] Starting React/Vite frontend on http://127.0.0.1:5173..." -ForegroundColor Cyan
    $fproc = Start-Process -FilePath "npm.cmd" `
        -ArgumentList "run", "dev" `
        -WorkingDirectory $FrontendDir -PassThru -WindowStyle Minimized
    $StartedPids["frontend"] = $fproc.Id
} else {
    Write-Host "[5/5] Frontend dev server already listening on http://127.0.0.1:5173." -ForegroundColor DarkGray
}

# 7. Optional LiveKit + VoiceTut Worker
if ($WithVoice) {
    $existingVoice = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match "voice\.livekit_worker" }
    if (-not $existingVoice) {
        $VoicePy = $env:TTS_PYTHON_EXE
        if (-not $VoicePy) { $VoicePy = $VenvPython }
        Write-Host "[Voice] Starting LiveKit Voice Worker..." -ForegroundColor Cyan
        $vproc = Start-Process -FilePath $VoicePy `
            -ArgumentList "-m", "voice.livekit_worker", "dev" `
            -WorkingDirectory $Root -PassThru -WindowStyle Minimized
        $StartedPids["voice"] = $vproc.Id
    } else {
        Write-Host "[Voice] LiveKit Voice Worker already running." -ForegroundColor DarkGray
    }
}

if ($StartedPids.Count -gt 0) {
    $StartedPids | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8
}

# 8. Verify health endpoint
Start-Sleep -Seconds 2
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 5
    Write-Host "Backend Health: $($health.status)" -ForegroundColor Green
} catch {
    Write-Warning "Backend is still warming up on http://127.0.0.1:8000/health"
}

Write-Host ""
Write-Host "Frontend URL : http://127.0.0.1:5173" -ForegroundColor Green
Write-Host "Backend API  : http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "Swagger Docs : http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "Stop command : .\scripts\stop_all.ps1" -ForegroundColor DarkGray
