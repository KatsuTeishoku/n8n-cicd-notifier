#Requires -Version 7.0
. (Join-Path $PSScriptRoot 'common.ps1')

$cfg = Import-ProjectEnv
$base = if ($cfg['N8N_WEBHOOK_BASE']) { $cfg['N8N_WEBHOOK_BASE'] } else { 'https://localhost:8443' }
$ghSecret = $cfg['GITHUB_WEBHOOK_SECRET']
$glToken = $cfg['GITLAB_WEBHOOK_TOKEN']
$tag = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()

$ghPayload = @{
    action = 'completed'
    repository = @{ full_name = 'acain/win11-service' }
    workflow_run = @{
        id = $tag
        name = 'CI Pipeline'
        head_branch = 'main'
        head_sha = 'aa11bb22cc334455'
        status = 'completed'
        conclusion = 'failure'
        duration_sec = 52
        html_url = "https://github.com/acain/win11-service/actions/runs/$tag"
        triggering_actor = @{ login = 'jhaycee' }
        failed_job = 'integration-tests'
        error_excerpt = 'TimeoutError: Postgres connection pool exhausted'
    }
} | ConvertTo-Json -Depth 6 -Compress

$sig = 'sha256=' + (Get-HmacSha256Hex -Secret $ghSecret -Payload $ghPayload)
$ghResp = Invoke-RestMethod -Method Post -Uri "$base/webhook/cicd-github" -SkipCertificateCheck -ContentType 'application/json' -Headers @{
    'X-Hub-Signature-256' = $sig
    'X-GitHub-Event' = 'workflow_run'
    'X-GitHub-Delivery' = "pwsh-gh-fail-$tag"
} -Body $ghPayload

$ghRecPayload = @{
    action = 'completed'
    repository = @{ full_name = 'acain/win11-service' }
    workflow_run = @{
        id = ($tag + 1)
        name = 'CI Pipeline'
        head_branch = 'main'
        head_sha = 'dd55ee66ff778899'
        status = 'completed'
        conclusion = 'success'
        duration_sec = 41
        html_url = "https://github.com/acain/win11-service/actions/runs/$($tag + 1)"
        triggering_actor = @{ login = 'jhaycee' }
    }
} | ConvertTo-Json -Depth 6 -Compress

$sigRec = 'sha256=' + (Get-HmacSha256Hex -Secret $ghSecret -Payload $ghRecPayload)
$ghRecResp = Invoke-RestMethod -Method Post -Uri "$base/webhook/cicd-github" -SkipCertificateCheck -ContentType 'application/json' -Headers @{
    'X-Hub-Signature-256' = $sigRec
    'X-GitHub-Event' = 'workflow_run'
    'X-GitHub-Delivery' = "pwsh-gh-rec-$tag"
} -Body $ghRecPayload

$glPayload = @{
    object_kind = 'pipeline'
    project = @{ path_with_namespace = 'acain/win11-worker'; web_url = 'https://gitlab.com/acain/win11-worker' }
    user = @{ username = 'jhaycee' }
    object_attributes = @{ id = ($tag + 2); ref = 'main'; status = 'success'; duration = 37; sha = '1122334455667788' }
    builds = @()
} | ConvertTo-Json -Depth 6 -Compress

$glResp = Invoke-RestMethod -Method Post -Uri "$base/webhook/cicd-gitlab" -SkipCertificateCheck -ContentType 'application/json' -Headers @{
    'X-Gitlab-Token' = $glToken
    'X-Gitlab-Event' = 'Pipeline Hook'
    'X-Gitlab-Event-UUID' = "pwsh-gl-pass-$tag"
} -Body $glPayload

Write-Output "GitHub failure:   ok=$($ghResp.ok) issue_action=$($ghResp.issue_action)"
Write-Output "GitHub recovery:  ok=$($ghRecResp.ok) issue_action=$($ghRecResp.issue_action)"
Write-Output "GitLab success:   ok=$($glResp.ok) issue_action=$($glResp.issue_action)"
