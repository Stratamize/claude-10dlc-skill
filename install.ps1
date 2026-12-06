# Copy the sms-10dlc skill into the user's Claude Code skills folder.
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'skills\sms-10dlc'
$base = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $env:USERPROFILE '.claude' }
$dest = Join-Path $base 'skills\sms-10dlc'
if (Test-Path -LiteralPath $dest) {
    Write-Output "Updating existing skill at $dest"
    Remove-Item -LiteralPath $dest -Recurse -Force
}
New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
Copy-Item -LiteralPath $src -Destination $dest -Recurse
Write-Output "Installed sms-10dlc to $dest. Restart Claude Code to load it."
