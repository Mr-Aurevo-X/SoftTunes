# Copyright (c) 2026 Mr-Aurevo-X. All rights reserved.
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

"""Write tools/file_version_info.txt (PyInstaller version resource) from version.json."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_JSON = ROOT / "version.json"
OUT = ROOT / "tools" / "file_version_info.txt"

TEMPLATE = """# UTF-8
# GENERATED from version.json by tools/gen_version_info.py (run by tools/build_opti.bat).
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={tup},
    prodvers={tup},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        u'040904B0',
        [StringStruct(u'CompanyName', u'Mr-Aurevo-X'),
        StringStruct(u'FileDescription', u'SoftTunes - Windows session prep + FPS meter'),
        StringStruct(u'FileVersion', u'{dotted}'),
        StringStruct(u'InternalName', u'SoftTunes'),
        StringStruct(u'LegalCopyright', u'(c) 2026 Mr-Aurevo-X'),
        StringStruct(u'OriginalFilename', u'SoftTunes.exe'),
        StringStruct(u'ProductName', u'SoftTunes'),
        StringStruct(u'ProductVersion', u'{dotted}')])
      ]),
    VarFileInfo([VarStruct(u'Translation', [1033, 1200])])
  ]
)
"""


def version_parts() -> list[int]:
    data = json.loads(VERSION_JSON.read_text(encoding="utf-8-sig"))
    raw = str(data.get("version") or data.get("suiteVersion") or data.get("tag") or "").strip()
    match = re.match(r"^[vV]?(\d+(?:\.\d+){0,3})", raw)
    if not match:
        raise SystemExit(f"version.json: unsupported version {raw!r}")
    parts = [int(p) for p in match.group(1).split(".")]
    return (parts + [0, 0, 0, 0])[:4]


def main() -> int:
    parts = version_parts()
    text = TEMPLATE.format(tup=tuple(parts), dotted=".".join(map(str, parts)))
    OUT.write_text(text, encoding="utf-8", newline="\r\n")
    print(f"OK {OUT.name}: {'.'.join(map(str, parts))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
