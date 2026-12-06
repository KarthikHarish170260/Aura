# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('aura', 'aura'), ('assets', 'assets'), ('models', 'models')]
binaries = []
hiddenimports = ['cv2', 'aura', 'aura.core.plugin', 'aura.core.health', 'aura.ml.ear_fatigue', 'aura.ml.posture_classifier', 'aura.ml.bandit', 'aura.modules.posture', 'aura.modules.hydration', 'aura.modules.breaks', 'aura.modules.voice', 'aura.modules.wake_listener', 'aura.modules.voice_brain', 'aura.modules.whisper_asr', 'aura.modules.siri_skills', 'aura.modules.fatigue', 'aura.modules.context', 'aura.modules.adaptive', 'aura.modules.insights', 'aura.modules.gamification', 'aura.modules.stretch', 'aura.modules.llm_coach', 'aura.modules.ergonomics', 'aura.ui.app', 'aura.ui.viewmodels', 'aura.ui.dashboard', 'aura.ui.settings', 'aura.ui.analytics', 'aura.ui.tray', 'aura.ui.widgets', 'aura.utils.pdf_report', 'aura.utils.notifications', 'aura.utils.system', 'plyer.platforms.win.notification', 'sounddevice', 'pyttsx3.drivers', 'pyttsx3.drivers.sapi5', 'huggingface_hub']
tmp_ret = collect_all('cv2')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('PySide6')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pystray')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('vosk')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('mediapipe')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('sklearn')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('reportlab')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
for _pkg in ('faster_whisper', 'ctranslate2', 'tokenizers', 'av'):
    try:
        tmp_ret = collect_all(_pkg)
        datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
    except Exception:
        pass


a = Analysis(
    ['aura\\__main__.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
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
    [],
    exclude_binaries=True,
    name='Aura',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets\\icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Aura',
)
