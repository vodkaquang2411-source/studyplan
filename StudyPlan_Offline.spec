# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = ['uvicorn', 'uvicorn.logging', 'uvicorn.loops', 'uvicorn.loops.auto', 'uvicorn.protocols', 'uvicorn.protocols.http', 'uvicorn.protocols.http.auto', 'uvicorn.protocols.websockets', 'uvicorn.protocols.websockets.auto', 'uvicorn.lifespan', 'uvicorn.lifespan.on', 'fastapi', 'starlette', 'sqlalchemy', 'sqlalchemy.sql.default_comparator', 'jinja2', 'multipart', 'python_multipart', 'passlib.handlers.bcrypt', 'bcrypt', 'apscheduler', 'apscheduler.schedulers.background', 'apscheduler.triggers.interval', 'jose', 'pydantic', 'email_validator', 'anyio', 'anyio._backends._asyncio', 'webview', 'PIL']
hiddenimports += collect_submodules('app')
hiddenimports += collect_submodules('uvicorn')
hiddenimports += collect_submodules('webview')
hiddenimports += collect_submodules('apscheduler')
hiddenimports += collect_submodules('passlib')
hiddenimports += collect_submodules('bcrypt')


a = Analysis(
    ['run_offline.py'],
    pathex=[],
    binaries=[],
    datas=[('app', 'app'), ('studyplan.db', '.')],
    hiddenimports=hiddenimports,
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
    name='StudyPlan_Offline',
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
    icon=['C:/Users/admin/Downloads/ung dung ke hoach hoc tap ca nhan/app/static/img/logo-grad.ico'],
)
