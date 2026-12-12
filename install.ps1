<#
.SYNOPSIS
    Install VRChat Avatar Modding Skills into Codex, Antigravity, or Cursor on Windows.
.EXAMPLE
    .\install.ps1 -Client codex
    .\install.ps1 -Client all -Force
#>
[CmdletBinding()]
param(
    [ValidateSet('codex', 'antigravity', 'cursor', 'all')]
    [string]$Client = 'codex',

    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$skillsSrc = Join-Path $root 'skills'

$targets = @{
    codex       = Join-Path $env:USERPROFILE '.codex\skills'
    antigravity = Join-Path $env:USERPROFILE '.gemini\config\skills'
    cursor      = Join-Path $env:USERPROFILE '.cursor\skills'
}

$selectedClients = if ($Client -eq 'all') { @('codex', 'antigravity', 'cursor') } else { @($Client) }
$legacyNames = @{
    'vrchat-avatar-modding' = 'vrchat-avatar-modding-skill'
    'vrchat-project-audit-and-repair' = 'vrchat-avatar-polish-and-repair'
    'read-vrc-unity-project' = 'VRChatEditorSkill'
}
$skillDirs = Get-ChildItem -LiteralPath $skillsSrc -Directory | Where-Object {
    ($legacyNames.ContainsKey($_.Name) -or $_.Name -eq 'vrchat-clothing-rebuild') -and
        (Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') -PathType Leaf)
}

foreach ($c in $selectedClients) {
    $destRoot = $targets[$c]
    New-Item -ItemType Directory -Force -Path $destRoot | Out-Null
    $run = [guid]::NewGuid().ToString('N')
    $backupRoot = Join-Path (Split-Path -Parent $destRoot) "skill-backups/$run"
    $moved = @()
    $installed = @()
    try {
        foreach ($skill in $skillDirs) {
            $dest = Join-Path $destRoot $skill.Name
            $names = @($skill.Name)
            if ($legacyNames.ContainsKey($skill.Name)) { $names += $legacyNames[$skill.Name] }
            $old = @($names | ForEach-Object { Join-Path $destRoot $_ } | Where-Object { Test-Path -LiteralPath $_ })
            if ($old.Count -and -not $Force) {
                Write-Warning "Skipped existing $($skill.Name). Use -Force to migrate with a backup."
                continue
            }
            foreach ($path in $old) {
                $item = Get-Item -LiteralPath $path
                if ($item.Parent.FullName -ne $destRoot -or $item.LinkType -or !(Test-Path -LiteralPath (Join-Path $path 'SKILL.md') -PathType Leaf)) {
                    throw "Unexpected skill directory: $path"
                }
                $id = Select-String -LiteralPath (Join-Path $path 'SKILL.md') -Pattern '^name:\s*([\w-]+)\s*$' | Select-Object -First 1
                if (!$id -or $id.Matches[0].Groups[1].Value -notin $names) {
                    throw "Unrelated skill at $path"
                }
                New-Item -ItemType Directory -Force -Path $backupRoot | Out-Null
                $backup = Join-Path $backupRoot $item.Name
                Move-Item -LiteralPath $path -Destination $backup
                $moved += @{ Source = $path; Backup = $backup }
                Write-Host "Backup: $backup"
            }
            New-Item -ItemType Directory -Path $dest | Out-Null
            $installed += $dest
            foreach ($file in Get-ChildItem -LiteralPath $skill.FullName -Recurse -File) {
                if ($file.Extension -eq '.pyc' -or $file.FullName -match '[\\/]__pycache__[\\/]') { continue }
                $target = Join-Path $dest $file.FullName.Substring($skill.FullName.Length + 1)
                New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
                Copy-Item -LiteralPath $file.FullName -Destination $target
                if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $file.FullName).Hash) {
                    throw "Verification failed for $target"
                }
            }
            Write-Host "Installed $($skill.Name) for $c"
        }
    } catch {
        New-Item -ItemType Directory -Force -Path $backupRoot | Out-Null
        foreach ($path in $installed) {
            Move-Item -LiteralPath $path -Destination (Join-Path $backupRoot ("incomplete-" + (Split-Path -Leaf $path)))
        }
        foreach ($pair in $moved) { Move-Item -LiteralPath $pair.Backup -Destination $pair.Source }
        throw
    }
}

Write-Host "Open a new session to refresh skill discovery."
