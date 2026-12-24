# One-command installer for pentool-mcp on Windows (native core-only or WSL2/Docker modes).
[CmdletBinding()]
param(
    [switch]$Yes,
    [switch]$DryRun,
    [string]$Harness = "claude-code",
    [ValidateSet("native", "wsl", "docker")]
    [string]$Mode = "native",
    [string]$ProjectDir = "",
    [string]$Dir = "",
    [string]$Image = "",
    [string]$Local = ""
)

$ErrorActionPreference = "Stop"

if (-not $ProjectDir -and $Dir) { $ProjectDir = $Dir }
if ($Harness -notin @("claude-code", "auto")) {
    Write-Error "install.ps1: unknown harness '$Harness' (available: claude-code)"
    exit 2
}

$pythonCmd = $null
foreach ($candidate in @("python", "py")) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($cmd) {
        & $candidate -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { $pythonCmd = $candidate; break }
    }
}
if (-not $pythonCmd) {
    Write-Error "install.ps1: Python >= 3.10 is required"
    exit 1
}
$pythonVersion = (& $pythonCmd --version 2>&1 | Out-String).Trim()

$installCmd = ""
if ($Local) {
    if (Get-Command uv -ErrorAction SilentlyContinue) { $installCmd = "uv tool install $Local" }
    elseif (Get-Command pipx -ErrorAction SilentlyContinue) { $installCmd = "pipx install $Local" }
    elseif (& $pythonCmd -m pip --version 2>$null) { $installCmd = "$pythonCmd -m pip install --user $Local" }
    else { Write-Error "install.ps1: no uv, pipx or pip found"; exit 1 }
} else {
    if (Get-Command uv -ErrorAction SilentlyContinue) { $installCmd = "uv tool install pentool-mcp" }
    elseif (Get-Command pipx -ErrorAction SilentlyContinue) { $installCmd = "pipx install pentool-mcp" }
    elseif (& $pythonCmd -m pip --version 2>$null) { $installCmd = "$pythonCmd -m pip install --user pentool-mcp" }
    else { Write-Error "install.ps1: no uv, pipx or pip found"; exit 1 }
}

function Convert-ToWslPath {
    param([string]$WinPath)
    if ($WinPath -match '^([A-Za-z]):[\\/](.*)$') {
        return "/mnt/$($Matches[1].ToLower())/$($Matches[2].Replace('\','/'))"
    }
    return $WinPath.Replace('\','/')
}

$targetDir = if ($ProjectDir) { $ProjectDir } else { (Get-Location).Path }
$licenseFile = Join-Path $HOME ".pentool\license.dat"
$proLine = if (Test-Path $licenseFile) { "PRO: license detected (optional: pentool-mcp pro install)" } else { "PRO: skipped (no license)" }

if ($DryRun) {
    Write-Output "install.ps1 plan (dry-run):"
    Write-Output "  python: $pythonVersion ($pythonCmd)"
    Write-Output "  package: pentool-mcp (depends on pentool-core)"
    Write-Output "  package install: $installCmd"
    Write-Output "  harness: $Harness"
    Write-Output "  mode: $Mode"
    Write-Output "  target: $targetDir"
    Write-Output "  skills: pentool-mcp install --harness $Harness --mode $Mode --dir $targetDir"
    Write-Output "  mcp config: .mcp.json"
    if ($Mode -eq "wsl") {
        $wslDb = Convert-ToWslPath (Join-Path $targetDir "pentool.db")
        Write-Output "  mcp server: wsl.exe -e bash -lc `"exec ~/.local/bin/pentool-mcp serve --project $wslDb --read-only`""
    } elseif ($Mode -eq "docker") {
        $dockerImage = if ($Image) { $Image } else { "ghcr.io/drxops/pentool-mcp:1.0.1" }
        Write-Output "  mcp server: docker run -i --rm -v <project-dir>:/data -v <license-file>:/run/secrets/pentool-license:ro $dockerImage serve --project /data/pentool.db --read-only --export-dir /data/exports"
    } else {
        $nativeDb = Join-Path $targetDir "pentool.db"
        Write-Output "  mcp server: pentool-mcp serve --project $nativeDb --read-only"
    }
    Write-Output "  browser: optional (Lightpanda; plain HTTP fallback if unavailable)"
    Write-Output "  $proLine"
    exit 0
}

Write-Output "install.ps1: installing pentool-mcp ($installCmd)"
if ($Local) {
    if (Get-Command uv -ErrorAction SilentlyContinue) { & uv tool install $Local }
    elseif (Get-Command pipx -ErrorAction SilentlyContinue) { & pipx install $Local }
    else { & $pythonCmd -m pip install --user $Local }
} else {
    if (Get-Command uv -ErrorAction SilentlyContinue) { & uv tool install pentool-mcp }
    elseif (Get-Command pipx -ErrorAction SilentlyContinue) { & pipx install pentool-mcp }
    else { & $pythonCmd -m pip install --user pentool-mcp }
}

function Invoke-PentoolMcp {
    param([string[]]$McpArgs)
    if (Get-Command pentool-mcp -ErrorAction SilentlyContinue) { & pentool-mcp @McpArgs }
    else { & $pythonCmd -m pentool_mcp @McpArgs }
}

$mcpArgs = @("install", "--harness", $Harness, "--mode", $Mode, "--yes")
if ($ProjectDir) { $mcpArgs += @("--dir", $ProjectDir) }
if ($Image) { $mcpArgs += @("--image", $Image) }
Invoke-PentoolMcp -McpArgs $mcpArgs

try { Invoke-PentoolMcp -McpArgs @("browser", "install") }
catch { Write-Warning "install.ps1: browser step skipped (optional)" }
if (Test-Path $licenseFile) {
    try { Invoke-PentoolMcp -McpArgs @("pro", "install") } catch { Write-Warning "install.ps1: PRO install failed" }
} else {
    Write-Output "PRO: skipped (no license)"
}
Invoke-PentoolMcp -McpArgs @("doctor")
Write-Output "install.ps1: done"
