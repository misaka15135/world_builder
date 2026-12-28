<#
.SYNOPSIS
Run World Builder Studio-1 from a Windows source checkout, in the foreground.
.DESCRIPTION
Use -Action add-user before serving. Omit -DataRoot for WorldBuilderStudio
under LOCALAPPDATA. Account administration requires a stopped service.
For LAN use supply -BindAddress, -Cert and -Key. No firewall or trust settings
are changed. See spec/studio/operations.md for the complete setup.
.EXAMPLE
.\tools\Start-Studio.ps1 -Action add-user -Username Lin
.EXAMPLE
.\tools\Start-Studio.ps1 -Build
.EXAMPLE
.\tools\Start-Studio.ps1 -BindAddress 192.168.1.50 -Cert .\chain.pem -Key .\key.pem
#>
[CmdletBinding(PositionalBinding = $false)]
param(
    [ValidateSet('serve', 'add-user', 'reset-password', 'disable-user')]
    [string]$Action = 'serve',
    [string]$Username,
    [Alias('Root')][string]$DataRoot,
    [Alias('Host')][string]$BindAddress = '127.0.0.1',
    [ValidateRange(1, 65535)][int]$Port = 8443,
    [string]$PublicName,
    [string]$Cert,
    [string]$Key,
    [string]$Blender,
    [string]$Assets,
    [string[]]$AllowModel,
    [switch]$Build
)
$ErrorActionPreference = 'Stop'
$SourceRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $SourceRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw 'Missing .venv\Scripts\python.exe. Install dependencies using spec/studio/operations.md.'
}
# Interpret paths relative to the caller even when launching from another drive.
$Cli = @('-X', 'utf8', '-m', 'wb.studio_server')
if ($DataRoot) {
    $Cli += @('--root', $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DataRoot))
}
$Cli += $Action.ToLowerInvariant()
if ($Action -eq 'serve') {
    if ($Username) { throw 'Use -Username only with an account action.' }
    if (([bool]$Cert) -ne ([bool]$Key)) { throw 'Supply -Cert and -Key together.' }
    $Cli += @('--host', $BindAddress, '--port', [string]$Port)
    if ($PublicName) { $Cli += @('--public-name', $PublicName) }
    foreach ($Model in $AllowModel) { $Cli += @('--allow-model', $Model) }
    $Files = @{cert = $Cert; key = $Key; blender = $Blender; assets = $Assets}
    foreach ($Option in $Files.Keys) {
        if ($Files[$Option]) {
            $Path = (Resolve-Path -LiteralPath $Files[$Option]).ProviderPath
            $Cli += @("--$Option", $Path)
        }
    }
} else {
    if (-not $Username) { throw 'An account action requires -Username.' }
    foreach ($Option in @('BindAddress', 'Port', 'PublicName', 'Cert', 'Key', 'Blender', 'Assets', 'AllowModel', 'Build')) {
        if ($PSBoundParameters.ContainsKey($Option)) {
            throw "Do not use -$Option with an account action."
        }
    }
    # getpass reads twice from the console. Never pass passwords via arguments.
    $Cli += @('--', $Username)
}

Push-Location -LiteralPath $SourceRoot
try {
    if ($Action -eq 'serve') {
        if ($Build) {
            & npm.cmd run build
            if ($LASTEXITCODE -ne 0) { throw 'UI build failed.' }
        }
        if (-not (Test-Path -LiteralPath 'ui\app.bundle.js' -PathType Leaf)) {
            throw 'Missing ui\app.bundle.js. Run npm.cmd ci, then start with -Build.'
        }
    }
    & $Python @Cli
    if ($LASTEXITCODE -ne 0) { throw "World Builder Studio exited with code $LASTEXITCODE." }
} finally {
    Pop-Location
}
