param(
    [string]$Editor = "C:/Program Files/Unity/Hub/Editor/6000.3.24f1/Editor/Unity.exe",
    [string]$Wir
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path -LiteralPath $Editor)) { throw "Unity Editor not installed" }
$Project = Join-Path $env:TEMP ("WorldBuilder-Unity-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory "$Project/Assets/Editor","$Project/Packages","$Project/ProjectSettings" | Out-Null
$Sources = @()
if ($Wir) { $Sources += (Resolve-Path -LiteralPath $Wir).Path }
.venv/Scripts/python.exe -X utf8 -m tools.calibration "$Project" --unity @Sources
if ($LASTEXITCODE -ne 0) { throw "Gauge construction failed" }
Copy-Item -LiteralPath "$Project/Gauge.glb" -Destination "$Project/Assets/Gauge.glb"
Copy-Item -LiteralPath tools/UnityCheck.cs -Destination "$Project/Assets/Editor/UnityCheck.cs"
Set-Content -Encoding ascii -LiteralPath "$Project/ProjectSettings/ProjectVersion.txt" -Value "m_EditorVersion: 6000.3.24f1"
Set-Content -Encoding ascii -LiteralPath "$Project/Packages/manifest.json" -Value '{"dependencies":{"com.unity.render-pipelines.universal":"17.3.0","com.unity.cloud.gltfast":"6.20.0"}}'
Write-Output $Project
foreach ($Stage in @("Import","Reopen")) {
    $Log = "$Project/$Stage.log"
    $UnityArgs = "-batchmode -quit -nographics -projectPath `"$Project`" -executeMethod UnityCheck.$Stage -logFile `"$Log`""
    $Process = Start-Process -FilePath $Editor -ArgumentList $UnityArgs -WindowStyle Hidden -PassThru
    if (-not $Process.WaitForExit(600000)) { throw "Unity $Stage timeout, see $Log" }
    if ($Process.ExitCode -ne 0 -or -not (Select-String -Quiet -LiteralPath $Log -Pattern "WB_VERIFIED")) {
        Get-Content -LiteralPath $Log -Tail 6
        throw "Unity $Stage failed ($($Process.ExitCode)), see $Log"
    }
    if ($Wir -and -not (Select-String -Quiet -LiteralPath $Log -Pattern "WB_DELIVERY")) {
        throw "Missing WIR delivery verification, see $Log"
    }
    Select-String -LiteralPath $Log -Pattern "WB_VERIFIED|WB_DELIVERY|WB_GAUGE"
}

