# upload-attachment.ps1
# Uploads one file to a Redmine instance via POST /uploads.json and prints
# ONLY the resulting upload token as JSON: {"token":"...","filename":"...","content_type":"..."}
# Used by the bug-from-screenshot skill: the agent then creates the issue via
# the Redmine MCP with extra_fields uploads=[{token, filename, content_type}].
#
# Credentials are resolved without ever printing them:
#   1. -RedmineUrl / -ApiKey parameters (rarely used by agents)
#   2. REDMINE_URL / REDMINE_API_KEY environment variables (recommended)
#   3. Headers in the local OpenCode MCP config (~/.config/opencode/opencode.json[.c]),
#      supporting literal values and {env:NAME} / {file:path} placeholders
# The API key exists only in a script variable -- it is never written to stdout,
# stderr, or any output file.
#
# Keep this file ASCII-only with NO BOM (Windows PowerShell 5.1 parses it).

param(
    [string]$FilePath = "",
    [string]$UploadFilename = "",
    [string]$RedmineUrl = $env:REDMINE_URL,
    [string]$ApiKey = $env:REDMINE_API_KEY,
    [string]$McpConfigPath = "",
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"

function Resolve-Placeholder {
    param([string]$Value)
    if ([string]::IsNullOrWhiteSpace($Value)) { return "" }
    if ($Value -match '^\{env:([^}]+)\}$') {
        return [Environment]::GetEnvironmentVariable($Matches[1].Trim())
    }
    if ($Value -match '^\{file:(.+)\}$') {
        $p = $Matches[1].Trim() -replace '^~', $HOME
        if (Test-Path -LiteralPath $p) {
            return (Get-Content -LiteralPath $p -Raw).Trim()
        }
        return ""
    }
    return $Value
}

function Get-ConfigHeader {
    param([string]$Text, [string]$HeaderName)
    $m = [regex]::Match($Text, '"' + [regex]::Escape($HeaderName) + '"\s*:\s*"([^"]*)"')
    if ($m.Success) { return $m.Groups[1].Value }
    return ""
}

$urlSource = ""
$keySource = ""
if ($RedmineUrl) { $urlSource = "env" }
if ($ApiKey) { $keySource = "env" }

if (-not $RedmineUrl -or -not $ApiKey) {
    $candidates = @()
    if ($McpConfigPath) {
        # Explicit config path: use ONLY that file.
        $candidates += $McpConfigPath
    } else {
        $candidates += (Join-Path $HOME ".config\opencode\opencode.json")
        $candidates += (Join-Path $HOME ".config\opencode\opencode.jsonc")
    }
    foreach ($cfg in $candidates) {
        if ($cfg -and (Test-Path -LiteralPath $cfg)) {
            $text = Get-Content -LiteralPath $cfg -Raw
            if (-not $RedmineUrl) {
                $v = Resolve-Placeholder (Get-ConfigHeader $text "X-Redmine-URL")
                if ($v) { $RedmineUrl = $v; $urlSource = "mcp-config" }
            }
            if (-not $ApiKey) {
                $v = Resolve-Placeholder (Get-ConfigHeader $text "X-Redmine-API-Key")
                if ($v) { $ApiKey = $v; $keySource = "mcp-config" }
            }
            if ($RedmineUrl -and $ApiKey) { break }
        }
    }
}

if ($CheckOnly) {
    $configured = [bool]($RedmineUrl -and $ApiKey)
    $source = "missing"
    if ($configured) {
        if ($urlSource -eq "env" -and $keySource -eq "env") { $source = "env" }
        elseif ($urlSource -eq "mcp-config" -and $keySource -eq "mcp-config") { $source = "mcp-config" }
        else { $source = "mixed" }
    }
    @{ configured = $configured; source = $source } | ConvertTo-Json -Compress
    if ($configured) { exit 0 } else { exit 1 }
}

if (-not $RedmineUrl) { throw "Redmine URL not configured: set REDMINE_URL env var or pass -RedmineUrl." }
if (-not $ApiKey) { throw "Redmine API key not configured: set REDMINE_API_KEY env var or pass -ApiKey." }
if (-not $FilePath -or -not (Test-Path -LiteralPath $FilePath -PathType Leaf)) {
    throw "File not found: $FilePath"
}

$castName = [IO.Path]::GetFileName($FilePath)
if ($UploadFilename) { $castName = $UploadFilename }
$cleanName = ($castName -replace '[^A-Za-z0-9._-]', '-').TrimStart('.')
if (-not $cleanName) { $cleanName = "attachment" + [IO.Path]::GetExtension($FilePath) }

$ext = [IO.Path]::GetExtension($cleanName).ToLowerInvariant()
$contentType = switch ($ext) {
    ".png"  { "image/png"; break }
    ".jpg"  { "image/jpeg"; break }
    ".jpeg" { "image/jpeg"; break }
    ".gif"  { "image/gif"; break }
    ".webp" { "image/webp"; break }
    ".pdf"  { "application/pdf"; break }
    ".txt"  { "text/plain"; break }
    ".log"  { "text/plain"; break }
    default { "application/octet-stream" }
}

$curl = Get-Command curl.exe -ErrorAction SilentlyContinue
if (-not $curl) { throw "curl.exe not found on PATH (needed for the binary upload)." }

$uri = $RedmineUrl.TrimEnd('/') + "/uploads.json?filename=" + [uri]::EscapeDataString($cleanName)
$raw = & curl.exe -s -S -X POST $uri `
    -H "X-Redmine-API-Key: $ApiKey" `
    -H "Content-Type: application/octet-stream" `
    --data-binary "@$FilePath" `
    -w "`n__HTTP__%{http_code}" 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "curl failed (exit $LASTEXITCODE): $($raw -join ' ')"
}

$lines = @($raw | ForEach-Object { "$_" })
$code = ""
for ($i = $lines.Count - 1; $i -ge 0; $i--) {
    if ($lines[$i] -match '^__HTTP__(\d+)$') { $code = $Matches[1]; break }
}
$bodyLines = @()
for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match '^__HTTP__\d+$') { break }
    $bodyLines += $lines[$i]
}
$body = ($bodyLines -join "`n").Trim()

if ($code -ne "201") {
    throw "Redmine upload failed (HTTP $code): $body"
}

$token = ""
try { $token = ($body | ConvertFrom-Json).upload.token } catch { $token = "" }
if (-not $token) { throw "Redmine upload response contained no token: $body" }

@{ token = $token; filename = $cleanName; content_type = $contentType } | ConvertTo-Json -Compress
