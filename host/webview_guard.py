# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X · https://github.com/Mr-Aurevo-X

"""Keep the elevated WebView on the local UI.

Remote documents would otherwise run in the same process as the privileged JS
bridge. Navigation and subresource requests outside the UI directory are
cancelled. pywebview still injects the bridge only into the page it loaded.
"""
from __future__ import annotations

import logging
import os
import sys
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import Any

_log = logging.getLogger("softtunes.bridge")


def apply_webview_settings(settings: object) -> None:
    """Lock the pywebview options that exist in this version. Missing keys are left alone."""
    if settings is None:
        return
    updates = {
        "OPEN_EXTERNAL_LINKS_IN_BROWSER": True,
        "ALLOW_DOWNLOADS": False,
    }
    for key, value in updates.items():
        try:
            if key in settings:
                settings[key] = value
        except (KeyError, TypeError, AttributeError):
            continue

# Methods the page may call on the Api object. pywebview resolves every bridge call
# with a chain of getattr on the API object and filters neither "_" nor "__", so the
# page could otherwise reach private attributes ("_api_ps1.write_text") from the
# elevated host. A new page method must be added here.
PAGE_API = frozenset({
    "cancel_action", "check_latest_release", "copy_crypto_address", "get_about_local_paths",
    "get_action_progress", "get_action_result", "get_fps_overlay_status", "get_fps_sample",
    "get_overlay_config", "get_suite_accent", "get_suite_language", "get_suite_settings",
    "get_update_check_pref", "get_window_bounds", "list_crypto_donations", "open_release_page",
    "open_support_url", "open_url", "prepare_action", "run", "set_overlay_config",
    "set_suite_language", "set_update_check_pref", "set_window_bounds", "start_action",
    "start_fps_monitor", "start_fps_overlay", "stop_fps_monitor", "stop_fps_overlay",
    "window_close", "window_minimize", "window_start_drag", "window_start_resize",
    "window_toggle_maximize",
})

# pywebview's own calls that SoftTunes needs (results of evaluate_js, window.state).
# pywebviewMoveWindow (easy_drag is off) and pywebviewEventHandler (no DOM handlers)
# are not used and stay refused.
PYWEBVIEW_INTERNAL_CALLS = frozenset({
    "pywebviewAsyncCallback", "pywebviewStateUpdate", "pywebviewStateDelete",
})

_GUARD_MARK = "_softtunes_bridge_guard"


def is_allowed_bridge_call(func_name: object) -> bool:
    """True only for a plain name from the whitelist: no dot, no leading underscore."""
    if not isinstance(func_name, str) or not func_name:
        return False
    if "." in func_name or func_name.startswith("_"):
        return False
    return func_name in PAGE_API or func_name in PYWEBVIEW_INTERNAL_CALLS


def guard_bridge_call(original: Callable[..., Any]) -> Callable[..., Any]:
    """Wrap pywebview's js_bridge_call so that only whitelisted names reach it."""
    if getattr(original, _GUARD_MARK, False):
        return original

    def guarded(window: Any, func_name: Any, param: Any, value_id: Any) -> None:
        if not is_allowed_bridge_call(func_name):
            # The name comes from the page: it is neither logged nor echoed back.
            _log.warning("JS bridge call refused")
            return None
        return original(window, func_name, param, value_id)

    setattr(guarded, _GUARD_MARK, True)
    guarded.__wrapped__ = original  # type: ignore[attr-defined]
    return guarded


def install_bridge_guard() -> list[str]:
    """Guard js_bridge_call in webview.util and in every pywebview backend.

    Backends import it by name ("from webview.util import js_bridge_call"): patching
    webview.util first covers the ones imported later (edgechromium is loaded by
    webview.start), and the ones already loaded are patched here.
    """
    import webview.util as util

    util.js_bridge_call = guard_bridge_call(util.js_bridge_call)
    patched = ["webview.util"]
    for name, module in list(sys.modules.items()):
        if not name.startswith("webview.platforms.") or module is None:
            continue
        current = getattr(module, "js_bridge_call", None)
        if current is not None:
            module.js_bridge_call = guard_bridge_call(current)
            patched.append(name)
    return patched


def bridge_guard_active() -> bool:
    """True when webview.util and every loaded backend use the guarded bridge."""
    import webview.util as util

    if not getattr(util.js_bridge_call, _GUARD_MARK, False):
        return False
    for name, module in list(sys.modules.items()):
        if name.startswith("webview.platforms.") and module is not None:
            current = getattr(module, "js_bridge_call", None)
            if current is not None and not getattr(current, _GUARD_MARK, False):
                return False
    return True


def install_ui_guard(window: Any, ui_root: Path) -> None:
    """Cancel remote navigations and any request that leaves the UI directory."""
    root = ui_root.resolve()

    def on_request(request: Any) -> bool:
        url = getattr(request, "url", "")
        return is_allowed_ui_url(str(url or ""), root)

    events = getattr(window, "events", None)
    request_sent = getattr(events, "request_sent", None) if events is not None else None
    if request_sent is not None:
        try:
            request_sent.__iadd__(on_request)
        except (AttributeError, TypeError):
            pass

    state = {"hooked": False}

    def hook_native() -> None:
        # before_load runs on the WebView2 UI thread, after the first local page is up.
        if state["hooked"]:
            return
        form = getattr(window, "native", None)
        ctrl = _webview_control(form)
        if ctrl is None:
            return

        def on_navigation(_sender: Any, args: Any) -> None:
            if not is_allowed_ui_url(_event_uri(args), root):
                _cancel(args)

        def on_download(_sender: Any, args: Any) -> None:
            _cancel(args)

        try:
            ctrl.NavigationStarting += on_navigation
        except (AttributeError, TypeError, RuntimeError):
            return
        core = getattr(ctrl, "CoreWebView2", None)
        if core is not None:
            try:
                core.DownloadStarting += on_download
            except (AttributeError, TypeError, RuntimeError):
                pass
        state["hooked"] = True

    before_load = getattr(events, "before_load", None) if events is not None else None
    if before_load is not None:
        try:
            before_load.__iadd__(hook_native)
        except (AttributeError, TypeError):
            pass


def _webview_control(form: Any) -> Any:
    if form is None:
        return None
    controls = getattr(form, "Controls", None)
    if controls is None:
        return None
    try:
        count = int(controls.Count)
    except (AttributeError, TypeError, ValueError):
        return None
    for index in range(count):
        ctrl = controls[index]
        name = type(ctrl).__name__
        if "WebView" in name or hasattr(ctrl, "CoreWebView2"):
            return ctrl
    return None


def _event_uri(args: Any) -> str:
    uri = getattr(args, "Uri", None)
    if uri is None:
        getter = getattr(args, "get_Uri", None)
        if callable(getter):
            try:
                uri = getter()
            except (AttributeError, TypeError, RuntimeError):
                uri = ""
    return str(uri or "")


def _cancel(args: Any) -> None:
    try:
        args.Cancel = True
        return
    except (AttributeError, TypeError, RuntimeError):
        pass
    setter = getattr(args, "set_Cancel", None)
    if callable(setter):
        try:
            setter(True)
        except (AttributeError, TypeError, RuntimeError):
            pass


def file_url_to_path(url: str) -> Path | None:
    """Local path of a file URL, or None when the URL is not a local file."""
    if not isinstance(url, str) or not url or "\x00" in url:
        return None
    parts = urllib.parse.urlsplit(url.strip())
    if parts.scheme.lower() != "file":
        return None
    if parts.netloc.lower() not in ("", "localhost"):
        return None
    raw = urllib.parse.unquote(parts.path).replace("\\", "/")
    if raw.startswith("/") and len(raw) >= 3 and raw[1].isalpha() and raw[2] == ":":
        raw = raw[1:]
    if not raw or raw.endswith("/"):
        return None
    return Path(raw)


def is_allowed_ui_url(url: str, ui_root: Path) -> bool:
    """True when `url` is a file inside the SoftTunes UI directory."""
    path = file_url_to_path(url)
    if path is None:
        return False
    try:
        child = path.resolve()
        root = ui_root.resolve()
    except (OSError, RuntimeError, ValueError):
        return False
    try:
        child.relative_to(root)
        return True
    except ValueError:
        child_key = os.path.normcase(str(child))
        root_key = os.path.normcase(str(root))
        return child_key == root_key or child_key.startswith(root_key + os.sep)
