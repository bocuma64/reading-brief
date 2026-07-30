# Runs the daily ingestion pipeline for today's date.
# Intended to be invoked once per day by Windows Task Scheduler
# (see windows_task_scheduler.md) or run manually.

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

if (Test-Path ".venv\Scripts\python.exe") {
    $Python = ".venv\Scripts\python.exe"
} else {
    $Python = "python"
}

New-Item -ItemType Directory -Force -Path "logs" | Out-Null
& $Python manage.py generate-brief *>> "logs\daily_job.log"
