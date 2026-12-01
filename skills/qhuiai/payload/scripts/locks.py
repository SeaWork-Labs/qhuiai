from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path


class ThreadOperationBusyError(RuntimeError):
    pass


class ThreadOperationLock:
    """按 WorkBuddy 会话串行化真实生成，避免并发覆盖活跃会话映射。

    锁文件使用原子 ``O_EXCL`` 创建，可在多个 Skill 进程之间生效。正常退出会删除；
    异常遗留且超过上游长请求超时时间的锁会被视为过期，不永久阻塞后续任务。
    """

    def __init__(
        self,
        directory: Path,
        thread_id: str,
        *,
        wait_seconds: float,
        stale_seconds: float,
    ):
        digest = hashlib.sha256(thread_id.encode("utf-8")).hexdigest()
        self.path = directory / f"{digest}.lock"
        self.wait_seconds = max(float(wait_seconds), 1.0)
        self.stale_seconds = max(float(stale_seconds), 60.0)
        self._owned = False

    @staticmethod
    def _process_is_running(pid: int) -> bool:
        if pid <= 0:
            return False
        if os.name == "nt":
            # Windows 的 os.kill(pid, 0) 并不是 POSIX 式存活探测，可能调用
            # TerminateProcess，因此使用只读进程句柄检查，绝不向目标发信号。
            import ctypes

            process_query_limited_information = 0x1000
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            handle = kernel32.OpenProcess(
                process_query_limited_information,
                False,
                pid,
            )
            if handle:
                kernel32.CloseHandle(handle)
                return True
            # ERROR_ACCESS_DENIED 表示进程存在但无查询权限，也应视为存活。
            return ctypes.get_last_error() == 5
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def _owner_process_is_running(self) -> bool:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            pid_line = next(line for line in lines if line.startswith("pid="))
            return self._process_is_running(int(pid_line.split("=", 1)[1]))
        except (FileNotFoundError, StopIteration, TypeError, ValueError, OSError):
            # 无法确认持有者时保守等待超时，避免误删仍在使用的锁。
            return True

    def __enter__(self) -> "ThreadOperationLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + self.wait_seconds
        while True:
            try:
                descriptor = os.open(
                    self.path,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                )
                with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                    stream.write(f"pid={os.getpid()}\ncreatedAt={time.time()}\n")
                self._owned = True
                return self
            except FileExistsError:
                try:
                    age = time.time() - self.path.stat().st_mtime
                    if not self._owner_process_is_running() or age > self.stale_seconds:
                        self.path.unlink(missing_ok=True)
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() >= deadline:
                    raise ThreadOperationBusyError(
                        "同一 WorkBuddy 会话已有清绘生成任务正在执行"
                    )
                time.sleep(0.2)

    def __exit__(self, _exc_type, _exc, _traceback) -> None:
        if self._owned:
            self.path.unlink(missing_ok=True)
            self._owned = False
