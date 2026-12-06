@echo off
setlocal enabledelayedexpansion

echo =======================================================
echo          Building Aura Desktop Executable
echo =======================================================

cd /d "%~dp0\.."

REM Ensure assets and models directories exist
if not exist "assets" mkdir "assets"
if not exist "models" mkdir "models"
if not exist "assets\icon.ico" (
    echo Generating default icon...
    python -c "from aura.ui.tray import create_default_icon_image; from pathlib import Path; p = Path('assets'); p.mkdir(exist_ok=True); img = create_default_icon_image(); img.save(p / 'icon.ico', format='ICO', sizes=[(16,16),(32,32),(48,48),(64,64)])"
)

REM Stop any running instances and clean previous build cache
python -c "import psutil; [p.kill() for p in psutil.process_iter(['name']) if (p.info.get('name') or '').lower() == 'aura.exe']" >nul 2>&1
taskkill /F /T /IM Aura.exe >nul 2>&1
timeout /t 1 /nobreak >nul 2>&1
python -c "import shutil, time, os; from pathlib import Path; p = Path('dist/Aura'); (shutil.rmtree(p, ignore_errors=True) if p.exists() else None)" >nul 2>&1
if exist "build" rmdir /s /q "build" >nul 2>&1

echo.
echo Running PyInstaller packaging...
pyinstaller --noconfirm --clean ^
    --name Aura ^
    --windowed ^
    --onedir ^
    --paths "." ^
    --icon "assets/icon.ico" ^
    --add-data "aura;aura" ^
    --add-data "assets;assets" ^
    --add-data "models;models" ^
    --collect-all PySide6 ^
    --collect-all customtkinter ^
    --collect-all pystray ^
    --collect-all vosk ^
    --collect-all mediapipe ^
    --collect-all sklearn ^
    --collect-all reportlab ^
    --hidden-import "aura" ^
    --hidden-import "aura.core.plugin" ^
    --hidden-import "aura.core.health" ^
    --hidden-import "aura.ml.ear_fatigue" ^
    --hidden-import "aura.ml.posture_classifier" ^
    --hidden-import "aura.ml.bandit" ^
    --hidden-import "aura.modules.posture" ^
    --hidden-import "aura.modules.hydration" ^
    --hidden-import "aura.modules.breaks" ^
    --hidden-import "aura.modules.voice" ^
    --hidden-import "aura.modules.fatigue" ^
    --hidden-import "aura.modules.context" ^
    --hidden-import "aura.modules.adaptive" ^
    --hidden-import "aura.modules.insights" ^
    --hidden-import "aura.modules.gamification" ^
    --hidden-import "aura.modules.stretch" ^
    --hidden-import "aura.modules.llm_coach" ^
    --hidden-import "aura.modules.ergonomics" ^
    --hidden-import "aura.ui.app" ^
    --hidden-import "aura.ui.viewmodels" ^
    --hidden-import "aura.ui.dashboard" ^
    --hidden-import "aura.ui.settings" ^
    --hidden-import "aura.ui.analytics" ^
    --hidden-import "aura.ui.tray" ^
    --hidden-import "aura.ui.widgets" ^
    --hidden-import "aura.utils.pdf_report" ^
    --hidden-import "aura.utils.notifications" ^
    --hidden-import "aura.utils.system" ^
    --hidden-import "plyer.platforms.win.notification" ^
    --hidden-import "sounddevice" ^
    --hidden-import "pyttsx3.drivers" ^
    --hidden-import "pyttsx3.drivers.sapi5" ^
    aura/__main__.py

if %ERRORLEVEL% EQU 0 (
    echo Syncing Vosk native DLLs and offline models into dist...
    python -c "import shutil, sys, os; from pathlib import Path; dist_vosk = Path('dist/Aura/_internal/vosk'); dist_vosk.mkdir(parents=True, exist_ok=True); import vosk; vosk_pkg = Path(vosk.__file__).parent; [shutil.copy(f, dist_vosk / f.name) for f in vosk_pkg.glob('*.dll')]; dist_models = Path('dist/Aura/models'); dist_models.mkdir(parents=True, exist_ok=True); src_models = Path('models'); [shutil.copytree(src_models / d, dist_models / d, dirs_exist_ok=True) for d in os.listdir(src_models) if (src_models / d).is_dir()]"
    echo Cleaning up intermediate build folder...
    if exist "build" rmdir /s /q "build"
    echo.
    echo =======================================================
    echo   BUILD SUCCESSFUL!
    echo   Executable is ready at: dist\Aura\Aura.exe
    echo   You can also double-click 'Start-Aura.bat' in the project root.
    echo =======================================================
) else (
    echo.
    echo [ERROR] Build failed with exit code %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)

pause
