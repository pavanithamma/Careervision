$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$PgBin = "C:\Users\pavan\anaconda3\envs\pg_server\Library\bin"
$PgData = "C:\Users\pavan\careervision_pgdata"

Set-Location $RootDir

# Start PostgreSQL 17 if not already accepting connections on 127.0.0.1:5432
& "$PgBin\pg_isready.exe" -h 127.0.0.1 -p 5432 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Starting PostgreSQL 17..."
    & "$PgBin\pg_ctl.exe" -D $PgData -l "$PgData\postgres.log" -o "-p 5432 -h 127.0.0.1" start
}

Write-Host "Starting CareerVision FastAPI server on http://localhost:8000 ..."
C:\Users\pavan\anaconda3\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
