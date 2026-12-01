"""初始化自检仅用标准库；不导入可能尚未安装的业务模块。"""
import importlib.metadata
from pathlib import Path
import sys


def ready() -> bool:
    if sys.version_info < (3, 11):
        return False
    rows = (Path(__file__).parent / "requirements-lock.txt").read_text(encoding="utf-8").splitlines()
    try:
        for row in rows:
            if row.strip() and not row.startswith("#"):
                name, version = row.strip().split("==")
                if importlib.metadata.version(name) != version:
                    return False
        import httpx
        import pydantic
    except (ImportError, importlib.metadata.PackageNotFoundError):
        return False
    return True


if __name__ == "__main__":
    raise SystemExit(0 if ready() else 1)
