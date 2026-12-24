# Server Launcher for Windows
Param(
    [string]$Port = "8000",
    [string]$HostAddress = "0.0.0.0",
    [string]$Env = "development"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Starting Production-Grade Agentic System ($Env) " -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Cyan

# Set environment variables
$env:APP_ENV = $Env
$env:PORT = $Port
$env:HOST = $HostAddress

# Check virtual environment
$VenvPython = Join-Path $ScriptDir ".venv\Scripts\python.exe"
$VenvUvicorn = Join-Path $ScriptDir ".venv\Scripts\uvicorn.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Error: Virtual environment not found at $VenvPython" -ForegroundColor Red
    Write-Host "Please run setup first." -ForegroundColor Yellow
    exit 1
}

# Ensure PostgreSQL server is running
$EnsurePg = Join-Path $ScriptDir "scripts\ensure_postgres.ps1"
if (Test-Path $EnsurePg) {
    & powershell.exe -ExecutionPolicy Bypass -File $EnsurePg
} else {
    Write-Host "Warning: scripts\ensure_postgres.ps1 not found." -ForegroundColor Yellow
}

# Check if API server is already running on target port or conflicting with another service
$TargetPort = [int]$Port
$ApiTcp = New-Object System.Net.Sockets.TcpClient
$ApiConnect = $ApiTcp.BeginConnect("127.0.0.1", $TargetPort, $null, $null)
$ApiWait = $ApiConnect.AsyncWaitHandle.WaitOne(1000, $false)

if ($ApiWait) {
    $ApiTcp.EndConnect($ApiConnect)
    $ApiTcp.Close()
    
    # Verify whether the service running is actually SupportAI
    $IsSupportAI = $false
    try {
        $Probe = Invoke-WebRequest "http://127.0.0.1:$TargetPort/health" -UseBasicParsing -TimeoutSec 2
        if ($Probe.Content -match '"components"' -and $Probe.Content -notmatch 'genesis-shadow') {
            $IsSupportAI = $true
        }
    } catch {}

    if ($IsSupportAI) {
        Write-Host "`n==========================================================" -ForegroundColor Green
        Write-Host " Server is ALREADY RUNNING and healthy on port $TargetPort!" -ForegroundColor Green
        Write-Host " Open the customer support app: http://127.0.0.1:$TargetPort/" -ForegroundColor Cyan
        Write-Host " API documentation:          http://127.0.0.1:$TargetPort/docs" -ForegroundColor DarkCyan
        Write-Host "==========================================================" -ForegroundColor Green
        exit 0
    } else {
        Write-Host "Port $Port is in use by another application. Using port 8001 for SupportAI..." -ForegroundColor Yellow
        $Port = "8001"
        $env:PORT = "8001"
    }
}

Write-Host "Launching SupportAI on http://127.0.0.1:$Port/" -ForegroundColor Green
Write-Host "API documentation: http://127.0.0.1:$Port/docs" -ForegroundColor DarkCyan
& $VenvPython run.py


