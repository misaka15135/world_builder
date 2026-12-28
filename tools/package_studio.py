"""Build the Windows Studio console host with packaged web assets and examples."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from wb import VERSION
from wb.application.projects import EXAMPLES

from .release_archive import ROOT, archive, files

NAME = f"WorldBuilder-{VERSION}-studio-win64"
HOST = ROOT / "dist" / NAME
EXE = "WorldBuilderStudio"


def build():
    if HOST.exists():
        raise FileExistsError(HOST)
    subprocess.run(["npm.cmd", "run", "build"], cwd=ROOT, check=True)
    for mod in ("api_contract", "edition.check"):
        subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "tools." + mod, "--check"],
            check=True,
            cwd=ROOT,
        )
    stage = ROOT / "build" / NAME
    stage.mkdir(parents=True, exist_ok=True)
    entry = stage / "studio_main.py"
    entry.write_text(
        "from wb.studio_server import main\nif __name__ == '__main__': main()\n",
        encoding="utf-8",
    )
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--console",
        "--onedir",
        "--noupx",
        "--log-level",
        "WARN",
        "--paths",
        str(ROOT),
        "--specpath",
        str(stage),
        "--workpath",
        str(stage / "artifacts"),
        "--distpath",
        str(stage / "release"),
        "--name",
        EXE,
    ]
    for path in (
        "ui",
        "wb/blender_job.py",
        *["examples/" + p for _, p in EXAMPLES.values()],
    ):
        dest = "wb" if path == "wb/blender_job.py" else path
        args.extend(["--add-data", str(ROOT / path) + ":" + dest])
    for mod in (
        "win32cred",
        "win32timezone",
        "uvicorn.loops.asyncio",
        "uvicorn.lifespan.off",
        "uvicorn.protocols.http.h11_impl",
    ):
        args.extend(["--hidden-import", mod])
    subprocess.run([*args, str(entry)], check=True, cwd=ROOT)
    shutil.copytree(stage / "release" / EXE, HOST)
    for dll in ("libssl-3-x64.dll", "libcrypto-3-x64.dll"):
        lib = Path(sys.base_prefix) / "Library" / "bin" / dll
        if lib.exists():
            shutil.copyfile(lib, HOST / "_internal" / dll)
    shutil.copytree(
        ROOT / "spec" / "fixture-stock-v1", HOST / "spec" / "fixture-stock-v1"
    )
    for name in ("shapely", "orjson"):
        directory = next(
            (Path(sys.prefix) / "Lib/site-packages").glob(
                name + "-*.dist-info/licenses"
            )
        )
        shutil.copytree(directory, HOST / (name + "-licenses"))
    for name in ("three", "lucide"):
        shutil.copyfile(
            ROOT / "node_modules" / name / "LICENSE",
            HOST / (name.upper() + "-LICENSE.txt"),
        )
    for filename in (
        "requirements.txt",
        "constraints-windows.txt",
        "package-lock.json",
    ):
        shutil.copyfile(ROOT / filename, HOST / filename)
    for _, path in EXAMPLES.values():
        assert (HOST / "_internal/examples" / path / "scene.wir.json").is_file(), path
    print(HOST, flush=True)


def distribute():
    for path in ("operations.md", "openapi.json"):
        shutil.copyfile(ROOT / "spec" / "studio" / path, HOST / path)
    shutil.copyfile(Path(__file__), HOST / "build_recipe.py")
    (HOST / "开始使用.txt").write_text(
        f"""World Builder Studio {VERSION} · 工作室服务器 · Windows x64
WIR-C2，右手 ENU，米、弧度。GLB、OBJ 为静态派生成果。

完整解压。在本目录打开 PowerShell，首次使用先创建账号，输入两次密码。
.\\WorldBuilderStudio.exe add-user Lin

本机试用
.\\WorldBuilderStudio.exe serve
打开 http://127.0.0.1:8443/ 。回环试用只在本人电脑可访问。用 Ctrl+C 停止。

局域网示例（替换成服务器实际 IPv4 与受信任且名称匹配的证书、私钥路径）
.\\WorldBuilderStudio.exe serve --host 192.168.1.50 --port 8443 --cert .\\chain.pem --key .\\key.pem
在成员浏览器打开 https://192.168.1.50:8443/ 。不要忽略证书错误。
只允许可信工作室成员接入。所有项目和资源对全部成员可见，个人凭据由服务端隔离。
服务根默认为 %LOCALAPPDATA%\\WorldBuilderStudio，与桌面工程相互独立。
在服务停止时用 add-user、disable-user 或 reset-password 管理成员。
运行 .\\WorldBuilderStudio.exe serve --help 查看 --assets、--blender、--allow-model 等参数。
配置模型时使用本人的服务域与有效凭据。真实模型请求可能产生费用。
安装 Blender、挂载可信只读库与创建受信任证书由主机管理员按需要完成。

详见 operations.md 的部署与维护。该文档同时介绍源码方式，使用本包时将其中的
python -m wb.studio_server 替换成 .\\WorldBuilderStudio.exe，省略源码依赖安装。
build_recipe.py 为源码仓库 tools/package_studio.py 的构建副本，普通使用无需执行。
""",
        encoding="utf-8-sig",
    )
    target = HOST.parent / (NAME + ".zip")
    archive(HOST, files(HOST), target, NAME)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--archive", action="store_true", help="Archive the verified console host"
    )
    args = parser.parse_args()
    if args.archive:
        distribute()
    else:
        build()
