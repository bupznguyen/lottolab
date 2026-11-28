<#
.SYNOPSIS
Installs Windows Scheduled Task for LottoLab Automated Forward Validation Worker.

.DESCRIPTION
Registers task 'LottoLab-ForwardValidation' to invoke:
  .venv\Scripts\python.exe ops\forward_ops.py --tick
every 10 minutes.

Settings:
- Starts as soon as possible after a missed start.
- Ignores new instances if a prior tick is still running.
- 5 minute execution timeout limit.
- Runs in current user context (no administrator elevation required).
#>

$ErrorActionPreference = "Stop"

$TaskName = "LottoLab-ForwardValidation"
$PythonExe = ".venv\Scripts\python.exe"
$WorkerScript = "ops\forward_ops.py"
$WorkingDir = "."

Write-Host "=== Installing Scheduled Task: $TaskName ===" -ForegroundColor Cyan

if (-not (Test-Path $PythonExe)) {
    Write-Error "Python executable not found at: $PythonExe"
}

if (-not (Test-Path $WorkerScript)) {
    Write-Error "Forward Ops worker script not found at: $WorkerScript"
}

try {
    # Method A: Using PowerShell ScheduledTasks module
    $Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$WorkerScript`" --tick" -WorkingDirectory $WorkingDir
    $Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 10)
    $Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 1)
    
    # Register under current user (no admin privilege needed)
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
    Write-Host "[SUCCESS] Scheduled Task '$TaskName' registered successfully via Register-ScheduledTask." -ForegroundColor Green
} catch {
    Write-Warning "PowerShell ScheduledTask cmdlet failed: $_. Falling back to schtasks.exe..."
    # Method B: Fallback to schtasks.exe
    $TaskCommand = "`"$PythonExe`" `"$WorkerScript`" --tick"
    & schtasks.exe /Create /TN $TaskName /TR $TaskCommand /SC MINUTE /MO 10 /F
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[SUCCESS] Scheduled Task '$TaskName' registered successfully via schtasks.exe." -ForegroundColor Green
    } else {
        Write-Error "Failed to register scheduled task via schtasks.exe"
    }
}

Write-Host ""
Write-Host "Task Details:"
Write-Host "  Name:         $TaskName"
Write-Host "  Program:      $PythonExe"
Write-Host "  Arguments:    $WorkerScript --tick"
Write-Host "  Cadence:      Every 10 minutes"
Write-Host "  Working Dir:  $WorkingDir"
Write-Host ""
Write-Host "To verify status, run:" -ForegroundColor Yellow
Write-Host "  & `"$PythonExe`" `"$WorkerScript`" --status" -ForegroundColor Gray
Write-Host ""
