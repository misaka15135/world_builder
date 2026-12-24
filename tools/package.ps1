$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
npm.cmd run build
if ($LASTEXITCODE -ne 0) { throw "UI build failed" }
$Version = .venv/Scripts/python.exe -c "from wb import VERSION; print(VERSION)"
if ($LASTEXITCODE -ne 0 -or $Version -notmatch '^C[0-9]+[.][0-9]+$') { throw "Invalid release version" }
$Target = "WorldBuilder-$Version"
if (Test-Path -LiteralPath "dist/$Target") {
    $Target = $Target + "-" + (Get-Date -Format yyyyMMdd-HHmmss)
}
.venv/Scripts/python.exe -m PyInstaller --log-level WARN --windowed --onedir --noupx --name $Target --specpath build --paths . --add-data "../ui:ui" --add-data "../examples/lab:examples/lab" --add-data "../examples/parametric/Aster/WIR:examples/parametric/Aster/WIR" --add-data "../examples/parametric/Porto/WIR:examples/parametric/Porto/WIR" --add-data "../examples/composed/inside/WIR:examples/composed/inside/WIR" --add-data "../examples/composed/outside/WIR:examples/composed/outside/WIR" --add-data "../examples/architecture/WIR:examples/architecture/WIR" --add-data "../examples/architecture/Exterior:examples/architecture/Exterior" --add-data "../examples/landscape/WIR:examples/landscape/WIR" --add-data "../examples/components/WIR:examples/components/WIR" --add-data "../examples/density/山脊夜都/WIR:examples/density/山脊夜都/WIR" --add-data "../examples/density/双岸山城/WIR:examples/density/双岸山城/WIR" --add-data "../examples/highland/立交山城/WIR:examples/highland/立交山城/WIR" --add-data "../examples/highland/沿山小镇/WIR:examples/highland/沿山小镇/WIR" --add-data "../examples/terrain/河谷夜城/WIR:examples/terrain/河谷夜城/WIR" --add-data "../examples/terrain/山镇/WIR:examples/terrain/山镇/WIR" --add-data "../examples/urban/夜城/WIR:examples/urban/夜城/WIR" --add-data "../examples/urban/小镇/WIR:examples/urban/小镇/WIR" --add-data "../wb/blender_job.py:wb" --hidden-import win32cred launcher.py
if ($LASTEXITCODE -ne 0) { throw "Packaging failed" }
$Folder = (Resolve-Path "dist/$Target").Path
# Conda and other applications on PATH may offer incompatible OpenSSL DLLs.
$OpenSSL = .venv/Scripts/python.exe -c "import sys;from pathlib import Path;print(Path(sys.base_prefix)/'Library/bin')"
if (Test-Path -LiteralPath "$OpenSSL/libssl-3-x64.dll") {
    foreach ($Dll in @("libssl-3-x64.dll","libcrypto-3-x64.dll")) {
        Copy-Item -LiteralPath "$OpenSSL/$Dll" -Destination "$Folder/_internal/$Dll"
    }
}
Copy-Item -LiteralPath README.md -Destination "$Folder/README.md"
New-Item -ItemType Directory -Path "$Folder/spec/design" -Force | Out-Null
Copy-Item -LiteralPath spec/design/17-static-building.md -Destination "$Folder/spec/design/17-static-building.md"
Copy-Item -LiteralPath spec/design/18-spatial-planning.md -Destination "$Folder/spec/design/18-spatial-planning.md"
Copy-Item -LiteralPath spec/design/19-facilities.md -Destination "$Folder/spec/design/19-facilities.md"
Copy-Item -LiteralPath spec/design/20-townscape.md -Destination "$Folder/spec/design/20-townscape.md"
Copy-Item -LiteralPath spec/design/21-connections.md -Destination "$Folder/spec/design/21-connections.md"
Copy-Item -LiteralPath spec/design/22-standard.md -Destination "$Folder/spec/design/22-standard.md"
Copy-Item -LiteralPath spec/design/23-validation.md -Destination "$Folder/spec/design/23-validation.md"
$ShapelyLicenses = Get-ChildItem -Path ".venv/Lib/site-packages/shapely-*.dist-info/licenses" -Directory
Copy-Item -LiteralPath $ShapelyLicenses.FullName -Destination "$Folder/Shapely-licenses" -Recurse
Copy-Item -LiteralPath node_modules/three/LICENSE -Destination "$Folder/THREE-LICENSE.txt"
Copy-Item -LiteralPath node_modules/lucide/LICENSE -Destination "$Folder/LUCIDE-LICENSE.txt"
$Process = Start-Process -FilePath "$Folder/$Target.exe" -ArgumentList "--smoke" -WorkingDirectory $Folder -WindowStyle Hidden -PassThru
if (-not $Process.WaitForExit(165000)) { throw "Window test timeout" }
Get-Content -LiteralPath "$Folder/smoke.log"
if ($Process.ExitCode -ne 0) { throw "Window test failed" }
Write-Output "$Folder/$Target.exe"

