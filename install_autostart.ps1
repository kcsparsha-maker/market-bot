# Registers a Windows scheduled task so the bot starts every time you log in
# and keeps running in its own window. Remove it with:
#   Unregister-ScheduledTask -TaskName "MarketLevelsBot" -Confirm:$false
$script = Join-Path $PSScriptRoot "run_bot.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "MarketLevelsBot" -Action $action -Trigger $trigger `
    -Settings $settings -Description "Market levels bot (24/7)" -Force | Out-Null
Write-Host "Installed. The bot will start at every login. Start it now with:"
Write-Host "  Start-ScheduledTask -TaskName MarketLevelsBot"
