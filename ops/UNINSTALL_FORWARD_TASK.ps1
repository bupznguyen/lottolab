<#
.SYNOPSIS
Uninstalls Windows Scheduled Task for LottoLab Automated Forward Validation Worker.
#>

$TaskName = "LottoLab-ForwardValidation"

Write-Host "=== Unregistering Scheduled Task: $TaskName ===" -ForegroundColor Cyan
try {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction Stop
    Write-Host "[SUCCESS] Task '$TaskName' removed successfully." -ForegroundColor Green
} catch {
    & schtasks.exe /Delete /TN $TaskName /F
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[SUCCESS] Task '$TaskName' removed via schtasks.exe." -ForegroundColor Green
    } else {
        Write-Warning "Task '$TaskName' not found or already deleted."
    }
}
