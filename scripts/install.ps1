[CmdletBinding()]
param(
    [switch]$Antigravity,
    [switch]$OpenCode,
    [switch]$Claude,
    [switch]$All,
    [switch]$Uninstall,
    [switch]$Link,
    [switch]$Copy,
    [switch]$Commands,
    [switch]$NoCommands,
    [string]$AntigravityRoot = (Join-Path $HOME ".gemini\config\skills"),
    [string]$OpenCodeRoot = $(if ($env:XDG_CONFIG_HOME) { Join-Path $env:XDG_CONFIG_HOME "opencode\skills" } else { Join-Path $HOME ".config\opencode\skills" }),
    [string]$ClaudeRoot = (Join-Path $HOME ".claude\skills"),
    [string]$AntigravityWorkflowsRoot = "",
    [string]$OpenCodeCommandsRoot = "",
    [string]$ClaudeCommandsRoot = ""
)

$ErrorActionPreference = "Stop"

if ($Link -and $Copy) {
    throw "Specify either -Link or -Copy, not both."
}
if ($Commands -and $NoCommands) {
    throw "Specify either -Commands or -NoCommands, not both."
}

$UseLink = -not $Copy
$UseCommands = -not $NoCommands

$isWindowsHost = ($env:OS -eq "Windows_NT") -or ([System.Environment]::OSVersion.Platform -eq [System.PlatformID]::Win32NT)
if ($UseLink -and (-not $Uninstall) -and (-not $isWindowsHost)) {
    throw "Windows Junctions require Windows. On Linux/macOS run 'bash scripts/install.sh --link' or pass -Copy."
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
$SkillName = "prompt-cowboy"
$SkillSrc = Join-Path (Join-Path $RepoRoot "skills") $SkillName
$CatalogSrc = Join-Path (Join-Path $RepoRoot "data") "catalog.json"
$CliSrc = Join-Path (Join-Path $RepoRoot "scripts") "cowboy.py"
$CommandsSrc = Join-Path $RepoRoot "commands"
$SharedSubdirs = @("memory", "library", "references")

if ((-not $Uninstall) -and (-not (Test-Path -LiteralPath (Join-Path $SkillSrc "SKILL.md")))) {
    throw "Missing SKILL.md at $SkillSrc"
}

function Get-ItemForceSafe([string]$Path) {
    try {
        return Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    } catch {
        return $null
    }
}

function Test-IsReparsePoint([string]$Path) {
    $item = Get-ItemForceSafe -Path $Path
    if ($null -eq $item) { return $false }
    return (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0)
}

function Remove-ReparsePointOnly([string]$Path) {
    $item = Get-ItemForceSafe -Path $Path
    if ($null -eq $item) { return }
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        if ($item.PSIsContainer) {
            [System.IO.Directory]::Delete($Path, $false)
        } else {
            [System.IO.File]::Delete($Path)
        }
    }
}

function Remove-TreeSafe([string]$Path) {
    $item = Get-ItemForceSafe -Path $Path
    if ($null -eq $item) { return }
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        Remove-ReparsePointOnly -Path $Path
        return
    }
    if ($item.PSIsContainer) {
        foreach ($child in (Get-ChildItem -LiteralPath $Path -Force)) {
            Remove-TreeSafe -Path $child.FullName
        }
        [System.IO.Directory]::Delete($Path, $false)
    } else {
        Remove-Item -LiteralPath $Path -Force
    }
}

function Copy-RealTreeSafe([string]$Src, [string]$Dst, [string[]]$ExcludeNames = @()) {
    $srcItem = Get-ItemForceSafe -Path $Src
    if ($null -eq $srcItem) { return }
    if (($srcItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        return
    }
    if ($srcItem.PSIsContainer) {
        New-Item -ItemType Directory -Path $Dst -Force | Out-Null
        foreach ($child in (Get-ChildItem -LiteralPath $Src -Force)) {
            if (($child.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                continue
            }
            if ($ExcludeNames -contains $child.Name) {
                continue
            }
            $targetChild = Join-Path $Dst $child.Name
            if ($child.PSIsContainer) {
                Copy-RealTreeSafe -Src $child.FullName -Dst $targetChild -ExcludeNames $ExcludeNames
            } else {
                Copy-Item -LiteralPath $child.FullName -Destination $targetChild -Force
            }
        }
    } else {
        Copy-Item -LiteralPath $Src -Destination $Dst -Force
    }
}

function Invoke-PruneBackups([string]$BackupDir, [string]$Prefix, [int]$Keep = 2) {
    if (-not (Test-Path -LiteralPath $BackupDir)) { return }
    $dirs = @(Get-ChildItem -LiteralPath $BackupDir -Directory | Where-Object { $_.Name -like ($Prefix + "*") } | Sort-Object Name -Descending)
    for ($i = $Keep; $i -lt $dirs.Count; $i++) {
        Remove-TreeSafe -Path $dirs[$i].FullName
    }
}

function Backup-And-Remove([string]$Dst, [string]$SkillsBase) {
    $dstItem = Get-ItemForceSafe -Path $Dst
    if ($null -eq $dstItem) { return $null }

    if (($dstItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        Remove-ReparsePointOnly -Path $Dst
        Write-Host "[prompt-cowboy] Detached existing link: $Dst"
        return $null
    }

    $backupRoot = Join-Path $SkillsBase ".backups"
    New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
    $bak = Join-Path $backupRoot ($SkillName + "_" + (Get-Date -Format "yyyyMMdd_HHmmss_fff"))
    Copy-RealTreeSafe -Src $Dst -Dst $bak
    Write-Host "[prompt-cowboy] Backed up existing install to: $bak"
    Invoke-PruneBackups -BackupDir $backupRoot -Prefix ($SkillName + "_") -Keep 2
    Remove-TreeSafe -Path $Dst
    return $bak
}

function Test-HasLocalCopyData([string]$Dst) {
    $memDir = Join-Path $Dst "memory"
    $libDir = Join-Path $Dst "library"
    $localProfile = Join-Path $memDir "user-profile.local.json"
    $learnedPath = Join-Path $memDir "learned.json"
    $userTplDir = Join-Path $libDir "user-templates"

    if ((-not (Test-IsReparsePoint -Path $memDir)) -and (-not (Test-IsReparsePoint -Path $localProfile)) -and (Test-Path -LiteralPath $localProfile)) {
        return $true
    }
    if ((-not (Test-IsReparsePoint -Path $libDir)) -and (-not (Test-IsReparsePoint -Path $userTplDir)) -and (Test-Path -LiteralPath $userTplDir)) {
        $nonKeep = Get-ChildItem -LiteralPath $userTplDir -Recurse -File -Force -ErrorAction SilentlyContinue | Where-Object {
            ($_.Name -ne ".gitkeep") -and (($_.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -eq 0)
        } | Select-Object -First 1
        if ($nonKeep) { return $true }
    }
    if ((-not (Test-IsReparsePoint -Path $memDir)) -and (-not (Test-IsReparsePoint -Path $learnedPath)) -and (Test-Path -LiteralPath $learnedPath)) {
        $srcLearned = Join-Path (Join-Path $SkillSrc "memory") "learned.json"
        if (Test-Path -LiteralPath $srcLearned) {
            $a = (Get-Content -LiteralPath $learnedPath -Raw -Encoding UTF8) -replace "`r`n", "`n"
            $b = (Get-Content -LiteralPath $srcLearned -Raw -Encoding UTF8) -replace "`r`n", "`n"
            if ($a -ne $b) { return $true }
        }
    }
    return $false
}

function Resolve-CommandsDir([string]$SkillsBase, [string]$Label) {
    if ($Label -eq "Antigravity") {
        if ($AntigravityWorkflowsRoot) { return $AntigravityWorkflowsRoot }
        return (Join-Path (Split-Path -Parent $SkillsBase) "workflows")
    }
    if ($Label -eq "OpenCode" -and $OpenCodeCommandsRoot) { return $OpenCodeCommandsRoot }
    if ($Label -eq "Claude Code" -and $ClaudeCommandsRoot) { return $ClaudeCommandsRoot }
    return (Join-Path (Split-Path -Parent $SkillsBase) "commands")
}

function Install-CommandsTarget([string]$SkillsBase, [string]$Label) {
    if (-not $UseCommands) { return }
    if (-not (Test-Path -LiteralPath $CommandsSrc)) { return }
    $cmdDir = Resolve-CommandsDir -SkillsBase $SkillsBase -Label $Label
    New-Item -ItemType Directory -Path $cmdDir -Force | Out-Null
    foreach ($fname in @("cowboy.md", "cowboy-save.md")) {
        $srcFile = Join-Path $CommandsSrc $fname
        if (Test-Path -LiteralPath $srcFile) {
            Copy-Item -LiteralPath $srcFile -Destination (Join-Path $cmdDir $fname) -Force
        }
    }
    Write-Host "[prompt-cowboy] Installed slash commands ($Label) -> $cmdDir"
}

function Uninstall-CommandsTarget([string]$SkillsBase, [string]$Label) {
    if (-not $UseCommands) { return }
    $cmdDir = Resolve-CommandsDir -SkillsBase $SkillsBase -Label $Label
    foreach ($fname in @("cowboy.md", "cowboy-save.md")) {
        $dstFile = Join-Path $cmdDir $fname
        if (Test-Path -LiteralPath $dstFile) {
            Remove-Item -LiteralPath $dstFile -Force
        }
    }
}

function Install-Target([string]$SkillsBase, [string]$Label) {
    $dst = Join-Path $SkillsBase $SkillName
    New-Item -ItemType Directory -Path $SkillsBase -Force | Out-Null

    $warnCopyToLink = $false
    if ($UseLink -and (Get-ItemForceSafe -Path $dst) -and (-not (Test-IsReparsePoint -Path $dst))) {
        $warnCopyToLink = Test-HasLocalCopyData -Dst $dst
    }

    $preserveRoot = $null
    if (-not $UseLink -and (Get-ItemForceSafe -Path $dst) -and (-not (Test-IsReparsePoint -Path $dst))) {
        $memDir = Join-Path $dst "memory"
        $libDir = Join-Path $dst "library"
        $learnedPath = Join-Path $memDir "learned.json"
        $localProfilePath = Join-Path $memDir "user-profile.local.json"
        $userTplDir = Join-Path $libDir "user-templates"
        $hasLearned = (-not (Test-IsReparsePoint -Path $memDir)) -and (-not (Test-IsReparsePoint -Path $learnedPath)) -and (Test-Path -LiteralPath $learnedPath)
        $hasLocalProfile = (-not (Test-IsReparsePoint -Path $memDir)) -and (-not (Test-IsReparsePoint -Path $localProfilePath)) -and (Test-Path -LiteralPath $localProfilePath)
        $hasTemplates = (-not (Test-IsReparsePoint -Path $libDir)) -and (-not (Test-IsReparsePoint -Path $userTplDir)) -and (Test-Path -LiteralPath $userTplDir)
        if ($hasLearned -or $hasLocalProfile -or $hasTemplates) {
            $preserveRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("cowboy_preserve_" + [System.Guid]::NewGuid().ToString("N"))
            New-Item -ItemType Directory -Path $preserveRoot -Force | Out-Null
            if ($hasLearned) {
                Copy-Item -LiteralPath $learnedPath -Destination (Join-Path $preserveRoot "learned.json") -Force
            }
            if ($hasLocalProfile) {
                Copy-Item -LiteralPath $localProfilePath -Destination (Join-Path $preserveRoot "user-profile.local.json") -Force
            }
            if ($hasTemplates) {
                $preserveTpl = Join-Path $preserveRoot "user-templates"
                Copy-RealTreeSafe -Src $userTplDir -Dst $preserveTpl -ExcludeNames @(".gitkeep")
            }
        }
    }

    try {
        $bak = Backup-And-Remove -Dst $dst -SkillsBase $SkillsBase
        if ($warnCopyToLink -and $bak) {
            Write-Warning "[prompt-cowboy] Local Copy data backed up to $bak (only 2 backups retained; migrate manually before 2 future reinstalls)."
        }

        if ($UseLink) {
            New-Item -ItemType Directory -Path $dst -Force | Out-Null
            foreach ($file in (Get-ChildItem -LiteralPath $SkillSrc -File)) {
                Copy-Item -LiteralPath $file.FullName -Destination (Join-Path $dst $file.Name) -Force
            }
            foreach ($dir in (Get-ChildItem -LiteralPath $SkillSrc -Directory)) {
                $dstSub = Join-Path $dst $dir.Name
                if ($SharedSubdirs -contains $dir.Name) {
                    New-Item -ItemType Junction -Path $dstSub -Target $dir.FullName | Out-Null
                } else {
                    Copy-RealTreeSafe -Src $dir.FullName -Dst $dstSub
                }
            }
        } else {
            Copy-RealTreeSafe -Src $SkillSrc -Dst $dst
        }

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

        if ($preserveRoot) {
            $dstMem = Join-Path $dst "memory"
            $savedLearned = Join-Path $preserveRoot "learned.json"
            if (Test-Path -LiteralPath $savedLearned) {
                New-Item -ItemType Directory -Path $dstMem -Force | Out-Null
                Copy-Item -LiteralPath $savedLearned -Destination (Join-Path $dstMem "learned.json") -Force
            }
            $savedLocalProfile = Join-Path $preserveRoot "user-profile.local.json"
            if (Test-Path -LiteralPath $savedLocalProfile) {
                New-Item -ItemType Directory -Path $dstMem -Force | Out-Null
                Copy-Item -LiteralPath $savedLocalProfile -Destination (Join-Path $dstMem "user-profile.local.json") -Force
            }
            $savedTplDir = Join-Path $preserveRoot "user-templates"
            if (Test-Path -LiteralPath $savedTplDir) {
                $dstTplDir = Join-Path $dst "library\user-templates"
                Copy-RealTreeSafe -Src $savedTplDir -Dst $dstTplDir
            }
        }

        Install-CommandsTarget -SkillsBase $SkillsBase -Label $Label

        $modeTag = if ($UseLink) { "Link" } else { "Copy" }
        Write-Host "[prompt-cowboy] Installed ($Label, Mode=$modeTag) -> $dst"
    } finally {
        if ($preserveRoot -and (Test-Path -LiteralPath $preserveRoot)) {
            Remove-TreeSafe -Path $preserveRoot
        }
    }
}

function Uninstall-Target([string]$SkillsBase, [string]$Label) {
    $dst = Join-Path $SkillsBase $SkillName
    if (Get-ItemForceSafe -Path $dst) {
        $null = Backup-And-Remove -Dst $dst -SkillsBase $SkillsBase
        Write-Host "[prompt-cowboy] Uninstalled ($Label) from $dst"
    } else {
        Write-Host "[prompt-cowboy] Not found ($Label): $dst"
    }
    Uninstall-CommandsTarget -SkillsBase $SkillsBase -Label $Label
}

$targets = @()
if ($All) {
    $targets += @{ Base = $AntigravityRoot; Label = "Antigravity" }
    $targets += @{ Base = $OpenCodeRoot; Label = "OpenCode" }
    $targets += @{ Base = $ClaudeRoot; Label = "Claude Code" }
} else {
    if (-not $Antigravity -and -not $OpenCode -and -not $Claude) {
        $targets += @{ Base = $AntigravityRoot; Label = "Antigravity" }
    } else {
        if ($Antigravity) { $targets += @{ Base = $AntigravityRoot; Label = "Antigravity" } }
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
