[CmdletBinding()]
param([Parameter(Mandatory = $true)][string]$Folder)
$ErrorActionPreference = "Stop"
$Build = (Resolve-Path -LiteralPath $Folder).Path
Set-Location (Split-Path -Parent $PSScriptRoot)
$Name = Split-Path -Leaf $Build
$Python = (Resolve-Path -LiteralPath ".venv/Scripts/python.exe").Path
& $Python -X utf8 -m tools.release_archive $Build
if ($LASTEXITCODE -ne 0) { throw "Archive creation failed" }
$Extract = Join-Path $PWD (".lab/unpack-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $Extract | Out-Null
foreach ($Kind in @("win64","engineering")) {
    $Zip = "$Build-$Kind.zip"
    $Expected = ((Get-Content -LiteralPath "$Zip.sha256" -Raw) -split "\s+")[0]
    if ((Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash -ne $Expected) { throw "Digest mismatch $Zip" }
    & $Python -X utf8 -m zipfile -e $Zip $Extract
    if ($LASTEXITCODE -ne 0) { throw "Extraction failed $Zip" }
}
$App = Join-Path $Extract $Name
# A fresh working directory prevents a stale bundled smoke report from counting as a pass.
$Process = Start-Process -FilePath "$App/$Name.exe" -ArgumentList "--smoke" -WorkingDirectory $Extract -WindowStyle Hidden -PassThru
if (-not $Process.WaitForExit(300000)) { throw "Extracted window check timeout" }
$Result = Get-Content -LiteralPath "$Extract/smoke.log" -Raw
if ($Process.ExitCode -ne 0 -or $Result -notmatch "GEOS OK") { throw "Extracted window check failed" }
Write-Output $Result
Push-Location -LiteralPath (Join-Path $Extract "$Name-engineering")
try {
    foreach ($Module in @("tools.check_trace","tools.api_contract","tools.edition.check")) {
        $Options = @()
        if ($Module -ne "tools.check_trace") { $Options += "--check" }
        & $Python -X utf8 -m $Module @Options
        if ($LASTEXITCODE -ne 0) { throw "Extracted project check failed $Module" }
    }
    & $Python -X utf8 -m pytest -q tests/acceptance --basetemp="$Extract/pytest"
    if ($LASTEXITCODE -ne 0) { throw "Extracted project acceptance tests failed" }
} finally {
    Pop-Location
}
Write-Output "Verified $Build-win64.zip and $Build-engineering.zip"
