# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

"""SoftTunes — host WebView2 (UI HTML, pont PowerShell JSON + progression %). Repo/build: Opti."""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import trusted_env

# Before webview (.NET, OpenSSL): variables any program of the session can set must not choose
# what this administrator process loads.
trusted_env.apply()

import webview

from fps_worker_manager import FpsWorkerManager
from fps_overlay import FpsOverlay
from release_notice import check_latest, open_release_url
from about_support import (
    about_local_paths,
    assert_safe_user_path,
    get_update_check_pref,
    is_github_update_check_enabled,
    open_support_url as open_support_url_safe,
    list_crypto_donations as list_crypto_donations_safe,
    copy_crypto_address as copy_crypto_address_safe,
    set_github_update_check,
    set_suite_language as write_suite_language,
    softtunes_data_dir,
    user_settings_path,
)
import shell_open
import test_build
import webview_profile
from webview_guard import apply_webview_settings, bridge_guard_active, install_bridge_guard, install_ui_guard
from window_chrome import WindowChromeMixin, create_tool_window
from confirm_gate import ConfirmGate

def app_dir() -> Path:
    """Folder next to SoftTunes.exe (install / portable location)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent

def resource_dir() -> Path:
    """Bundled runtime (api / modules / bin / ui): the _internal folder when frozen."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", app_dir()))
    return Path(__file__).resolve().parent.parent

def data_dir() -> Path:
    """Writable user data, under %LOCALAPPDATA%\\SoftTunes."""
    dest = softtunes_data_dir()
    assert_safe_user_path(dest / "logs")
    (dest / "logs").mkdir(parents=True, exist_ok=True)
    return dest

def ui_dir() -> Path:
    """The page that gets the admin bridge: only the bundled copy once built."""
    return resource_dir() / "ui"


def webview_storage_dir() -> Path:
    """WebView2 profile folder, chosen by the real elevation of this process.

    WebView2 de-elevates its own processes, so it cannot write in Program Files.
    Elevated (the installed app always is): %ProgramData%\\Mr-Aurevo-X\\SoftTunes\\
    WebView2\\<SID>, in folders only administrators control (webview_profile).
    Not elevated (run from source): %LOCALAPPDATA%\\SoftTunes\\WebView2.
    Never the program folder, never %TEMP%. Raises webview_profile.ProfileFolderError
    or OSError when the folder cannot be used safely.
    """
    if is_admin():
        return webview_profile.elevated_profile_dir()
    folder = softtunes_data_dir() / "WebView2"
    assert_safe_user_path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if _is_reparse_point(folder):
        raise OSError(f"WebView2 folder is a junction or link: {folder}")
    return folder


def _is_reparse_point(path: Path) -> bool:
    try:
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return True
    return path.is_symlink() or bool(attrs & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT


def keep_profile_on_close(edgechromium: Any) -> bool:
    """Turn off pywebview's profile cleanup when elevated.

    In private mode pywebview deletes the profile folder with shutil.rmtree when the
    window closes. Elevated, that delete would run as admin inside a folder the user
    can write to (WebView2 needs it), where a junction swapped in during the walk
    turns it into an admin delete elsewhere. WebView2 runs InPrivate anyway: no
    cookies, cache or storage are kept in that folder.
    """
    cls = getattr(edgechromium, "EdgeChrome", None)
    if cls is None or not is_admin():
        return False
    cls.clear_user_data = _no_profile_cleanup
    return True


def _no_profile_cleanup(self: Any) -> None:
    return None


def _startup_error(text: str) -> None:
    # The exe has no console: show why it stops.
    try:
        ctypes.windll.user32.MessageBoxW(None, text, "SoftTunes", 0x10)
    except (AttributeError, OSError):
        pass


WEBVIEW2_ENV_OVERRIDES = (
    "WEBVIEW2_BROWSER_EXECUTABLE_FOLDER",
    "WEBVIEW2_USER_DATA_FOLDER",
    "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
    "WEBVIEW2_RELEASE_CHANNEL_PREFERENCE",
    "WEBVIEW2_PIPE_FOR_SCRIPT_DEBUGGER",
    "WEBVIEW2_WAIT_FOR_SCRIPT_DEBUGGER",
)


def drop_webview2_overrides(env: dict[str, str]) -> list[str]:
    """Remove the WebView2 variables a standard program could set for the elevated UI.

    They pick the browser executable, its profile folder or debugging switches, and
    the elevated process inherits them from the user's environment.
    """
    dropped = [name for name in WEBVIEW2_ENV_OVERRIDES if name in env]
    for name in dropped:
        env.pop(name, None)
    return dropped


def powershell_exe() -> str:
    """Windows PowerShell 5.1 by its system path, never resolved through PATH."""
    return str(shell_open.system_dir() / "WindowsPowerShell" / "v1.0" / "powershell.exe")


def backend_env(data: Path) -> dict[str, str]:
    """Environment for the elevated PowerShell backend."""
    env = os.environ.copy()
    drop_webview2_overrides(env)
    sys_dir = shell_open.system_dir()
    env["PATH"] = os.pathsep.join(
        str(p) for p in (sys_dir, sys_dir / "Wbem", sys_dir / "WindowsPowerShell" / "v1.0")
    )
    env["PSModulePath"] = str(sys_dir / "WindowsPowerShell" / "v1.0" / "Modules")
    env["OPTI_DATA_DIR"] = str(data)
    return env


RESPONSE_MARK = "@@OPTI-RESPONSE@@"


def parse_backend_output(stdout: str) -> dict | None:
    """Last response line written by Invoke-OptiApi.ps1, or None."""
    for line in reversed((stdout or "").splitlines()):
        if line.startswith(RESPONSE_MARK):
            try:
                data = json.loads(line[len(RESPONSE_MARK):])
            except json.JSONDecodeError:
                return None
            return data if isinstance(data, dict) else None
    return None

def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

def elevate_self() -> bool:
    if is_admin():
        return False
    try:
        if getattr(sys, "frozen", False):
            params = " ".join(f'"{a}"' for a in sys.argv[1:])
            rc = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", str(Path(sys.executable).resolve()), params or None, str(app_dir()), 1
            )
        else:
            script = str(Path(__file__).resolve())
            py = sys.executable
            args = f'"{script}"'
            rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", py, args, str(app_dir()), 1)
        return int(rc) > 32
    except Exception:
        return False

DEFAULT_ACCENT = "#e03545"
ENV_ACCENT = "MRAUREVOX_ACCENT"
ENV_LANG = "MRAUREVOX_LANG"
SOFT_TUNES_INSTALL_DIR = "SoftTunes"
_LEGACY_INSTALL_DIRS = ("OptiBy-Mr-Aurevo-X", "Opti")
HUB_SETTINGS_DIR = "PCCommand"

# Actions that need elevation (HKLM, services, restore point, HAGS, GPU clocks...)
ADMIN_ACTIONS = frozenset({
    "createRestorePoint",
    "setServices",
    "setSoftPerfOs",
    "setNvidiaPowerLimit",
    "resetSoftPerf",
    "setNvidiaClocks",
    "resetNvidiaClocks",
    "applySessionPreset",
    "disableStartup",
    "runUndo",
    "setPowerPlan",
})

# Mutators require ConfirmGate token (prepare_action → start_action/run).
GATED_ACTIONS = frozenset({
    "createRestorePoint",
    "setServices",
    "setSoftPerfOs",
    "setNvidiaPowerLimit",
    "resetSoftPerf",
    "setNvidiaClocks",
    "resetNvidiaClocks",
    "applySessionPreset",
    "disableStartup",
    "runUndo",
    "setPowerPlan",
    "setGameMode",
    "setVisual",
    "startBoost",
    "stopBoost",
    "setDns",
    "flushDns",
    "runCleanup",
})

# Read-only actions the page may call without a confirmation.
READ_ACTIONS = frozenset({
    "ping",
    "getHealth",
    "getPowerPlans",
    "getGameMode",
    "getBoostStatus",
    "scanCleanup",
    "getDnsPresets",
    "getServices",
    "getStartup",
    "getSoftPerf",
    "getSoftOc",
    "openAfterburner",
    "openAmdSoftware",
    "getSessions",
    "getUndoList",
})

KNOWN_ACTIONS = READ_ACTIONS | GATED_ACTIONS

URL_ALLOWLIST = frozenset({
    "https://www.msi.com/Landing/afterburner",
    "https://www.amd.com/en/support/download/drivers.html",
    "https://www.amd.com/fr/support/download/drivers.html",
})

def action_needs_admin(action: str, payload: dict | None = None) -> bool:
    if action in ADMIN_ACTIONS:
        # Balanced/High power plans often work without admin; Ultimate usually needs it.
        if action == "setPowerPlan":
            profile = str((payload or {}).get("profile") or "").strip().lower()
            return profile == "ultimate"
        return True
    return False

def _localappdata() -> Path:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local)

def _settings_paths() -> list[Path]:
    root = _localappdata()
    paths = [
        root / "Programs" / SOFT_TUNES_INSTALL_DIR / "user-settings.json",
        root / SOFT_TUNES_INSTALL_DIR / "user-settings.json",
        root / HUB_SETTINGS_DIR / "user-settings.json",
        root / "MrAurevoX" / "user-settings.json",
        root / "Mr-Aurevo-X" / "user-settings.json",
    ]
    if test_build.is_test_build():
        paths.insert(0, user_settings_path())  # its own choices win
    for legacy in _LEGACY_INSTALL_DIRS:
        paths.append(root / "Programs" / legacy / "user-settings.json")
        paths.append(root / legacy / "user-settings.json")
    return paths

def resolve_suite_accent(default: str = DEFAULT_ACCENT) -> str:
    env = (os.environ.get(ENV_ACCENT) or "").strip()
    if env.startswith("#") and len(env) in (4, 7):
        return env
    for path in _settings_paths():
        if not path.is_file():
            continue
        try:
            loaded = json.loads(path.read_text(encoding="utf-8-sig"))
            accent = str((loaded or {}).get("accent") or "").strip()
            if accent.startswith("#") and len(accent) in (4, 7):
                return accent
        except (OSError, json.JSONDecodeError, TypeError):
            continue
    return default

def resolve_suite_language(default: str = "fr") -> str:
    env = (os.environ.get(ENV_LANG) or "").strip().lower()
    if env in ("fr", "en"):
        return env
    for path in _settings_paths():
        if not path.is_file():
            continue
        try:
            loaded = json.loads(path.read_text(encoding="utf-8-sig"))
            lang = str((loaded or {}).get("language") or "").strip().lower()
            if lang in ("fr", "en"):
                return lang
        except (OSError, json.JSONDecodeError, TypeError):
            continue
    return default if default in ("fr", "en") else "fr"

class Api(WindowChromeMixin):
    def __init__(self, root: Path, data: Path | None = None) -> None:
        # Private on purpose: pywebview exposes to the page every public attribute,
        # including the methods of a Path (write_text, unlink...).
        self._root = root
        self._data = data or root
        self._api_ps1 = root / "api" / "Invoke-OptiApi.ps1"
        self._progress_path = self._data / "logs" / "job-progress.json"
        self._job_lock = threading.Lock()
        self._proc_lock = threading.Lock()
        self._job_thread: threading.Thread | None = None
        self._job_running = False
        self._job_id = 0
        self._job_error: str | None = None
        self._job_result: dict[str, Any] | None = None
        self._current_proc: subprocess.Popen[str] | None = None
        self._fps = FpsWorkerManager(root)
        self._overlay = FpsOverlay(self._fps, root, self._data)
        self._confirm = ConfirmGate(ttl_seconds=90.0)

    def prepare_action(self, action: str, payload: dict | None = None) -> dict:
        act = str(action or "").strip()
        if act not in KNOWN_ACTIONS:
            return {"ok": False, "error": f"Action inconnue: {act}", "token": None}
        if act not in GATED_ACTIONS:
            return {"ok": False, "error": f"action non gatee: {act}", "token": None}
        try:
            return {"ok": True, "token": self._confirm.prepare(act, payload or {})}
        except ValueError as exc:
            return {"ok": False, "error": str(exc), "token": None}

    def _require_gate(self, action: str, payload: dict | None, token: str | None) -> dict | None:
        act = str(action or "").strip()
        if act not in KNOWN_ACTIONS:
            return {"ok": False, "error": f"Action inconnue: {act}", "data": None}
        if act not in GATED_ACTIONS:
            return None
        if not token:
            return {
                "ok": False,
                "error": "Confirmation requise",
                "need_confirm": True,
                "data": None,
            }
        if not self._confirm.consume(str(token), act, payload or {}):
            return {
                "ok": False,
                "error": "Jeton de confirmation invalide ou expiré",
                "data": None,
            }
        return None

    def get_suite_accent(self) -> dict:
        return {"ok": True, "accent": resolve_suite_accent()}

    def get_suite_settings(self) -> dict:
        return {
            "ok": True,
            "accent": resolve_suite_accent(),
            "language": resolve_suite_language(),
            "test": test_build.is_test_build(),
        }

    def get_suite_language(self) -> dict:
        return {"ok": True, "language": resolve_suite_language()}

    def set_suite_language(self, language: str = "fr") -> dict:
        return write_suite_language(language)

    def check_latest_release(self) -> dict:
        if not is_github_update_check_enabled():
            return {
                "ok": True,
                "updateAvailable": False,
                "skipped": True,
                "checkGithubUpdates": False,
                "local": None,
                "message": None,
            }
        return check_latest(
            self._root,
            source_repo="Mr-Aurevo-X/SoftTunes",
            zip_name="SoftTunes.zip",
        )

    def open_release_page(self, url: str = "") -> dict:
        target = (url or "").strip()
        if not target:
            info = self.check_latest_release()
            target = str(info.get("releaseUrl") or "")
        return open_release_url(target)

    def list_crypto_donations(self) -> dict:
        return list_crypto_donations_safe()

    def copy_crypto_address(self, asset_id: str = "") -> dict:
        return copy_crypto_address_safe(asset_id)

    def open_support_url(self, kind: str = "") -> dict:
        return open_support_url_safe(kind)

    def get_update_check_pref(self) -> dict:
        return get_update_check_pref()

    def set_update_check_pref(self, enabled: bool = True) -> dict:
        return set_github_update_check(bool(enabled))

    def get_about_local_paths(self) -> dict:
        return about_local_paths(self._root)

    def _kill_current_proc(self) -> None:
        with self._proc_lock:
            proc = self._current_proc
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.kill()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    pass
        except Exception:
            pass
        with self._proc_lock:
            if self._current_proc is proc:
                self._current_proc = None

    def run(self, action: str, payload: dict | None = None, token: str | None = None) -> dict:
        if payload is None:
            payload = {}
        denied = self._require_gate(action, payload, token)
        if denied is not None:
            return denied
        return self._run_backend(action, payload)

    def _run_backend(self, action: str, payload: dict) -> dict:
        """Run an action without the confirmation gate. Private: the page cannot call it."""
        if action_needs_admin(action, payload) and not is_admin():
            return {
                "ok": False,
                "error": "Admin required. SoftTunes must run elevated.",
                "data": {"needsAdmin": True},
            }
        if not self._api_ps1.is_file():
            return {"ok": False, "error": f"API introuvable: {self._api_ps1}", "data": None}

        req = {"action": action, "payload": payload}
        proc: subprocess.Popen[str] | None = None
        try:
            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
            proc = subprocess.Popen(  # noqa: S603
                [
                    powershell_exe(),
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(self._api_ps1),
                ],
                cwd=str(self._root),
                env=backend_env(self._data),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
            with self._proc_lock:
                self._current_proc = proc

            try:
                stdout, stderr = proc.communicate(
                    input=json.dumps(req, ensure_ascii=False), timeout=3600
                )
            except subprocess.TimeoutExpired:
                self._kill_current_proc()
                return {"ok": False, "error": "Timeout (opération trop longue)", "data": None}

            result = parse_backend_output(stdout)
            if result is None:
                err = (stderr or f"exit {proc.returncode}").strip()
                return {"ok": False, "error": err or "Réponse API vide", "data": None}
            return result
        except Exception as exc:
            return {"ok": False, "error": str(exc), "data": None}
        finally:
            with self._proc_lock:
                if proc is not None and self._current_proc is proc:
                    self._current_proc = None

    def _write_progress_fallback(
        self, percent: int, phase: str, detail: str, done: bool, error: str | None = None
    ) -> None:
        try:
            self._progress_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "percent": percent,
                "phase": phase,
                "detail": detail,
                "done": done,
                "error": error,
                "updatedAt": None,
            }
            self._progress_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def _read_progress_file(self) -> dict[str, Any]:
        if not self._progress_path.is_file():
            return {
                "percent": 0,
                "phase": "",
                "detail": "",
                "done": False,
                "error": None,
                "updatedAt": None,
            }
        try:
            return json.loads(self._progress_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {
                "percent": 0,
                "phase": "",
                "detail": "",
                "done": False,
                "error": None,
                "updatedAt": None,
            }

    def _finish_job(self, job_id: int, error: str | None, result: dict[str, Any] | None) -> bool:
        """Record a job's outcome. False when the job was cancelled or replaced meanwhile."""
        with self._job_lock:
            if self._job_id != job_id:
                return False
            self._job_error = error
            self._job_result = result
            return True

    def _job_worker(self, action: str, payload: dict, job_id: int) -> None:
        try:
            # Gate already consumed in start_action — do not require a second token.
            res = self._run_backend(action, payload)
            if not res or not res.get("ok"):
                err = (res or {}).get("error") or "Échec de l'action"
                if self._finish_job(job_id, str(err), None):
                    self._write_progress_fallback(100, "Erreur", str(err), True, str(err))
            elif self._finish_job(job_id, None, res):
                prog = self._read_progress_file()
                if not prog.get("done"):
                    self._write_progress_fallback(
                        100, "Terminé", prog.get("detail") or "OK", True, None
                    )
        except Exception as exc:
            if self._finish_job(job_id, str(exc), None):
                self._write_progress_fallback(100, "Erreur", str(exc), True, str(exc))
        finally:
            with self._job_lock:
                if self._job_id == job_id:
                    self._job_running = False

    def start_action(
        self, action: str, payload: dict | None = None, token: str | None = None
    ) -> dict:
        if payload is None:
            payload = {}
        denied = self._require_gate(action, payload, token)
        if denied is not None:
            return denied
        if action_needs_admin(action, payload) and not is_admin():
            return {
                "ok": False,
                "error": "Admin required. Restart SoftTunes as administrator.",
                "data": {"needsAdmin": True},
            }
        with self._job_lock:
            if self._job_running:
                # Recover stale flag if worker thread died without clearing.
                if self._job_thread is not None and not self._job_thread.is_alive():
                    self._job_running = False
                else:
                    return {"ok": False, "error": "Une action est déjà en cours", "data": None}
            self._job_running = True
            self._job_id += 1
            self._job_error = None
            self._job_result = None
            self._write_progress_fallback(0, action or "Job", "Démarrage...", False, None)
            self._job_thread = threading.Thread(
                target=self._job_worker, args=(action, payload, self._job_id), daemon=True
            )
            self._job_thread.start()
        return {"ok": True, "error": None, "data": {"started": True}}

    def cancel_action(self) -> dict:
        """Kill hung PowerShell and clear job flag so the UI can start new work."""
        self._kill_current_proc()
        with self._job_lock:
            self._job_running = False
            self._job_id += 1
            self._job_error = "Annulé"
            self._job_result = None
        self._write_progress_fallback(100, "Annulé", "Annulé par l'UI", True, "Annulé")
        return {"ok": True, "error": None, "data": {"cancelled": True}}

    def get_action_progress(self) -> dict:
        prog = self._read_progress_file()
        with self._job_lock:
            running = self._job_running
            err = self._job_error
        if err and not running:
            prog["done"] = True
            prog["error"] = err
            if not prog.get("phase"):
                prog["phase"] = "Erreur"
        return {
            "ok": True,
            "error": None,
            "data": {
                "percent": int(prog.get("percent") or 0),
                "phase": prog.get("phase") or "",
                "detail": prog.get("detail") or "",
                "done": bool(prog.get("done")) and not running,
                "running": running,
                "error": prog.get("error") or err,
                "updatedAt": prog.get("updatedAt"),
            },
        }

    def get_action_result(self) -> dict:
        with self._job_lock:
            if self._job_running:
                return {"ok": False, "error": "Action encore en cours", "data": None}
            if self._job_error:
                return {"ok": False, "error": self._job_error, "data": None}
            if not self._job_result:
                return {"ok": False, "error": "Aucun résultat", "data": None}
            return self._job_result

    def start_fps_monitor(self) -> dict:
        try:
            return self._fps.acquire()
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def stop_fps_monitor(self) -> dict:
        try:
            return self._fps.release()
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def start_fps_overlay(self) -> dict:
        try:
            return self._overlay.enable()
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def stop_fps_overlay(self) -> dict:
        try:
            return self._overlay.disable()
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def get_fps_overlay_status(self) -> dict:
        return {
            "ok": True,
            "enabled": self._overlay.is_enabled(),
            "config": self._overlay.get_config(),
        }

    def get_overlay_config(self) -> dict:
        return {"ok": True, "config": self._overlay.get_config()}

    def set_overlay_config(self, config: dict | None = None) -> dict:
        try:
            return self._overlay.set_config(config or {})
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def get_fps_sample(self) -> dict:
        try:
            return self._fps.get_sample()
        except Exception as exc:
            return {
                "ok": False,
                "available": False,
                "fps": None,
                "frametimeMs": None,
                "onePercentLow": None,
                "app": None,
                "error": str(exc),
                "source": "presentmon",
            }

    def open_url(self, url: str) -> dict:
        u = (url or "").strip()
        if u not in URL_ALLOWLIST:
            return {"ok": False, "error": "URL non autorisée"}
        try:
            shell_open.open_url(u)
            return {"ok": True, "url": u}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

def require_admin() -> None:
    """SoftTunes must run elevated (PresentMon ETW + system tweaks)."""
    if is_admin():
        return
    elevate_self()
    sys.exit(0)

def main() -> None:
    if "--fps-worker" in sys.argv:
        from fps_worker import main as fps_worker_main

        raise SystemExit(fps_worker_main())

    require_admin()

    if "--elevate" in sys.argv:
        if elevate_self():
            sys.exit(0)

    drop_webview2_overrides(os.environ)  # type: ignore[arg-type]
    root = resource_dir()
    data = data_dir()
    os.environ["OPTI_DATA_DIR"] = str(data)
    ui_root = ui_dir()
    index = ui_root / "index.html"
    if not index.is_file():
        raise SystemExit(f"UI introuvable: {index}")

    api = Api(root, data)
    ver = "2.1.5"
    try:
        vf = root / "version.json"
        if vf.is_file():
            ver = str(json.loads(vf.read_text(encoding="utf-8")).get("version", ver))
    except Exception:
        pass

    # HUD is a native WinForms form (TransparencyKey). WebView2 cannot punch chroma-key.
    main_win = create_tool_window(
        title=test_build.label(f"SoftTunes {ver}"),
        url=index.as_uri(),
        js_api=api,
        background_color="#06070c",
    )
    api._overlay.set_window(main_win)
    install_ui_guard(main_win, ui_root)
    install_bridge_guard()

    def _require_bridge_guard() -> None:
        # The backend is imported by webview.start; refuse to show the page unguarded.
        if not bridge_guard_active():
            install_bridge_guard()
        if not bridge_guard_active():
            main_win.destroy()
            return
        if is_admin() and not keep_profile_on_close(sys.modules.get("webview.platforms.edgechromium")):
            main_win.destroy()

    main_win.events.before_load += _require_bridge_guard
    apply_webview_settings(getattr(webview, "settings", None))
    try:
        storage = webview_storage_dir()
    except (OSError, webview_profile.ProfileFolderError) as exc:
        _startup_error(f"Dossier de données WebView2 refusé.\nWebView2 data folder refused.\n\n{exc}")
        raise SystemExit(1) from None
    webview.start(gui="edgechromium", debug=False, private_mode=True, storage_path=str(storage))

if __name__ == "__main__":
    main()

