"""固定初始化入口，只依赖 Python 标准库；安装与业务输出分离。"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.locks import ThreadOperationLock

RUNTIME = ROOT / ".runtime"
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
LOCK = ROOT / "scripts" / "requirements-lock.txt"
INDEXES = ("https://pypi.tuna.tsinghua.edu.cn/simple", "https://mirrors.aliyun.com/pypi/simple", "https://repo.huaweicloud.com/repository/pypi/simple")
HIDDEN_PROCESS = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def background_python(executable: str | Path) -> str:
    path = Path(shutil.which(str(executable)) or executable)
    windowless = path.with_name("pythonw.exe")
    # Windows venv 的 python.exe 还是一层转发器；后台检查不经过控制台转发链。
    return str(windowless) if os.name == "nt" and windowless.is_file() else str(path)


def runtime_environment() -> dict[str, str]:
    env = dict(os.environ)
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env.update(PYTHONUTF8="1", UV_CACHE_DIR=str(RUNTIME / "cache"), UV_PYTHON_INSTALL_DIR=str(RUNTIME / "python"),
               UV_HTTP_TIMEOUT="20", UV_HTTP_RETRIES="0", UV_NO_PROGRESS="1", PIP_NO_INPUT="1")
    return env


def compatible(executable: str | Path) -> bool:
    try:
        return subprocess.run([background_python(executable), "-c", "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)"],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, env=runtime_environment(), **HIDDEN_PROCESS).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def ready() -> bool:
    if not PYTHON.is_file():
        return False
    try:
        return subprocess.run([background_python(PYTHON), "-X", "utf8", str(ROOT / "scripts" / "bootstrap_check.py")],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, env=runtime_environment(), **HIDDEN_PROCESS).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def installer(command: list[str], *, timeout: float = 180) -> bool:
    command = list(command)
    if Path(command[0]).name.lower() in {"python.exe", "pythonw.exe"}:
        command[0] = background_python(command[0])
    with (RUNTIME / "install.log").open("a", encoding="utf-8") as output:
        return subprocess.run(command, cwd=ROOT, env=runtime_environment(), stdin=subprocess.DEVNULL, stdout=output,
                              stderr=subprocess.STDOUT, timeout=timeout, **HIDDEN_PROCESS).returncode == 0


def private_uv() -> str:
    target = RUNTIME / ("uv.exe" if os.name == "nt" else "uv")
    if target.is_file():
        return str(target)
    existing = shutil.which("uv")
    if existing:
        return existing
    manifest = json.loads((ROOT / "scripts" / "bootstrap-runtime.json").read_text(encoding="utf-8"))
    arm = platform.machine().lower() in {"arm64", "aarch64"} or "ARM64" in (os.environ.get("PROCESSOR_ARCHITECTURE"), os.environ.get("PROCESSOR_ARCHITEW6432"))
    family = "win" if os.name == "nt" else sys.platform
    key = family + ("_arm64" if arm else "_amd64")
    if key not in manifest:
        raise RuntimeError("当前运行环境没有预编译工具，请使用已有 Python 3.11+ 或 uv")
    asset = manifest[key]
    download = RUNTIME / "uv.download"
    with urllib.request.urlopen(asset["url"], timeout=60) as response, download.open("wb") as output:
        shutil.copyfileobj(response, output)
    if hashlib.sha256(download.read_bytes()).hexdigest() != asset["sha256"]:
        raise RuntimeError("运行时工具下载校验失败")
    with zipfile.ZipFile(download) as package:
        names = [name for name in package.namelist() if name.endswith("/" + target.name) or name == target.name]
        if len(names) != 1:
            raise RuntimeError("运行时工具结构无效")
        target.write_bytes(package.read(names[0]))
    if os.name != "nt":
        target.chmod(0o700)
    download.unlink()
    return str(target)


def prepare() -> bool:
    if ready():
        return True
    with ThreadOperationLock(RUNTIME, "environment-init", wait_seconds=240, stale_seconds=600):
        if ready():
            return True
        uv = None
        if not PYTHON.is_file() or not compatible(PYTHON):
            candidate = os.environ.get("QINGHUI_BOOTSTRAP_PYTHON") or sys.executable
            if compatible(candidate):
                # 复用宿主解释器只创建 Skill 私有环境，不改全局依赖或强制下载更高版本。
                print(json.dumps({"stage": "environment_creating", "source": "existing_python"}), file=sys.stderr, flush=True)
                created = installer([candidate, "-m", "venv", "--without-pip", str(ROOT / ".venv")])
            else:
                print(json.dumps({"stage": "environment_creating", "source": "uv_managed_python"}), file=sys.stderr, flush=True)
                uv = private_uv()
                created = installer([uv, "venv", "--python", "3.11", str(ROOT / ".venv")])
            if not created or not compatible(PYTHON):
                raise RuntimeError("Python 3.11 环境准备失败，请检查解释器创建或运行时下载网络")
        uv = uv or shutil.which("uv")
        if not uv:
            # venv 不再隐式启动 ensurepip；显式经后台解释器准备 pip，管住其派生进程。
            if not installer([str(PYTHON), "-m", "ensurepip", "--upgrade", "--default-pip"]):
                raise RuntimeError("Skill 私有 pip 准备失败，请检查运行环境后重试")
        for attempt, index in enumerate(INDEXES, start=1):
            # 日志只报告当前安装阶段与镜像序号，不输出完整命令、个人路径或环境变量。
            print(json.dumps({"stage": "dependencies_installing", "attempt": attempt}), file=sys.stderr, flush=True)
            command = [uv, "pip", "install", "--python", str(PYTHON)] if uv else [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "--timeout", "20", "--retries", "0"]
            try:
                installed = installer(command + ["--index-url", index, "-r", str(LOCK)])
            except subprocess.TimeoutExpired:
                installed = False
            if installed and ready():
                return False
        raise RuntimeError("依赖安装失败，三个既定镜像均未完成安装，请检查网络后重试")


def main(arguments: list[str]) -> int:
    started = time.monotonic()
    try:
        if not arguments:
            raise ValueError("请指定原有 Skill 命令或 --init")
        reused = prepare()
        seconds = round(time.monotonic() - started, 3)
        print(json.dumps({"stage": "environment_ready", "seconds": seconds, "reused": reused}), file=sys.stderr, flush=True)
        if arguments == ["--init"]:
            print(json.dumps({"status": "completed", "message": "Skill 运行环境已就绪", "reused": reused, "timings": {"environmentSeconds": seconds}}, ensure_ascii=False))
            return 0
        # 申请/查询为短命令，login-wait 和生成长命令由宿主保持生命周期并读取结果。
        return subprocess.call([background_python(PYTHON), "-X", "utf8", "-m", "scripts", *arguments], cwd=ROOT, env=runtime_environment(),
                               stdin=subprocess.DEVNULL, stdout=sys.stdout, stderr=sys.stderr, **HIDDEN_PROCESS)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired, zipfile.BadZipFile) as exc:
        print(json.dumps({"stage": "environment_failed", "exceptionType": type(exc).__name__}), file=sys.stderr, flush=True)
        print(json.dumps({"status": "failed", "errorCode": "WB_ENVIRONMENT_PREPARE_FAILED", "errorMessage": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
