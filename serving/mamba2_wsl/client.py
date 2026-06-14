from __future__ import annotations

import json
import os
from pathlib import Path
import shlex
import socket
import subprocess
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def wsl_executable() -> str:
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    for candidate in (
        windir / "System32" / "wsl.exe",
        windir / "Sysnative" / "wsl.exe",
        Path("wsl.exe"),
    ):
        if candidate.name == "wsl.exe" and (candidate.parent == Path(".") or candidate.exists()):
            return str(candidate)
    return "wsl.exe"


def windows_path_to_wsl(path: str | Path) -> str:
    raw = str(Path(path).resolve())
    if len(raw) >= 3 and raw[1:3] == ":\\":
        drive = raw[0].lower()
        rest = raw[3:].replace("\\", "/")
        return f"/mnt/{drive}/{rest}"
    return raw.replace("\\", "/")


class Mamba2BridgeClient:
    service_label = "Mamba-2 WSL"
    service_name = "mamba2_wsl_bridge"
    service_module = "serving.mamba2_wsl.server"
    launcher_pattern = "serving.mamba2_wsl.server"
    start_lock_prefix = "mamba2_bridge"

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8765,
        distro: str = "Ubuntu-24.04",
        venv_path: str = "~/.venvs/mamba2_bot",
        workspace: str | Path | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        self.host = str(host or "127.0.0.1")
        self.port = int(port or 8765)
        self.distro = str(distro or "Ubuntu-24.04")
        self.venv_path = str(venv_path or "~/.venvs/mamba2_bot")
        self.workspace = Path(workspace or Path.cwd()).resolve()
        self.timeout_seconds = float(timeout_seconds or 3.0)

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def health(self, *, timeout_seconds: float | None = None) -> dict[str, Any]:
        return self._request("GET", "/health", timeout_seconds=timeout_seconds)

    def predict(self, series: Any) -> dict[str, Any]:
        return self._request("POST", "/predict", {"series": series})

    def train_trading_model(
        self,
        *,
        csv_path: str | Path,
        artifact_path: str | Path,
        feature_columns: list[str],
        target_column: str = "mamba2_target",
        max_windows: int = 30000,
        sequence_length: int = 96,
        epochs: int = 4,
        batch_size: int = 64,
        learning_rate: float = 0.0007,
        d_model: int = 128,
        resume: bool = False,
        timeout_seconds: float = 3600.0,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/train_trading",
            {
                "csv_path": windows_path_to_wsl(csv_path),
                "artifact_path": windows_path_to_wsl(artifact_path),
                "feature_columns": list(feature_columns),
                "target_column": target_column,
                "max_windows": int(max_windows),
                "sequence_length": int(sequence_length),
                "epochs": int(epochs),
                "batch_size": int(batch_size),
                "learning_rate": float(learning_rate),
                "d_model": int(d_model),
                "resume": bool(resume),
            },
            timeout_seconds=timeout_seconds,
        )

    def load_trading_model(self, artifact_path: str | Path, timeout_seconds: float = 120.0) -> dict[str, Any]:
        return self._request(
            "POST",
            "/load_trading",
            {"artifact_path": windows_path_to_wsl(artifact_path)},
            timeout_seconds=timeout_seconds,
        )

    def predict_trading_csv(
        self,
        *,
        csv_path: str | Path,
        artifact_path: str | Path,
        timeout_seconds: float = 180.0,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/predict_trading",
            {
                "csv_path": windows_path_to_wsl(csv_path),
                "artifact_path": windows_path_to_wsl(artifact_path),
            },
            timeout_seconds=timeout_seconds,
        )

    def stop(self) -> dict[str, Any]:
        return self._request("POST", "/shutdown", {})

    def _port_accepts_connections(self, *, timeout_seconds: float = 0.5) -> bool:
        probe_timeout = max(0.05, min(float(timeout_seconds or 0.5), 2.0))
        try:
            with socket.create_connection((self.host, self.port), timeout=probe_timeout):
                return True
        except OSError:
            return False

    def _launcher_process_count(self) -> int:
        if os.name != "nt":
            return 0
        port_pattern = f"--port {self.port}"
        ps_script = (
            "$ErrorActionPreference='SilentlyContinue'; "
            "Get-CimInstance Win32_Process | "
            f"Where-Object {{ $_.Name -eq 'wsl.exe' -and $_.CommandLine -like '*{self.launcher_pattern}*' "
            f"-and $_.CommandLine -like '*{port_pattern}*' }} | "
            "Measure-Object | Select-Object -ExpandProperty Count"
        )
        try:
            completed = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps_script],
                cwd=str(self.workspace),
                capture_output=True,
                text=True,
                timeout=2.5,
                creationflags=NO_WINDOW,
                check=False,
            )
            if completed.returncode != 0:
                return 0
            return max(0, int(str(completed.stdout or "0").strip() or "0"))
        except Exception:
            return 0

    def _terminate_stale_bridge_processes(self, *, wait_seconds: float = 4.0) -> dict[str, Any]:
        """Stop only this bridge module on this configured port.

        The bridge can leave a listening socket that accepts TCP but never answers
        /health after a long CUDA/WSL training call. Treat that as stale and clear
        the exact module/port before retrying; do not kill generic WSL processes.
        """

        result: dict[str, Any] = {"attempted": False, "terminated": False}
        pattern = f"{self.service_module}.*--port {self.port}"
        if os.name == "nt":
            command = [
                wsl_executable(),
                "-d",
                self.distro,
                "bash",
                "-lc",
                f"pkill -f '{pattern}' || true",
            ]
        else:
            command = ["bash", "-lc", f"pkill -f '{pattern}' || true"]
        try:
            result["attempted"] = True
            subprocess.run(
                command,
                cwd=str(self.workspace),
                capture_output=True,
                text=True,
                timeout=max(2.0, float(wait_seconds)),
                creationflags=NO_WINDOW if os.name == "nt" else 0,
                check=False,
            )
            deadline = time.time() + max(0.5, float(wait_seconds))
            while time.time() < deadline:
                if not self._port_accepts_connections(timeout_seconds=0.25):
                    result["terminated"] = True
                    return result
                time.sleep(0.25)
            result["terminated"] = not self._port_accepts_connections(timeout_seconds=0.25)
            return result
        except Exception as exc:
            result["error"] = str(exc)
            return result

    def _wait_for_existing_launcher(self, *, wait_seconds: float) -> dict[str, Any] | None:
        deadline = time.time() + max(0.5, float(wait_seconds))
        saw_launcher = False
        while time.time() < deadline:
            if self.is_running(timeout_seconds=1.25):
                return {"ok": True, "already_running": True, "health": self.health(), "launcher": "existing"}
            if self._launcher_process_count() > 0:
                saw_launcher = True
                time.sleep(0.4)
                continue
            break
        if saw_launcher:
            return {
                "ok": False,
                "started": False,
                "error": f"Existing {self.service_label} bridge launcher detected on port {self.port}, but health is not ready yet.",
                "launcher": "existing_not_ready",
            }
        return None

    def _venv_start_candidates(self) -> list[str]:
        candidates = [str(self.venv_path or "").strip() or "~/.venvs/mamba2_bot"]
        if self.service_name == "mamba3_linux_bridge":
            candidates.append("~/.venvs/mamba2_bot")
        deduped: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            key = candidate.replace("\\", "/").rstrip("/")
            if key and key not in seen:
                seen.add(key)
                deduped.append(candidate)
        return deduped

    @staticmethod
    def _venv_shell_path(venv_path: str) -> str:
        venv = str(venv_path or "").replace("\\", "/").rstrip("/")
        if venv.startswith("~/"):
            venv = "$HOME/" + venv[2:]
        return venv

    @staticmethod
    def _shell_path_arg(path: str) -> str:
        return f'"{path}"' if str(path).startswith("$HOME/") else shlex.quote(str(path))

    def _venv_python_available(self, venv_path: str) -> dict[str, Any]:
        venv = self._venv_shell_path(venv_path)
        python_path = f"{venv}/bin/python"
        python_arg = self._shell_path_arg(python_path)
        shell = f"test -x {python_arg} && {python_arg} --version"
        command = [wsl_executable(), "-d", self.distro, "bash", "-lc", shell] if os.name == "nt" else ["bash", "-lc", shell]
        try:
            completed = subprocess.run(
                command,
                cwd=str(self.workspace),
                capture_output=True,
                text=True,
                timeout=6.0,
                creationflags=NO_WINDOW if os.name == "nt" else 0,
                check=False,
            )
            return {
                "ok": completed.returncode == 0,
                "venv_path": venv_path,
                "stdout": str(completed.stdout or "").strip(),
                "stderr": str(completed.stderr or "").strip(),
                "returncode": int(completed.returncode or 0),
            }
        except Exception as exc:
            return {"ok": False, "venv_path": venv_path, "error": str(exc)}

    def start(self, wait_seconds: float = 8.0) -> dict[str, Any]:
        if self.is_running(timeout_seconds=1.25):
            return {"ok": True, "already_running": True, "health": self.health()}
        if self._port_accepts_connections(timeout_seconds=0.75):
            try:
                return {"ok": True, "already_running": True, "health": self.health(timeout_seconds=2.0)}
            except Exception as exc:
                cleanup = self._terminate_stale_bridge_processes(wait_seconds=4.0)
                if self._port_accepts_connections(timeout_seconds=0.5):
                    return {
                        "ok": False,
                        "started": False,
                        "error": f"Bridge port {self.port} is already occupied but health is not ready: {exc}",
                        "cleanup": cleanup,
                    }
        existing = self._wait_for_existing_launcher(wait_seconds=min(float(wait_seconds), 8.0))
        if existing is not None:
            if existing.get("launcher") == "existing_not_ready":
                cleanup = self._terminate_stale_bridge_processes(wait_seconds=4.0)
                if not self._port_accepts_connections(timeout_seconds=0.5):
                    existing = None
                else:
                    existing["cleanup"] = cleanup
                    return existing
            if existing is not None:
                return existing
        lock_dir = self.workspace / ".runtime"
        lock_dir.mkdir(parents=True, exist_ok=True)
        lock_path = lock_dir / f"{self.start_lock_prefix}_{self.port}.start.lock"
        deadline = time.time() + float(wait_seconds)
        lock_fd: int | None = None
        while True:
            try:
                lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(lock_fd, str(os.getpid()).encode("utf-8"))
                break
            except FileExistsError:
                if self.is_running(timeout_seconds=1.25):
                    return {"ok": True, "already_running": True, "health": self.health(), "start_lock": "observed"}
                if self._port_accepts_connections(timeout_seconds=0.5):
                    return {
                        "ok": False,
                        "started": False,
                        "error": f"Bridge start is already in progress on port {self.port}.",
                    }
                try:
                    stale_seconds = time.time() - lock_path.stat().st_mtime
                except OSError:
                    stale_seconds = 0.0
                if stale_seconds > 60:
                    try:
                        lock_path.unlink()
                        continue
                    except OSError:
                        pass
                if time.time() >= deadline:
                    return {"ok": False, "started": False, "error": "Bridge start is already in progress."}
                time.sleep(0.25)
        bind_host = "0.0.0.0" if self.host in {"127.0.0.1", "localhost"} else self.host
        try:
            if self.is_running(timeout_seconds=1.25):
                return {"ok": True, "already_running": True, "health": self.health()}
            if self._port_accepts_connections(timeout_seconds=0.5):
                return {
                    "ok": False,
                    "started": False,
                    "error": f"Bridge port {self.port} is already occupied before launch.",
                }
            last_error = ""
            launch_attempts: list[dict[str, Any]] = []
            startup_log_dir = self.workspace / ".runtime" / "bridge_startup"
            startup_log_dir.mkdir(parents=True, exist_ok=True)
            workspace_wsl = windows_path_to_wsl(self.workspace)
            for venv_path in self._venv_start_candidates():
                venv_check = self._venv_python_available(venv_path)
                if not bool(venv_check.get("ok", False)):
                    launch_attempts.append({"venv_path": venv_path, "skipped": True, "venv_check": venv_check})
                    last_error = f"{self.service_label} Python venv is not executable: {venv_path}"
                    continue
                venv = self._venv_shell_path(venv_path)
                venv_source = f'"{venv}/bin/activate"' if venv.startswith("$HOME/") else shlex.quote(f"{venv}/bin/activate")
                shell = (
                    "set -e; "
                    f"cd {shlex.quote(workspace_wsl)}; "
                    f"source {venv_source}; "
                    "export PYTHONUNBUFFERED=1; "
                    "export PYTHONPATH=\"$PWD:${PYTHONPATH:-}\"; "
                    f"python -m {self.service_module} --host {shlex.quote(bind_host)} --port {self.port}"
                )
                log_path = startup_log_dir / f"{self.start_lock_prefix}_{self.port}_{int(time.time())}.log"
                command = [wsl_executable(), "-d", self.distro, "bash", "-lc", shell]
                with log_path.open("a", encoding="utf-8", errors="replace") as log_file:
                    process = subprocess.Popen(
                        command,
                        cwd=str(self.workspace),
                        stdout=log_file,
                        stderr=subprocess.STDOUT,
                        creationflags=NO_WINDOW,
                    )
                launch_attempt = {"venv_path": venv_path, "pid": process.pid, "startup_log_path": str(log_path.resolve())}
                launch_attempts.append(launch_attempt)
                while time.time() < deadline:
                    time.sleep(0.35)
                    if process.poll() is not None and not self._port_accepts_connections(timeout_seconds=0.25):
                        launch_attempt["returncode"] = int(process.returncode or 0)
                        try:
                            tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-20:]
                            launch_attempt["startup_log_tail"] = tail
                        except Exception:
                            pass
                        last_error = f"{self.service_label} bridge launcher exited before health was ready."
                        break
                    try:
                        return {
                            "ok": True,
                            "started": True,
                            "venv_path": venv_path,
                            "startup_log_path": str(log_path.resolve()),
                            "health": self.health(),
                        }
                    except Exception as exc:
                        last_error = str(exc)
                if self.is_running(timeout_seconds=1.25):
                    return {
                        "ok": True,
                        "started": True,
                        "venv_path": venv_path,
                        "startup_log_path": str(log_path.resolve()),
                        "health": self.health(),
                    }
            return {
                "ok": False,
                "started": False,
                "error": last_error or "Bridge did not answer before timeout.",
                "launch_attempts": launch_attempts,
            }
        finally:
            if lock_fd is not None:
                try:
                    os.close(lock_fd)
                except OSError:
                    pass
            try:
                lock_path.unlink()
            except OSError:
                pass

    def is_running(self, *, timeout_seconds: float = 0.35) -> bool:
        probe_timeout = max(0.05, min(float(timeout_seconds or 0.35), 2.0))
        try:
            with socket.create_connection((self.host, self.port), timeout=probe_timeout):
                pass
        except OSError:
            return False
        try:
            health = self.health(timeout_seconds=probe_timeout)
        except Exception:
            return False
        return bool(health.get("ready") or health.get("service") == self.service_name)

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=float(timeout_seconds or self.timeout_seconds)) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as exc:
            try:
                body = exc.read().decode("utf-8", errors="replace")
            except Exception:
                body = ""
            raise RuntimeError(f"{self.service_label} bridge returned HTTP {exc.code} at {self.base_url}: {body or exc.reason}") from exc
        except (URLError, TimeoutError) as exc:
            raise RuntimeError(f"{self.service_label} bridge is not reachable at {self.base_url}: {exc}") from exc
        return json.loads(raw or "{}")
