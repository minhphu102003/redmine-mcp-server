# install-skills-cursor.ps1
# NOTE: keep this file ASCII-only with NO BOM. raw.githubusercontent.com
# serves the BOM through to 'irm', and Windows PowerShell 5.1 then fails
# to parse the param() block when the script is run via 'irm ... | iex'.
#
# Installs Redmine MCP Agent Skills into the Cursor user-level skills folder:
#   %USERPROFILE%\.cursor\skills\<skill-name>\SKILL.md
# Cursor auto-discovers personal skills from ~/.cursor/skills/ in every project.
# Cursor's built-in ~/.cursor/skills-cursor/ folder is never touched.
#
# One-liner (installs ALL skills from this repo):
#   irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-cursor.ps1 | iex
#
# Install a single skill (parameters cannot be passed through 'irm ... | iex'):
#   irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-cursor.ps1 -OutFile install-cursor.ps1
#   .\install-cursor.ps1 -SkillName bug-from-screenshot
#   Remove-Item install-cursor.ps1
#
# From a local clone:
#   .\scripts\install-skills-cursor.ps1 [-SkillName bug-from-screenshot] [-Uninstall]
#
# Files copied per skill: SKILL.md + skill payload (*.md except README.md,
# plus *.ps1 / *.html when present -- e.g. upload-attachment.ps1 for
# bug-from-screenshot, widget templates for boss-project-oversight).
param(
    [string[]]$SkillName = @(),
    [string]$Target = "",
    [string]$Repo = "minhphu102003/redmine-mcp-server",
    [string]$Branch = "develop",
    [string]$GitHubToken = $env:GITHUB_TOKEN,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($Target)) {
    if (-not $env:USERPROFILE) {
        throw "USERPROFILE env not set -- pass -Target explicitly."
    }
    $Target = Join-Path $env:USERPROFILE ".cursor\skills"
}
$destRoot = $Target

# Load the shared helper. When piped via 'irm ... | iex' there is no script
# file on disk ($PSScriptRoot is empty), so fetch the helper from GitHub raw.
$libCandidate = ""
if ($PSScriptRoot) {
    $candidate = Join-Path $PSScriptRoot "_lib\Install-Skill.ps1"
    if (Test-Path -LiteralPath $candidate) { $libCandidate = $candidate }
}
if ($libCandidate) {
    . $libCandidate
} else {
    $libUrl = "https://raw.githubusercontent.com/{0}/{1}/scripts/_lib/Install-Skill.ps1" -f $Repo, $Branch
    $headers = @{}
    if ($GitHubToken) { $headers["Authorization"] = "token $GitHubToken" }
    try {
        $libCode = Invoke-RestMethod -Uri $libUrl -Headers $headers -UseBasicParsing
    } catch {
        throw "Cannot load shared helper from $libUrl -- $_"
    }
    # Strip a leading BOM if the server sends one: PS 5.1 misparses it
    # inside [scriptblock]::Create (first-line comment becomes command '?#').
    $libCode = $libCode.TrimStart([char]0xFEFF)
    . ([scriptblock]::Create($libCode))
}

# Local checkout wins when the script runs from a clone (works offline).
$localSkills = ""
if ($PSScriptRoot) {
    $candidate = Join-Path $PSScriptRoot "..\skills"
    if (Test-Path -LiteralPath $candidate) {
        $localSkills = (Resolve-Path -LiteralPath $candidate).Path
    }
}

$apiHeaders = @{}
if ($GitHubToken) { $apiHeaders["Authorization"] = "token $GitHubToken" }

function Get-RepoNames {
    if ($localSkills) {
        $names = @(Get-ChildItem -LiteralPath $localSkills -Directory |
            Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md") } |
            Select-Object -ExpandProperty Name)
        return @($names | Sort-Object)
    }
    $apiUrl = "https://api.github.com/repos/{0}/contents/skills?ref={1}" -f $Repo, $Branch
    try {
        $items = Invoke-RestMethod -Uri $apiUrl -Headers $apiHeaders -UseBasicParsing
    } catch {
        throw "Cannot list skills from $apiUrl -- $_ (set GITHUB_TOKEN if GitHub rate-limits you, or pass -SkillName explicitly)"
    }
    $names = @($items | Where-Object { $_.type -eq "dir" } | Select-Object -ExpandProperty name)
    return @($names | Sort-Object)
}

$requested = @()
foreach ($raw in $SkillName) {
    foreach ($part in ($raw -split ",")) {
        $t = $part.Trim()
        if ($t) { $requested += $t }
    }
}
$wantAll = ($requested.Count -eq 0) -or ($requested.Count -eq 1 -and ($requested[0] -eq "all" -or $requested[0] -eq "*"))

if ($wantAll) {
    $selected = @(Get-RepoNames)
    if ($selected.Count -eq 0) { throw "No skills found to install." }
} else {
    $selected = $requested
    foreach ($s in $selected) {
        if ($s -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$') {
            throw "Invalid skill name: '$s'"
        }
    }
    if ($localSkills) {
        $known = @(Get-RepoNames)
        foreach ($s in $selected) {
            if ($known -notcontains $s) {
                throw ("Unknown skill '{0}'. Available: {1}" -f $s, ($known -join ", "))
            }
        }
    }
}

if ($Uninstall) {
    foreach ($s in $selected) {
        $dest = Join-Path $destRoot $s
        if (Test-Path -LiteralPath $dest) {
            Remove-Item -LiteralPath $dest -Recurse -Force
            Write-Host "Removed: $dest" -ForegroundColor Yellow
        } else {
            Write-Host "Not installed: $dest"
        }
    }
    Write-Host "Restart Cursor so the skill list updates."
    return
}

New-Item -ItemType Directory -Path $destRoot -Force | Out-Null
$destRootResolved = (Resolve-Path -LiteralPath $destRoot).Path

Write-Host ("Installing {0} skill(s) to: {1}" -f $selected.Count, $destRootResolved) -ForegroundColor Cyan
Write-Host ""

$failed = 0
foreach ($s in $selected) {
    $dest = Join-Path $destRootResolved $s
    try {
        if ($localSkills) {
            Install-SkillFromLocal -SkillName $s -SourceDir (Join-Path $localSkills $s) -DestDir $dest -ExtraExtensions @(".ps1", ".html")
        } else {
            Install-SkillFromGitHub -SkillName $s -Repo $Repo -Branch $Branch -DestDir $dest -GitHubToken $GitHubToken -ExtraExtensions @(".ps1", ".html")
        }
        $skillMd = Join-Path $dest "SKILL.md"
        if (-not (Test-Path -LiteralPath $skillMd)) { throw "SKILL.md missing after install" }
        $head = Get-Content -LiteralPath $skillMd -Raw
        if ($head -notmatch "(?s)^---\s*\r?\n(.*?)\r?\n---") {
            throw "SKILL.md has no YAML frontmatter"
        } elseif ($Matches[1] -notmatch ("(?m)^name:\s*" + [regex]::Escape($s) + "\s*$")) {
            throw "SKILL.md frontmatter name is not '$s'"
        }
        $files = @(Get-ChildItem -LiteralPath $dest -File | Select-Object -ExpandProperty Name)
        Write-Host ("  [OK] {0}  ({1} file(s): {2})" -f $s, $files.Count, ($files -join ", "))
    } catch {
        $failed++
        Write-Host ("  [FAIL] {0}  ({1})" -f $s, $_.Exception.Message) -ForegroundColor Red
    }
}

Write-Host ""
if ($failed -gt 0) {
    throw "$failed skill(s) failed to install."
}
Write-Host "Done." -ForegroundColor Cyan
Write-Host "Location: $destRootResolved"
Write-Host "Restart Cursor; skills show up under Settings -> Rules, Skills, Subagents."
Write-Host "To update later: re-run this script (idempotent, overwrites in place)."
Write-Host "To uninstall:    .\install-skills-cursor.ps1 -SkillName <name> -Uninstall"
