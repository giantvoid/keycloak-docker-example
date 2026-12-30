# Wrapper around the Keycloak development stack.
# Usage: .\kc.ps1 <command>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Command = "help",

    [Parameter(Position = 1, ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

function Show-Usage {
    @"
Usage: .\kc.ps1 <command>

Commands:
  up        Generate from init.yaml and start the stack
  down      Stop containers (keep the database volume)
  reset     Delete data, regenerate from init.yaml, start again
  reload    Same as reset
  status    Show container status
  logs      Follow logs (optional service name)
  urls      Print Keycloak, docs, and admin URLs
  generate  Validate init.yaml and write generated files
  help      Show this help

Bare Compose also works after a generate step:
  docker compose up -d
"@
}

function Assert-Docker {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "docker is required"
    }
    docker compose version | Out-Null
}

function Sync-Env {
    New-Item -ItemType Directory -Force -Path (Join-Path $Root "generated") | Out-Null
    docker compose build generator
    docker compose run --rm --no-deps generator --init /config/init.yaml --out /out --dotenv /out/stack.env
    Copy-Item -Force (Join-Path $Root "generated\stack.env") (Join-Path $Root ".env")
}

function Wait-Up {
    docker compose up -d --wait --wait-timeout 180
}

function Read-EnvValue([string]$Key, [string]$Fallback) {
    $envFile = Join-Path $Root ".env"
    if (Test-Path $envFile) {
        $line = Get-Content $envFile | Where-Object { $_ -match "^$Key=" } | Select-Object -Last 1
        if ($line) {
            return $line.Substring($Key.Length + 1)
        }
    }
    return $Fallback
}

function Show-Urls {
    $publicUrl = Read-EnvValue "PUBLIC_URL" "http://localhost:8080"
    $docsUrl = Read-EnvValue "DOCS_URL" "http://localhost:8000"
    $adminUser = Read-EnvValue "KC_ADMIN_USER" "admin"
    @"
Docs:           $docsUrl
Keycloak:       $publicUrl
Admin console:  $publicUrl/admin/
Admin user:     $adminUser
Discovery:      $publicUrl/realms/shop/.well-known/openid-configuration
"@
}

switch ($Command) {
    "up" {
        Assert-Docker
        Sync-Env
        Wait-Up
        Show-Urls
    }
    "down" {
        Assert-Docker
        docker compose down
    }
    { $_ -in @("reset", "reload") } {
        Assert-Docker
        docker compose down -v --remove-orphans
        Sync-Env
        Wait-Up
        Show-Urls
    }
    "status" {
        Assert-Docker
        docker compose ps
    }
    "logs" {
        Assert-Docker
        if ($Rest -and $Rest.Count -gt 0) {
            docker compose logs -f @Rest
        } else {
            docker compose logs -f
        }
    }
    "urls" { Show-Urls }
    "generate" {
        Assert-Docker
        Sync-Env
    }
    { $_ -in @("help", "-h", "--help") } { Show-Usage }
    default {
        Write-Error "Unknown command: $Command"
        Show-Usage
        exit 1
    }
}
