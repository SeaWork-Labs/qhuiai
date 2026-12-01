"""只定位浏览器程序，不读取浏览器账号、Cookie 或个人资料。"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import webbrowser

from .settings import SKILL_ROOT


PREFERENCE_FILE = SKILL_ROOT / ".auth" / "browser.json"


def _command_executable(command: str) -> str:
    argc = ctypes.c_int()
    shell = ctypes.WinDLL("shell32", use_last_error=True)
    shell.CommandLineToArgvW.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int)]
    shell.CommandLineToArgvW.restype = ctypes.POINTER(ctypes.c_wchar_p)
    argv = shell.CommandLineToArgvW(command, ctypes.byref(argc))
    if not argv:
        return ""
    try:
        return argv[0] if argc.value else ""
    finally:
        kernel = ctypes.WinDLL("kernel32")
        kernel.LocalFree.argtypes = [ctypes.c_void_p]
        kernel.LocalFree(argv)


def installed_browsers() -> list[dict]:
    found: dict[str, dict] = {}
    if sys.platform == "win32":
        import winreg

        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\Clients\StartMenuInternet", 0, winreg.KEY_READ | view) as key:
                        for index in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                with winreg.OpenKey(key, winreg.EnumKey(key, index)) as app:
                                    label = str(winreg.QueryValue(app, None))
                                    executable = _command_executable(winreg.QueryValue(app, r"shell\open\command"))
                                path = Path(executable)
                                if path.is_file() and path.suffix.lower() == ".exe":
                                    name = path.name.lower()
                                    browser_id = {"chrome.exe": "chrome", "msedge.exe": "edge", "firefox.exe": "firefox"}.get(name)
                                    browser_id = browser_id or "browser-" + hashlib.sha256(str(path).lower().encode()).hexdigest()[:12]
                                    found[browser_id] = {"id": browser_id, "name": label, "executable": str(path)}
                            except OSError:
                                continue
                except OSError:
                    continue
    elif sys.platform == "darwin":
        names = {"Google Chrome.app": "chrome", "Microsoft Edge.app": "edge", "Firefox.app": "firefox", "Safari.app": "safari",
                 "Brave Browser.app": "brave", "Arc.app": "arc", "Opera.app": "opera", "Vivaldi.app": "vivaldi", "QQBrowser.app": "qq"}
        for directory in (Path.home() / "Applications", Path("/Applications"), Path("/System/Applications")):
            if not directory.is_dir():
                continue
            for path in directory.iterdir():
                if path.name in names and path.is_dir():
                    browser_id = names[path.name]
                    found.setdefault(browser_id, {"id": browser_id, "name": path.stem, "executable": str(path), "command": ["/usr/bin/open", "-a", str(path)]})
    return list(found.values())


def browser_options() -> dict:
    options = [{"id": row["id"], "name": row["name"]} for row in installed_browsers()]
    options.extend([{"id": "default", "name": "系统默认浏览器"}, {"id": "manual", "name": "在常用浏览器中手动打开"}])
    return {"status": "completed", "browsers": options, "preferredBrowser": preferred_browser(),
            "question": "你之前用哪个浏览器登录过当前清绘环境？请选择那个浏览器；没有登录过或不确定也可以继续",
            "selectionHint": "优先选择用户已登录清绘的常用浏览器；无法读取或判断登录态，不固定推荐系统默认或某个品牌"}


def preferred_browser() -> str | None:
    try:
        value = json.loads(PREFERENCE_FILE.read_text(encoding="utf-8"))["browser"]
        return value if isinstance(value, str) and value else None
    except FileNotFoundError:
        return None


def open_authorization(url: str, browser: str) -> bool:
    if browser == "manual":
        opened = False
    elif browser == "default":
        opened = webbrowser.open_new_tab(url)
    else:
        row = next((row for row in installed_browsers() if row["id"] == browser), None)
        if row is None:
            raise ValueError("所选浏览器未找到，请重新选择或手动打开授权链接")
        # 使用原浏览器普通窗口，不指定新 profile、无痕或自动化配置。
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        command = [*row.get("command", [row["executable"]]), url]
        subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True, creationflags=flags)
        opened = True
    PREFERENCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    PREFERENCE_FILE.write_text(json.dumps({"browser": browser}), encoding="utf-8")
    return bool(opened)
