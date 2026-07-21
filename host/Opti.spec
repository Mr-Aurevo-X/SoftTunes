# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:\\path\\to\\SoftTunes\\host\\opti_host.py'],
    pathex=['C:\\path\\to\\SoftTunes\\host'],
    binaries=[],
    datas=[('C:\\path\\to\\SoftTunes\\build\\ui_stage', 'ui')],
    hiddenimports=['clr', 'fps_worker', 'presentmon_reader', 'fps_worker_manager', 'fps_overlay', 'system_stats'],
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
    [],
    exclude_binaries=True,
    name='Opti',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='C:\\path\\to\\SoftTunes\\tools\\file_version_info.txt',
    icon=['C:\\path\\to\\SoftTunes\\logo-opti.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Opti',
)
