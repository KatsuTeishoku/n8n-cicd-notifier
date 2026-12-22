#Requires -Version 7.0
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-ProjectRoot {
    return (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
}

function Import-ProjectEnv {
    $envPath = Join-Path (Get-ProjectRoot) '.env'
    $map = @{}
    if (Test-Path $envPath) {
        foreach ($line in Get-Content -Path $envPath -Encoding UTF8) {
            $trimmed = $line.Trim()
            if ($trimmed -and -not $trimmed.StartsWith('#') -and $trimmed.Contains('=')) {
                $idx = $trimmed.IndexOf('=')
                $k = $trimmed.Substring(0, $idx).Trim()
                $v = $trimmed.Substring($idx + 1).Trim()
                $map[$k] = $v
            }
        }
    }
    return $map
}

function Invoke-Docker {
    param(
        [Parameter(Mandatory)][string[]]$Arguments
    )
    if ($IsWindows) {
        & docker @Arguments
    } else {
        $null = & docker info 2>$null
        if ($LASTEXITCODE -eq 0) {
            & docker @Arguments
        } else {
            & sudo docker @Arguments
        }
    }
}

function Get-RandomHex {
    param([int]$Bytes = 24)
    $buf = [byte[]]::new($Bytes)
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($buf)
    return ([System.BitConverter]::ToString($buf) -replace '-', '').ToLowerInvariant()
}

function Get-HmacSha256Hex {
    param(
        [Parameter(Mandatory)][string]$Secret,
        [Parameter(Mandatory)][string]$Payload
    )
    $keyBytes = [System.Text.Encoding]::UTF8.GetBytes($Secret)
    $dataBytes = [System.Text.Encoding]::UTF8.GetBytes($Payload)
    $hmac = [System.Security.Cryptography.HMACSHA256]::new($keyBytes)
    try {
        $hash = $hmac.ComputeHash($dataBytes)
        return ([System.BitConverter]::ToString($hash) -replace '-', '').ToLowerInvariant()
    } finally {
        $hmac.Dispose()
    }
}
