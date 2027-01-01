# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""FR/EN: every UI key exists in both languages, and every message the backend
or the host can show has a French and an English version."""

from __future__ import annotations

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_NODE_DUMP = r"""
global.window = global;
require(process.argv[1]);
const m = global.SoftTunesI18n;
console.log(JSON.stringify({
  fr: Object.keys(m.SUITE_I18N.fr), en: Object.keys(m.SUITE_I18N.en),
  pfr: Object.keys(m.PAGE_META.fr), pen: Object.keys(m.PAGE_META.en),
  backend: m.BACKEND_MESSAGES,
}));
"""


def _load() -> dict:
    out = subprocess.run(
        ["node", "-e", _NODE_DUMP, str(ROOT / "ui" / "i18n.js")],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    return json.loads(out)


def normalize(text: str) -> str:
    """Same rule as trBackend in bridge.js: every variable part becomes {}."""
    text = re.sub(r"\$\([^()]*(?:\([^()]*\)[^()]*)*\)", "{}", text)
    text = re.sub(r"\$\{?[A-Za-z_][\w.]*\}?", "{}", text)
    text = re.sub(r"\{\d+\}", "{}", text)
    text = re.sub(r"\{[a-z_][\w.]*(?:![a-z])?\}", "{}", text)
    return text.strip()


_PS_PATTERNS = [
    r"\bMessage(?:Fr)?\s*=\s*\(?\s*\"((?:[^\"`]|`.)*)\"",
    r"\bMessage(?:Fr)?\s*=\s*\(?\s*'((?:[^']|'')*)'",
    r"\bFail\s+\"([^\"]*)\"",
    r"\bFail\s+'([^']*)'",
    r"\bthrow\s+\(?\"([^\"]*)\"",
    r"-(?:Detail|Phase)\s+'([^']+)'",
    r"-(?:Detail|Phase)\s+\"([^\"]+)\"",
]

# Cache names that are the same in both languages (product names).
_CACHE_NAMES = {"NVIDIA DXCache", "NVIDIA GLCache", "AMD DXCache", "AMD GLCache", "Intel Shader Cache", "D3DSCache",
                "Steam HTML cache", "Steam shader cache", "Epic cache", "Battle.net cache", "Discord cache"}


def backend_texts() -> set[str]:
    found: set[str] = set()
    for path in list((ROOT / "modules").glob("*.ps1")) + [ROOT / "api" / "Invoke-OptiApi.ps1"]:
        code = path.read_text(encoding="utf-8")
        for pat in _PS_PATTERNS:
            for m in re.finditer(pat, code):
                text = m.group(1).replace("''", "'")
                if text and re.search(r"[A-Za-z]", text):
                    found.add(normalize(text))
    cleanup = (ROOT / "modules" / "Cleanup.ps1").read_text(encoding="utf-8")
    found |= set(re.findall(r"\bid = '\w+'; name = '([^']+)'", cleanup)) - _CACHE_NAMES
    host = (ROOT / "host" / "opti_host.py").read_text(encoding="utf-8")
    for m in re.finditer(r"\"error\": f?\"([^\"]+)\"", host):
        found.add(normalize(m.group(1)))
    reader = (ROOT / "host" / "presentmon_reader.py").read_text(encoding="utf-8")
    for pat in (r"_empty\(\s*\"([^\"]+)\"", r"_start_error = \"([^\"]+)\"", r"f?\"(PresentMon [^\"]+)\""):
        for m in re.finditer(pat, reader):
            found.add(normalize(m.group(1)))
    bridge = (ROOT / "ui" / "bridge.js").read_text(encoding="utf-8")
    for m in re.finditer(r"new Error\(\s*(?:[^\"`]*\|\|\s*)?[\"`]([^\"`]+)[\"`]", bridge):
        found.add(normalize(m.group(1).replace("${name}", "{}")))
    return found


class I18nTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = _load()

    def test_same_keys_in_both_languages(self) -> None:
        self.assertEqual(sorted(set(self.data["fr"]) ^ set(self.data["en"])), [])
        self.assertEqual(sorted(set(self.data["pfr"]) ^ set(self.data["pen"])), [])

    def test_every_backend_message_is_translated(self) -> None:
        known = set()
        for pair in self.data["backend"]:
            self.assertEqual(len(pair), 2, pair)
            self.assertEqual(pair[0].count("{}"), pair[1].count("{}"), pair)
            known.update(pair)
        missing = sorted(t for t in backend_texts() if t not in known)
        self.assertEqual(missing, [])

    def test_cache_names_follow_the_language(self) -> None:
        """The user temp entry goes through the same table, in both directions (the list is renamed on a switch)."""
        self.assertIn(["User temp files", "Temp utilisateur"], self.data["backend"])
        app = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertIn("esc(B.trBackend(it.name))", app)
        self.assertIn('$$("#cleanCats .t")', app)

    def test_static_texts_have_both_languages(self) -> None:
        html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        keys = set(re.findall(r'data-i18n(?:-aria|-title|-placeholder)?="([^"]+)"', html))
        self.assertEqual(sorted(keys - set(self.data["fr"])), [])


class PageLayers(unittest.TestCase):
    def test_layers_over_the_page_are_fixed_by_id(self):
        """The kit (standalone.css) puts the children of <body> back in the page flow, whatever their class says."""
        css = (ROOT / "ui" / "styles.css").read_text(encoding="utf-8")
        for layer in ("honestyGate", "tipsModal"):
            with self.subTest(layer=layer):
                self.assertRegex(css, rf"#{layer} \{{\s*position: fixed;")


if __name__ == "__main__":
    unittest.main()
