# Scheduling the daily job on Windows

Register a daily task that runs `scripts/daily_job.ps1` at 06:00:

```powershell
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument '-NoProfile -ExecutionPolicy Bypass -File "C:\path\to\reading-brief\scripts\daily_job.ps1"'
$trigger = New-ScheduledTaskTrigger -Daily -At 6:00am
Register-ScheduledTask -TaskName "AcademicReadingBrief-DailyJob" -Action $action -Trigger $trigger
```

Or via `schtasks` from an elevated prompt:

```
schtasks /create /tn "AcademicReadingBrief-DailyJob" /tr "powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\path\to\reading-brief\scripts\daily_job.ps1" /sc daily /st 06:00
```

Check recent runs and output in `logs\daily_job.log` in the project directory.
