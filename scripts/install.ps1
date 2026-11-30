[CmdletBinding()]
param(
    [switch]$OpenCode,
    [switch]$Claude,
    [switch]$All,
    [switch]$Uninstall,
    [string]$AntigravityRoot = (Join-Path $HOME ".gemini\config\skills"),
    [string]$OpenCodeRoot = $(if ($env:XDG_CONFIG_HOME) { Join-Path $env:XDG_CONFIG_HOME "opencode\skills" } else { Join-Path $HOME ".config\opencode\skills" }),
    [string]$ClaudeRoot = (Join-Path $HOME ".claude\skills")
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$SkillName = "prompt-cowboy"
$SkillSrc = Join-Path (Join-Path $RepoRoot "skills") $SkillName
$CatalogSrc = Join-Path (Join-Path $RepoRoot "data") "catalog.json"
$CliSrc = Join-Path (Join-Path $RepoRoot "scripts") "cowboy.py"

if (-not (Test-Path -LiteralPath (Join-Path $SkillSrc "SKILL.md"))) {
    throw "Missing SKILL.md at $SkillSrc"
}

function Invoke-PruneBackups([string]$BackupDir, [string]$Prefix, [int]$Keep = 2) {
    if (-not (Test-Path -LiteralPath $BackupDir)) { return }
    $dirs = @(Get-ChildItem -LiteralPath $BackupDir -Directory | Where-Object { $_.Name -like ($Prefix + "*") } | Sort-Object Name -Descending)
    for ($i = $Keep; $i -lt $dirs.Count; $i++) {
        Remove-Item -LiteralPath $dirs[$i].FullName -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Backup-And-Remove([string]$Dst, [string]$SkillsBase) {
    if (-not (Test-Path -LiteralPath $Dst)) { return }
    $backupRoot = Join-Path $SkillsBase ".backups"
    New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
    $bak = Join-Path $backupRoot ($SkillName + "_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
    Copy-Item -LiteralPath $Dst -Destination $bak -Recurse -Force
    Write-Host "[prompt-cowboy] Backed up existing install to: $bak"
    Invoke-PruneBackups -BackupDir $backupRoot -Prefix ($SkillName + "_") -Keep 2
    Remove-Item -LiteralPath $Dst -Recurse -Force
}

function Install-Target([string]$SkillsBase, [string]$Label) {
    $dst = Join-Path $SkillsBase $SkillName
    New-Item -ItemType Directory -Path $SkillsBase -Force | Out-Null
    Backup-And-Remove -Dst $dst -SkillsBase $SkillsBase

    Copy-Item -LiteralPath $SkillSrc -Destination $dst -Recurse -Force

    # Bundle data/catalog.json and scripts/cowboy.py so installed skill is 100% standalone
    $dstData = Join-Path $dst "data"
    $dstScripts = Join-Path $dst "scripts"
    New-Item -ItemType Directory -Path $dstData -Force | Out-Null
    New-Item -ItemType Directory -Path $dstScripts -Force | Out-Null
    if (Test-Path -LiteralPath $CatalogSrc) {
        Copy-Item -LiteralPath $CatalogSrc -Destination (Join-Path $dstData "catalog.json") -Force
    }
    if (Test-Path -LiteralPath $CliSrc) {
        Copy-Item -LiteralPath $CliSrc -Destination (Join-Path $dstScripts "cowboy.py") -Force
    }
    Write-Host "[prompt-cowboy] Installed ($Label) -> $dst"
}

function Uninstall-Target([string]$SkillsBase, [string]$Label) {
    $dst = Join-Path $SkillsBase $SkillName
    if (Test-Path -LiteralPath $dst) {
        Backup-And-Remove -Dst $dst -SkillsBase $SkillsBase
        Write-Host "[prompt-cowboy] Uninstalled ($Label) from $dst"
    } else {
        Write-Host "[prompt-cowboy] Not found ($Label): $dst"
    }
}

$targets = @()
if ($All) {
    $targets += @{ Base = $AntigravityRoot; Label = "Antigravity" }
    $targets += @{ Base = $OpenCodeRoot; Label = "OpenCode" }
    $targets += @{ Base = $ClaudeRoot; Label = "Claude Code" }
} else {
    if (-not $OpenCode -and -not $Claude) {
        $targets += @{ Base = $AntigravityRoot; Label = "Antigravity" }
    } else {
        if ($OpenCode) { $targets += @{ Base = $OpenCodeRoot; Label = "OpenCode" } }
        if ($Claude) { $targets += @{ Base = $ClaudeRoot; Label = "Claude Code" } }
    }
}

foreach ($t in $targets) {
    if ($Uninstall) {
        Uninstall-Target -SkillsBase $t.Base -Label $t.Label
    } else {
        Install-Target -SkillsBase $t.Base -Label $t.Label
    }
}
