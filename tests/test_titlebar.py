# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""Title bar: app name then version, no subtitle, no MX logo or Mr-Aurevo-X."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "ui"


class TitleBarTests(unittest.TestCase):
    def test_title_bar_shows_name_and_version_only(self) -> None:
        body = re.search(r"<body[^>]*>", (UI / "index.html").read_text(encoding="utf-8")).group(0)
        self.assertIn('data-tool-title="SoftTunes"', body)
        self.assertIn('data-tool-subtitle=""', body)
        self.assertNotIn("data-tool-version", body)
        self.assertNotIn("Mr-Aurevo-X", body)
        app = (UI / "app.js").read_text(encoding="utf-8")
        self.assertIn("`${toolName} ${APP_VERSION}`", app)


if __name__ == "__main__":
    unittest.main()
