#Requires -Version 7.0
param([switch]$Standalone)
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-ProjectRoot
Push-Location $root
try {
    if (-not (Test-Path (Join-Path $root '.env'))) {
        & (Join-Path $PSScriptRoot 'setup.ps1') -Standalone:$Standalone
    }
    if ($Standalone) {
        Invoke-Docker -Arguments @('compose', '--profile', 'standalone', 'up', '-d', '--wait')
    } else {
        Invoke-Docker -Arguments @('compose', 'up', '-d', '--wait')
    }
    Write-Output 'Project 10 containers are running and healthy.'
} finally {
    Pop-Location
}
