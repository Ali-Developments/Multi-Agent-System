<#
.SYNOPSIS
    Safely stops local application processes started by scripts/start_all.ps1.
.DESCRIPTION
    Stops only tracked backend, worker, frontend, and voice PIDs recorded in artifacts/runtime-pids.json.
    Preserves PostgreSQL container data and never touches unrelated system processes.
#>
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $Root "artifacts\runtime-pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No tracked runtime PIDs found at $PidFile." -ForegroundColor Yellow
    exit 0
}

$pids = Get-Content $PidFile -Raw | ConvertFrom-Json
foreach ($prop in $pids.PSObject.Properties) {
    $name = $prop.Name
    $procId = [int]$prop.Value
    $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($proc) {
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        Write-Host "Stopped $name (PID $procId)." -ForegroundColor Cyan
    }
}

Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Application processes stopped. PostgreSQL data volume remains preserved." -ForegroundColor Green
