# Runs the market bot forever and restarts it if it ever crashes.
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"
Set-Location $PSScriptRoot
# Make sure Tailscale is connected so the website is reachable away from home.
$ipn = "C:\Program Files\Tailscale\tailscale-ipn.exe"
if ((Test-Path $ipn) -and -not (Get-Process tailscale-ipn -ErrorAction SilentlyContinue)) {
    Start-Process $ipn
    Start-Sleep -Seconds 15
}
while ($true) {
    python "$PSScriptRoot\bot.py" run
    "$(Get-Date -Format s) bot exited with code $LASTEXITCODE, restarting in 30s" |
        Out-File -Append -Encoding utf8 "$PSScriptRoot\logs\errors.log"
    Start-Sleep -Seconds 30
}
