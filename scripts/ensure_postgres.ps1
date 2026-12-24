# Ensure PostgreSQL is running on port 5433
$PgPort = 5433
$ScriptDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$PgData = Join-Path $ScriptDir "pgdata"
$PgLog = Join-Path $ScriptDir "logs\postgres.log"
$PgCtl = "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe"

# 1. Check if port 5433 is already open
$tcp = New-Object System.Net.Sockets.TcpClient
$alreadyRunning = $false
try {
    $conn = $tcp.BeginConnect("127.0.0.1", $PgPort, $null, $null)
    if ($conn.AsyncWaitHandle.WaitOne(1000, $false)) {
        $tcp.EndConnect($conn)
        $alreadyRunning = $true
    }
} catch {
} finally {
    $tcp.Close()
}

if ($alreadyRunning) {
    Write-Host "PostgreSQL is already running on port $PgPort." -ForegroundColor Green
    exit 0
}

Write-Host "Starting PostgreSQL instance on port $PgPort..." -ForegroundColor Yellow

# 2. Check and clean up stale postmaster.pid
if (Test-Path $PgData) {
    $PidFile = Join-Path $PgData "postmaster.pid"
    if (Test-Path $PidFile) {
        try {
            $OldPid = (Get-Content $PidFile -TotalCount 1).Trim()
            if ($OldPid -and -not (Get-Process -Id ([int]$OldPid) -ErrorAction SilentlyContinue)) {
                Write-Host "Cleaning up stale postmaster.pid (PID $OldPid)..." -ForegroundColor Yellow
                Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
            }
        } catch {}
    }
}

# 3. Start PostgreSQL
if (-not (Test-Path "logs")) {
    New-Item -ItemType Directory -Path "logs" -Force | Out-Null
}

$cmd = "`"$PgCtl`" -D `"$PgData`" -l `"$PgLog`" -o `"-p $PgPort`" start"
try {
    Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = $ScriptDir } | Out-Null
} catch {
    & $PgCtl -D $PgData -l $PgLog -o "-p $PgPort" -w start
}

# 4. Wait for port to become reachable
$connected = $false
$maxRetries = 15
$count = 0

while ($count -lt $maxRetries -and -not $connected) {
    $tcp = New-Object System.Net.Sockets.TcpClient
    try {
        $conn = $tcp.BeginConnect("127.0.0.1", $PgPort, $null, $null)
        if ($conn.AsyncWaitHandle.WaitOne(1000, $false)) {
            $tcp.EndConnect($conn)
            $connected = $true
        }
    } catch {
    } finally {
        $tcp.Close()
    }
    if (-not $connected) {
        Start-Sleep -Milliseconds 500
        $count++
    }
}

if ($connected) {
    Write-Host "PostgreSQL is ready and accepting connections on port $PgPort." -ForegroundColor Green
    exit 0
} else {
    Write-Host "Error: PostgreSQL did not respond on port $PgPort." -ForegroundColor Red
    exit 1
}
