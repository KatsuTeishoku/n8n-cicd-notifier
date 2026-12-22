#Requires -Version 7.0
. (Join-Path $PSScriptRoot 'common.ps1')

$cfg = Import-ProjectEnv
$grafPort = if ($cfg['GRAFANA_HOST_PORT']) { $cfg['GRAFANA_HOST_PORT'] } else { '3002' }
$mockPort = if ($cfg['MOCK_HOST_PORT']) { $cfg['MOCK_HOST_PORT'] } else { '8100' }

$urls = @(
    "http://127.0.0.1:$grafPort/d/n8n-cicd-notifier",
    "http://127.0.0.1:$mockPort/"
)
foreach ($u in $urls) {
    Write-Output "Opening $u"
    if ($IsWindows) {
        Start-Process $u
    }
}
