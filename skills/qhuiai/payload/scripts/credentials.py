from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from .settings import SKILL_ROOT


class Credentials:
    """Token 只保存在 Skill 私有 .env，不进入 SQLite、命令行和普通日志。"""

    def __init__(self, path: Optional[Path] = None):
        self.path = path or SKILL_ROOT / ".env"

    def load(self) -> dict[str, str]:
        values: dict[str, str] = {}
        if not self.path.exists():
            return values
        for raw_line in self.path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
        return values

    def tokens(self) -> tuple[str, str]:
        values = self.load()
        return values.get("QINGHUI_ACCESS_TOKEN", ""), values.get("QINGHUI_REFRESH_TOKEN", "")

    def save_tokens(self, access_token: str, refresh_token: str) -> None:
        # 维持原有地址、客户端及其他私有配置，只替换本次领取/刷新后的两项凭证。
        current = self.load()
        current["QINGHUI_ACCESS_TOKEN"] = access_token
        current["QINGHUI_REFRESH_TOKEN"] = refresh_token
        self._write(current)

    def clear_tokens(self) -> None:
        current = self.load()
        current["QINGHUI_ACCESS_TOKEN"] = ""
        current["QINGHUI_REFRESH_TOKEN"] = ""
        self._write(current)

    def _write(self, values: dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        ordered = [
            "QINGHUI_API_BASE_URL",
            "QINGHUI_WEB_BASE_URL",
            "QINGHUI_CLIENT_ID",
            "QINGHUI_ACCESS_TOKEN",
            "QINGHUI_REFRESH_TOKEN",
        ]
        keys = ordered + sorted(key for key in values if key not in ordered)
        # 发布包不携带 .env；首次登录只写已有键，避免空地址覆盖 Settings 默认值。
        text = "\n".join(f"{key}={values[key]}" for key in keys if key in values) + "\n"
        temp.write_text(text, encoding="utf-8")
        if os.name != "nt":
            # 原子替换前先限制临时文件权限，避免替换完成后出现短暂可读窗口。
            temp.chmod(0o600)
        os.replace(temp, self.path)
