[CmdletBinding()]
param(
    [ValidateRange(1, 32)][int]$Workers = 4,
    [switch]$Quick,
    [switch]$UI,
    [switch]$Blender,
    [switch]$Docs
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$Python = ".venv/Scripts/python.exe"
$Run = Join-Path $PWD (".lab/quality-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $Run | Out-Null
Write-Output "Reports $Run"
function Invoke-Checked([string]$Tool, [string[]]$Arguments) {
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool $Arguments failed ($LASTEXITCODE)" }
}
function Invoke-PythonModule([string]$Module, [string[]]$Options = @()) {
    Invoke-Checked $Python (@("-X", "utf8", "-m", $Module) + $Options)
}
Invoke-Checked ".venv/Scripts/ruff.exe" @("check","wb","tests","tools")
Invoke-PythonModule "tools.api_contract" @("--check")
Invoke-PythonModule "tools.check_trace"
Invoke-Checked "npm.cmd" @("run","lint")
Invoke-Checked "npm.cmd" @("test")
Invoke-Checked "npm.cmd" @("run","build")
$Options = @("-q", "--tb=short", "--basetemp=$Run/tmp", "--junitxml=$Run/results.xml")
if ($Quick) {
    $Options += @("tests/unit","tests/system","tests/acceptance")
} elseif ($Workers -gt 1) {
    $Options += @("-n", "$Workers", "--dist=worksteal")
}
Invoke-PythonModule pytest $Options
if ($UI) {
    foreach ($Suite in @("ui_check","ui_recovery","ui_refinement","ui_milestone","ui_parametric","ui_urban","window_check")) {
        Invoke-PythonModule "tools.$Suite"
    }
    Invoke-PythonModule "tools.workbench_bench" @("--fly")
}
if ($Blender) { Invoke-PythonModule "tools.platform_check" }
if ($Docs) {
    Invoke-Checked $Python @("-B","-X","utf8","spec/tools/docs/publish.py")
    Invoke-Checked "node.exe" @("spec/tools/docs/print.cjs")
}
Write-Output "Quality checks passed. $Run"
