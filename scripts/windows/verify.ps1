#Requires -Version 7.0
. (Join-Path $PSScriptRoot 'common.ps1')

$cfg = Import-ProjectEnv
$base = if ($cfg['N8N_WEBHOOK_BASE']) { $cfg['N8N_WEBHOOK_BASE'] } else { 'https://localhost:8443' }
$grafPort = if ($cfg['GRAFANA_HOST_PORT']) { $cfg['GRAFANA_HOST_PORT'] } else { '3002' }
$mockPort = if ($cfg['MOCK_HOST_PORT']) { $cfg['MOCK_HOST_PORT'] } else { '8100' }

$pass = 0
$fail = 0
function Test-Check {
    param([string]$Name, [scriptblock]$Block)
    try {
        $ok = & $Block
        if ($ok) {
            Write-Output "[PASS] $Name"
            $script:pass++
        } else {
            Write-Output "[FAIL] $Name"
            $script:fail++
        }
    } catch {
        Write-Output "[FAIL] $Name ($($_.Exception.Message))"
        $script:fail++
    }
}

Test-Check 'cicd-postgres healthy' {
    ((Invoke-Docker -Arguments @('inspect', 'cicd-postgres', '--format', '{{.State.Health.Status}}')) -join '').Trim() -eq 'healthy'
}
Test-Check 'cicd-mock-hub healthy' {
    (Invoke-RestMethod -Uri "http://127.0.0.1:$mockPort/health").ok -eq $true
}
Test-Check 'cicd-grafana healthy' {
    (Invoke-RestMethod -Uri "http://127.0.0.1:$grafPort/api/health").database -eq 'ok'
}
Test-Check 'Grafana dashboard provisioned' {
    $d = Invoke-RestMethod -Uri "http://127.0.0.1:$grafPort/api/dashboards/uid/n8n-cicd-notifier"
    $d.dashboard.uid -eq 'n8n-cicd-notifier'
}
Test-Check 'GitHub invalid HMAC returns 401' {
    $resp = Invoke-WebRequest -Method Post -Uri "$base/webhook/cicd-github" -SkipCertificateCheck -SkipHttpErrorCheck -ContentType 'application/json' -Headers @{ 'X-Hub-Signature-256' = 'sha256=bad' } -Body '{"action":"completed"}'
    $resp.StatusCode -eq 401
}
Test-Check 'GitLab invalid token returns 401' {
    $resp = Invoke-WebRequest -Method Post -Uri "$base/webhook/cicd-gitlab" -SkipCertificateCheck -SkipHttpErrorCheck -ContentType 'application/json' -Headers @{ 'X-Gitlab-Token' = 'bad' } -Body '{"object_attributes":{"status":"success"}}'
    $resp.StatusCode -eq 401
}
Test-Check 'Demo simulator fires 5 signed events' {
    $r = Invoke-RestMethod -Method Post -Uri "$base/webhook/cicd-simulate" -SkipCertificateCheck -Headers @{ 'X-Sim-Key' = $cfg['SIM_API_KEY'] } -ContentType 'application/json' -Body '{}'
    $r.ok -eq $true -and $r.simulated -eq 5
}

Start-Sleep -Seconds 3

Test-Check 'Mock hub received Slack notifications' {
    $st = Invoke-RestMethod -Uri "http://127.0.0.1:$mockPort/api/state"
    $st.stats.slack_count -ge 5
}
Test-Check 'Mock hub tracked open & auto-closed issues' {
    $st = Invoke-RestMethod -Uri "http://127.0.0.1:$mockPort/api/state"
    $st.stats.issues_total -ge 2 -and $st.stats.issues_closed -ge 1
}
Test-Check 'Daily digest delivered to Slack' {
    $r = Invoke-RestMethod -Method Post -Uri "$base/webhook/cicd-digest" -SkipCertificateCheck -Headers @{ 'X-Sim-Key' = $cfg['SIM_API_KEY'] } -ContentType 'application/json' -Body '{}'
    $r.ok -eq $true
}
Test-Check 'Zero permanently failed outbox rows' {
    $dbUser = if ($cfg['CICD_DB_USER']) { $cfg['CICD_DB_USER'] } else { 'cicdadmin' }
    $dbName = if ($cfg['CICD_DB']) { $cfg['CICD_DB'] } else { 'cicdnotifier' }
    $cnt = ((Invoke-Docker -Arguments @('exec', 'cicd-postgres', 'psql', '-U', $dbUser, '-d', $dbName, '-tAc', "SELECT COUNT(*) FROM cicd.notification_outbox WHERE status='failed';")) -join '').Trim()
    $cnt -eq '0'
}

Write-Output "=== PWSH VERIFY SUMMARY: $pass passed, $fail failed ==="
if ($fail -gt 0) { exit 1 }
