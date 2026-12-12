# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# PyInstaller runtime hook — runs before opti_host / webview / pythonnet.

from motw_unblock import strip_bundle_motw

strip_bundle_motw()
