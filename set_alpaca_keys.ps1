# Saves your Alpaca keys as Windows user environment variables for the market bot.
# What you paste is hidden and never shown or logged.
$plain = { param($s) [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)).Trim() }
$id  = & $plain (Read-Host "Paste your Alpaca Key ID (the short one, starts with PK), then press Enter" -AsSecureString)
$sec = & $plain (Read-Host "Paste your Alpaca Secret Key (the long one), then press Enter" -AsSecureString)
if (-not $id -or -not $sec) { Write-Host "One of them was empty. Run this again." -ForegroundColor Red; exit 1 }
[Environment]::SetEnvironmentVariable("APCA_API_KEY_ID", $id, "User")
[Environment]::SetEnvironmentVariable("APCA_API_SECRET_KEY", $sec, "User")
Write-Host "Saved. Go back to Claude and say done." -ForegroundColor Green
