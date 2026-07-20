# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:\\path\\to\\SoftTunes\\host\\opti_host.py'],
    pathex=[],
    binaries=[],
    datas=[('C:\\path\\to\\SoftTunes\\ui\\index.html', 'ui'), ('C:\\path\\to\\SoftTunes\\ui\\styles.css', 'ui'), ('C:\\path\\to\\SoftTunes\\ui\\app.js', 'ui'), ('C:\\path\\to\\SoftTunes\\ui\\suite-boot.js', 'ui'), ('C:\\path\\to\\SoftTunes\\ui\\brand-icon.png', 'ui'), ('C:\\path\\to\\SoftTunes\\ui\\logo-opti.png', 'ui'), ('C:\\path\\to\\SoftTunes\\ui\\about-portrait.png', 'ui'), ('C:\\path\\to\\SoftTunes\\ui\\legal', 'ui\\legal')],
    hiddenimports=['clr'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Opti',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['C:\\path\\to\\SoftTunes\\brand-icon.ico'],
)
