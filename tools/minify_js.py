# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

"""Copy soft-minified app.js into dist staging only — keep ui/app.js readable for git."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "ui" / "app.js"
STAGE = ROOT / "build" / "ui_stage"


def minify(text: str) -> str:
    # The license header stays: a GPL file keeps its copyright notice, minified or not.
    header = ""
    first = re.match(r"\s*(/\*[\s\S]*?\*/)", text)
    if first and "SPDX-License-Identifier" in first.group(1):
        header = first.group(1) + "\n"
        text = text[first.end():]
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("//"):
            continue
        lines.append(line.rstrip())
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return header + text.strip() + "\n"


def main() -> None:
    if not SRC.is_file():
        raise SystemExit(f"missing {SRC}")
    if STAGE.exists():
        shutil.rmtree(STAGE)
    shutil.copytree(ROOT / "ui", STAGE)
    app = STAGE / "app.js"
    app.write_text(minify(SRC.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"staged minified UI -> {STAGE}")


if __name__ == "__main__":
    main()
