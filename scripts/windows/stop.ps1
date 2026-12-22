#Requires -Version 7.0
param([switch]$PurgeVolumes)
. (Join-Path $PSScriptRoot 'common.ps1')

Push-Location (Get-ProjectRoot)
try {
    if ($PurgeVolumes) {
        Invoke-Docker -Arguments @('compose', '--profile', 'standalone', 'down', '-v')
    } else {
        Invoke-Docker -Arguments @('compose', '--profile', 'standalone', 'down')
    }
    Write-Output 'Project 10 containers stopped.'
} finally {
    Pop-Location
}
