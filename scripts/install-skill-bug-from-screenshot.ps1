# install-skill-bug-from-screenshot.ps1
# Installs ONLY the bug-from-screenshot skill (SKILL.md + upload-attachment.ps1)
# into the OpenCode global skills folder, so OpenCode Desktop and the CLI pick it
# up on their own -- no config edit, no restart.
#
# One-liner:
#   irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skill-bug-from-screenshot.ps1 | iex
#
# NOTE: keep this file ASCII-only with NO BOM. raw.githubusercontent.com serves
# the BOM through to 'irm', and Windows PowerShell 5.1 then fails to parse the
# param() block when the script is run via 'irm ... | iex'.
param(
    [string]$Target = "",
    [string]$Repo = "minhphu102003/redmine-mcp-server",
    [string]$Branch = "auto",
    [string]$GitHubToken = $env:GITHUB_TOKEN,
    [switch]$Uninstall,
    [switch]$Compat
)

$ErrorActionPreference = "Stop"

$SkillName = "bug-from-screenshot"

# Destination root: OpenCode global skills directory (auto-scanned by design).
# -Compat installs into the ~/.agents/skills compatibility path instead.
if ([string]::IsNullOrWhiteSpace($Target)) {
    if (-not $env:USERPROFILE) {
        throw "USERPROFILE env not set -- pass -Target explicitly."
    }
    if ($Compat) {
        $Target = Join-Path $env:USERPROFILE ".agents\skills"
    } else {
        $Target = Join-Path $env:USERPROFILE ".config\opencode\skills"
    }
}

$dest = Join-Path $Target $SkillName

if ($Uninstall) {
    if (Test-Path -LiteralPath $dest) {
        Remove-Item -LiteralPath $dest -Recurse -Force
        Write-Host "Removed: $dest" -ForegroundColor Yellow
    } else {
        Write-Host "Nothing to remove at: $dest"
    }
    Write-Host "Restart OpenCode (or run /reload) so the skill list updates."
    return
}

# Prefer the checkout when this script runs from the repo (works offline).
$localSource = ""
if ($PSScriptRoot) {
    $candidate = Join-Path $PSScriptRoot "..\skills\$SkillName"
    if (Test-Path -LiteralPath $candidate) { $localSource = $candidate }
}

# Resolve which ref to download from. "auto" follows the normal branches first
# and only falls back to the feature branch while it is still unmerged.
$RefCandidates = @()
if ($Branch -and $Branch -ne "auto") {
    $RefCandidates = @($Branch)
} else {
    $RefCandidates = @("develop", "main", "master", "feat/bug-from-screenshot-skill")
}

$resolvedRef = ""
if (-not $localSource) {
    foreach ($candidate in $RefCandidates) {
        $probe = "https://raw.githubusercontent.com/{0}/{1}/skills/{2}/SKILL.md" -f $Repo, $candidate, $SkillName
        try {
            Invoke-WebRequest -Uri $probe -UseBasicParsing -Method Head | Out-Null
            $resolvedRef = $candidate
            break
        } catch {
            continue
        }
    }
    if (-not $resolvedRef) {
        throw ("Skill '{0}' was not found on any ref ({1}) in {2}. " -f $SkillName, ($RefCandidates -join ", "), $Repo) +
              "Check the branch, or clone the repo and run this script from the checkout."
    }
    Write-Host "Source ref: $resolvedRef"
}

# Shared helper. Piped through 'irm ... | iex' there is no script on disk, so
# fetch it from GitHub raw as well.
$libCandidate = ""
if ($PSScriptRoot) {
    $candidate = Join-Path $PSScriptRoot "_lib\Install-Skill.ps1"
    if (Test-Path -LiteralPath $candidate) { $libCandidate = $candidate }
}
if ($libCandidate) {
    . $libCandidate
} else {
    $libUrl = "https://raw.githubusercontent.com/{0}/{1}/scripts/_lib/Install-Skill.ps1" -f $Repo, $resolvedRef
    try {
        $libCode = Invoke-RestMethod -Uri $libUrl -UseBasicParsing
    } catch {
        throw "Cannot load shared helper from $libUrl -- $_"
    }
    $libCode = $libCode.TrimStart([char]0xFEFF)
    . ([scriptblock]::Create($libCode))
}

New-Item -ItemType Directory -Path $dest -Force | Out-Null
$destResolved = (Resolve-Path -LiteralPath $dest).Path

if ($localSource) {
    Install-SkillFromLocal -SkillName $SkillName -SourceDir $localSource -DestDir $destResolved -ExtraExtensions @(".ps1")
    Write-Host "Installed: $destResolved (local copy)"
} else {
    Install-SkillFromGitHub -SkillName $SkillName -Repo $Repo -Branch $resolvedRef -DestDir $destResolved -GitHubToken $GitHubToken -ExtraExtensions @(".ps1")
    Write-Host "Installed: $destResolved (from github @ $resolvedRef)"
}

# Verify the payload the skill depends on.
$skillMd = Join-Path $destResolved "SKILL.md"
$helper = Join-Path $destResolved "upload-attachment.ps1"
$failures = @()
if (-not (Test-Path -LiteralPath $skillMd)) { $failures += "SKILL.md missing" }
if (-not (Test-Path -LiteralPath $helper)) { $failures += "upload-attachment.ps1 missing" }

if (Test-Path -LiteralPath $skillMd) {
    $head = Get-Content -LiteralPath $skillMd -Raw
    if ($head -notmatch "(?s)^---\s*\r?\n(.*?)\r?\n---") {
        $failures += "SKILL.md has no YAML frontmatter"
    } elseif ($Matches[1] -notmatch "(?m)^name:\s*$SkillName\s*$") {
        $failures += "SKILL.md frontmatter name is not '$SkillName'"
    }
}

Write-Host ""
Write-Host "Files:" -ForegroundColor Cyan
Get-ChildItem -LiteralPath $destResolved -File | ForEach-Object { Write-Host ("  {0} ({1} bytes)" -f $_.Name, $_.Length) }

if ($failures.Count -gt 0) {
    Write-Host ""
    Write-Host "Install incomplete:" -ForegroundColor Red
    foreach ($f in $failures) { Write-Host ("  - " + $f) -ForegroundColor Red }
    exit 1
}

Write-Host ""
Write-Host "Skill ID: $SkillName (folder name = ID, case-sensitive)" -ForegroundColor Green
Write-Host "Location: $destResolved"
Write-Host ""
Write-Host "Nothing else to do: OpenCode watches this folder and advertises the skill"
Write-Host "automatically. If it is not listed yet, run /reload in OpenCode."
Write-Host ""
Write-Host "Check from a terminal:  opencode api get /api/skill"
Write-Host "Uninstall:              .\install-skill-bug-from-screenshot.ps1 -Uninstall"
