#Requires -Version 7.0
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-ProjectRoot
$cfg = Import-ProjectEnv
$n8nContainer = if ($cfg['N8N_CONTAINER']) { $cfg['N8N_CONTAINER'] } else { 'n8n' }
$net = 'n8n-cicd-notifier_net'

$nets = (Invoke-Docker -Arguments @('inspect', $n8nContainer, '--format', '{{json .NetworkSettings.Networks}}')) -join ''
if ($nets -notmatch [regex]::Escape($net)) {
    Invoke-Docker -Arguments @('network', 'connect', $net, $n8nContainer)
    Write-Output "Connected $n8nContainer to $net"
}

$creds = @(
    @{
        id = 'cicdpgcred000001'
        name = 'CICD Notifier DB (Project 10)'
        type = 'postgres'
        data = @{
            host = 'cicd-postgres'
            port = 5432
            database = if ($cfg['CICD_DB']) { $cfg['CICD_DB'] } else { 'cicdnotifier' }
            user = if ($cfg['CICD_DB_USER']) { $cfg['CICD_DB_USER'] } else { 'cicdadmin' }
            password = $cfg['CICD_DB_PASSWORD']
            ssl = 'disable'
            allowUnauthorizedCerts = $false
            sshTunnel = $false
            maxConnections = 20
        }
    },
    @{
        id = 'cicdsimcred00001'
        name = 'CICD Simulator Key (Project 10)'
        type = 'httpHeaderAuth'
        data = @{ name = 'X-Sim-Key'; value = $cfg['SIM_API_KEY'] }
    }
)

$genDir = Join-Path $root 'workflows/.generated'
New-Item -ItemType Directory -Path $genDir -Force | Out-Null
$credFile = Join-Path $genDir 'credentials.json'
$creds | ConvertTo-Json -Depth 6 | Set-Content -Path $credFile -Encoding UTF8

Invoke-Docker -Arguments @('exec', '-u', 'node', $n8nContainer, 'sh', '-c', 'rm -rf /tmp/cicd-import && mkdir -p /tmp/cicd-import && chmod 700 /tmp/cicd-import')
Invoke-Docker -Arguments @('cp', $credFile, ($n8nContainer + ':/tmp/cicd-import/credentials.json'))
Remove-Item -Path $credFile -Force

$wfFiles = Get-ChildItem -Path (Join-Path $root 'workflows') -Filter '[0-9]*.json' | Sort-Object Name
foreach ($wf in $wfFiles) {
    Invoke-Docker -Arguments @('cp', $wf.FullName, ($n8nContainer + ':/tmp/cicd-import/' + $wf.Name))
}

Invoke-Docker -Arguments @('exec', '-u', 'node', $n8nContainer, 'n8n', 'import:credentials', '--input=/tmp/cicd-import/credentials.json') | Out-Null
foreach ($wf in $wfFiles) {
    Invoke-Docker -Arguments @('exec', '-u', 'node', $n8nContainer, 'n8n', 'import:workflow', ('--input=/tmp/cicd-import/' + $wf.Name)) | Out-Null
}

$publishOrder = @(
    '03-slack-and-issue-dispatcher.json',
    '04-outbox-watchdog.json',
    '05-daily-cicd-digest.json',
    '01-github-actions-webhook.json',
    '02-gitlab-ci-webhook.json',
    '06-demo-cicd-simulator.json'
)
foreach ($name in $publishOrder) {
    $wfObj = Get-Content -Path (Join-Path $root "workflows/$name") -Raw | ConvertFrom-Json
    Invoke-Docker -Arguments @('exec', '-u', 'node', $n8nContainer, 'n8n', 'publish:workflow', "--id=$($wfObj.id)") | Out-Null
}

Invoke-Docker -Arguments @('exec', '-u', 'node', $n8nContainer, 'sh', '-c', 'rm -rf /tmp/cicd-import')

$pairs = @(
    @('mode', $(if ($cfg['NOTIFIER_MODE']) { $cfg['NOTIFIER_MODE'] } else { 'mock' })),
    @('mock_hub_url', 'http://cicd-mock-hub:8100'),
    @('github_webhook_secret', $cfg['GITHUB_WEBHOOK_SECRET']),
    @('gitlab_webhook_token', $cfg['GITLAB_WEBHOOK_TOKEN']),
    @('slack_webhook_url', $cfg['SLACK_WEBHOOK_URL']),
    @('github_token', $cfg['GITHUB_TOKEN']),
    @('gitlab_token', $cfg['GITLAB_TOKEN']),
    @('gitlab_base_url', $(if ($cfg['GITLAB_BASE_URL']) { $cfg['GITLAB_BASE_URL'] } else { 'https://gitlab.com' })),
    @('notify_on_success', $(if ($cfg['NOTIFY_ON_SUCCESS']) { $cfg['NOTIFY_ON_SUCCESS'] } else { 'true' })),
    @('auto_close_on_recovery', $(if ($cfg['AUTO_CLOSE_ON_RECOVERY']) { $cfg['AUTO_CLOSE_ON_RECOVERY'] } else { 'true' })),
    @('outbox_max_tries', $(if ($cfg['OUTBOX_MAX_TRIES']) { $cfg['OUTBOX_MAX_TRIES'] } else { '40' }))
)
$sqlLines = @('BEGIN;')
foreach ($pair in $pairs) {
    $k = ($pair[0] -replace "'", "''")
    $v = (([string]$pair[1]) -replace "'", "''")
    $sqlLines += "INSERT INTO cicd.notifier_config(key,value,updated_at) VALUES ('$k','$v',now()) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_at=now();"
}
$sqlLines += 'COMMIT;'
$dbUser = if ($cfg['CICD_DB_USER']) { $cfg['CICD_DB_USER'] } else { 'cicdadmin' }
$dbName = if ($cfg['CICD_DB']) { $cfg['CICD_DB'] } else { 'cicdnotifier' }
($sqlLines -join [Environment]::NewLine) | Invoke-Docker -Arguments @('exec', '-i', 'cicd-postgres', 'psql', '-v', 'ON_ERROR_STOP=1', '-U', $dbUser, '-d', $dbName) | Out-Null

Invoke-Docker -Arguments @('restart', $n8nContainer) | Out-Null
Write-Output 'Imported and published all 6 CI/CD workflows and synced runtime config.'
