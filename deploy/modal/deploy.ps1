# Deploy the Agent lab to Modal.
# Run from the repository root (source/) after `modal setup`.
# Usage: powershell -ExecutionPolicy Bypass -File deploy\modal\deploy.ps1
param(
    [string]$Volume = 'papertrail-lab',
    [string]$Secret = 'papertrail-lab-token',
    [string]$App = 'deploy/modal/agent_lab.py'
)

$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path "$PSScriptRoot\..\..")

if (-not (Get-Command modal -ErrorAction SilentlyContinue)) {
    throw 'modal CLI not found. Run: pip install modal; modal setup'
}

foreach ($path in @('data', 'reports', '.cache/stage17/replica')) {
    if (-not (Test-Path $path)) { throw "missing asset: $path" }
}

Write-Host '1/5 creating volume (idempotent)'
modal volume create $Volume 2>$null | Out-Null

Write-Host '2/5 uploading catalog data, reports and the relocation replica'
modal volume put $Volume data /data
modal volume put $Volume reports /reports
modal volume put $Volume .cache/stage17/replica /replica

Write-Host '3/5 creating the access token'
$token = -join ((48..57) + (97..122) | Get-Random -Count 32 | ForEach-Object { [char]$_ })
modal secret delete --force $Secret 2>$null | Out-Null
modal secret create $Secret "PAPERTRAIL_AGENT_TOKEN=$token" | Out-Null
Set-Content -Path 'deploy/modal/.token.txt' -Value $token -Encoding ascii

Write-Host '4/5 deploying'
modal deploy $App

Write-Host '5/5 done. Open the app URL with ?token= appended:'
Write-Host ("token: " + $token)
Write-Host 'example: https://<workspace>--papertrail-agent-lab-serve.modal.run/?token=<token>'
