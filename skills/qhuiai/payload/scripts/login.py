from __future__ import annotations

from .credentials import Credentials
from .settings import Settings


class LoginError(RuntimeError):
    pass


def browser_login(settings: Settings, credentials: Credentials) -> dict[str, object]:
    """保留模块调用入口，统一进入设备码授权，不再启动本机回调。"""
    from .auth import start_login

    return start_login(settings, credentials)
