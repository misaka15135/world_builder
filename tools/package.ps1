$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
npm.cmd run build
if ($LASTEXITCODE -ne 0) { throw "UI build failed" }
.venv/Scripts/python.exe -X utf8 -m tools.api_contract --check
if ($LASTEXITCODE -ne 0) { throw "Outdated browser contract" }
.venv/Scripts/python.exe -X utf8 -m tools.check_trace
if ($LASTEXITCODE -ne 0) { throw "Broken requirement trace" }
.venv/Scripts/python.exe -X utf8 -m tools.edition.check --check
if ($LASTEXITCODE -ne 0) { throw "Broken studio requirement trace" }
.\.venv\Scripts\python.exe -X utf8 -c "from pathlib import Path; from wb.application.projects import EXAMPLES; assert all((Path('examples') / folder / 'scene.wir.json').is_file() for _, folder in EXAMPLES.values())"
if ($LASTEXITCODE -ne 0) { throw "Missing built-in example" }
$Version = .venv/Scripts/python.exe -c "from wb import VERSION; print(VERSION)"
if ($LASTEXITCODE -ne 0 -or $Version -notmatch '^C[0-9]+[.][0-9]+$') { throw "Invalid release version" }
$Target = "WorldBuilder-$Version"
if (Test-Path -LiteralPath "dist/$Target") {
    $Target = $Target + "-" + (Get-Date -Format yyyyMMdd-HHmmss)
}
.venv/Scripts/python.exe -m PyInstaller --log-level WARN --windowed --onedir --noupx --name $Target --specpath build --paths . --add-data "../ui:ui" --add-data "../examples/lab:examples/lab" --add-data "../examples/experience:examples/experience" --add-data "../examples/parametric/Aster/WIR:examples/parametric/Aster/WIR" --add-data "../examples/parametric/Porto/WIR:examples/parametric/Porto/WIR" --add-data "../examples/composed/inside/WIR:examples/composed/inside/WIR" --add-data "../examples/composed/outside/WIR:examples/composed/outside/WIR" --add-data "../examples/architecture/WIR:examples/architecture/WIR" --add-data "../examples/architecture/Exterior:examples/architecture/Exterior" --add-data "../examples/landscape/WIR:examples/landscape/WIR" --add-data "../examples/components/WIR:examples/components/WIR" --add-data "../examples/density/山脊夜都/WIR:examples/density/山脊夜都/WIR" --add-data "../examples/density/双岸山城/WIR:examples/density/双岸山城/WIR" --add-data "../examples/highland/立交山城/WIR:examples/highland/立交山城/WIR" --add-data "../examples/highland/沿山小镇/WIR:examples/highland/沿山小镇/WIR" --add-data "../examples/terrain/河谷夜城/WIR:examples/terrain/河谷夜城/WIR" --add-data "../examples/terrain/山镇/WIR:examples/terrain/山镇/WIR" --add-data "../examples/urban/夜城/WIR:examples/urban/夜城/WIR" --add-data "../examples/urban/小镇/WIR:examples/urban/小镇/WIR" --add-data "../wb/blender_job.py:wb" --hidden-import win32cred --hidden-import win32timezone --hidden-import uvicorn.loops.asyncio --hidden-import uvicorn.lifespan.off --hidden-import uvicorn.protocols.http.h11_impl launcher.py
if ($LASTEXITCODE -ne 0) { throw "Packaging failed" }
$Folder = (Resolve-Path "dist/$Target").Path
# Conda and other applications on PATH may offer incompatible OpenSSL DLLs.
$OpenSSL = .venv/Scripts/python.exe -c "import sys;from pathlib import Path;print(Path(sys.base_prefix)/'Library/bin')"
if (Test-Path -LiteralPath "$OpenSSL/libssl-3-x64.dll") {
    foreach ($Dll in @("libssl-3-x64.dll","libcrypto-3-x64.dll")) {
        Copy-Item -LiteralPath "$OpenSSL/$Dll" -Destination "$Folder/_internal/$Dll"
    }
}
$Handbook = Get-Content -LiteralPath spec/process/delivery.md -Encoding UTF8 -Raw
$Handbook.Replace("](../edition/README.md)", "](spec/edition/README.md)").Replace("](../studio/operations.md)", "](spec/studio/operations.md)").Replace("](volumes-c2-119.md)", "](spec/process/volumes-c2-119.md)").Replace("](grounds-c2-118.md)", "](spec/process/grounds-c2-118.md)").Replace("](map-program-c2-117.md)", "](spec/process/map-program-c2-117.md)").Replace("](daylight-c2-116.md)", "](spec/process/daylight-c2-116.md)").Replace("](interiors-c2-115.md)", "](spec/process/interiors-c2-115.md)").Replace("](game-map-c2-114.md)", "](spec/process/game-map-c2-114.md)").Replace("](maintenance.md)", "](spec/process/maintenance.md)").Replace("](acceptance.md)", "](spec/process/acceptance.md)") |
    Set-Content -LiteralPath "$Folder/README.md" -Encoding UTF8
Copy-Item -LiteralPath "requirements.txt","requirements-dev.txt","constraints-windows.txt","package.json","package-lock.json" -Destination $Folder
Copy-Item -LiteralPath spec -Destination "$Folder/spec" -Recurse
$ShapelyLicenses = Get-ChildItem -Path ".venv/Lib/site-packages/shapely-*.dist-info/licenses" -Directory
Copy-Item -LiteralPath $ShapelyLicenses.FullName -Destination "$Folder/Shapely-licenses" -Recurse
$OrjsonLicenses = Get-ChildItem -Path ".venv/Lib/site-packages/orjson-*.dist-info/licenses" -Directory
Copy-Item -LiteralPath $OrjsonLicenses.FullName -Destination "$Folder/orjson-licenses" -Recurse
Copy-Item -LiteralPath node_modules/three/LICENSE -Destination "$Folder/THREE-LICENSE.txt"
Copy-Item -LiteralPath node_modules/lucide/LICENSE -Destination "$Folder/LUCIDE-LICENSE.txt"
$Process = Start-Process -FilePath "$Folder/$Target.exe" -ArgumentList "--smoke" -WorkingDirectory $Folder -WindowStyle Hidden -PassThru
if (-not $Process.WaitForExit(300000)) { throw "Window test timeout" }
Get-Content -LiteralPath "$Folder/smoke.log"
if ($Process.ExitCode -ne 0) { throw "Window test failed" }
Write-Output "$Folder/$Target.exe"

