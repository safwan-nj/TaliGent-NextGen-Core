"""
TaliGent NextGen — Standalone Unified Application Packager.
Bundles Backend (Python), Frontend (React/Vite/Electron), Node.js, and all assets
into a self-contained, 100% portable desktop application ready to run on any PC
without requiring Python, Node.js, or external dependencies to be installed.

Sanitizes all personal host data:
- Cleans and isolates provider configs (no personal API keys or OpenRouter tokens)
- Cleans chat history / sessions (empty private fresh start for new users)
- Cleans WhatsApp authentication credentials & allowed phone numbers
- Cleans ElevenLabs API keys & private voice clones
- Isolates user profile to local <app_root>/data/user_profile
- Uses assets/logo.jpg (converted to logo.ico) as the application icon.
"""

import os
import sys
import json
import shutil
import subprocess
from pathlib import Path
from PIL import Image

def log(msg):
    print(f"[*] {msg}")

def run_cmd(cmd, cwd=None):
    log(f"Running: {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    res = subprocess.run(cmd, cwd=cwd, shell=True, text=True, capture_output=True)
    if res.returncode != 0:
        print(f"[!] Warning/Error: {res.stderr.strip()[:300]}")
    else:
        if res.stdout.strip():
            print(f"    {res.stdout.strip()[:200]}")
    return res.returncode

def ensure_ico_icon(project_root: Path) -> Path:
    ico_path = project_root / "assets" / "logo.ico"
    png_path = project_root / "assets" / "logo.png"
    jpg_path = project_root / "assets" / "logo.jpg"
    
    # Prefer transparent logo.png if available, fallback to logo.jpg
    src_img = png_path if png_path.exists() else jpg_path
    if src_img.exists():
        log(f"Generating high-definition assets/logo.ico from {src_img.name} (transparent RGBA)...")
        try:
            im = Image.open(src_img)
            if im.mode != "RGBA":
                im = im.convert("RGBA")
            im.save(ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
            log("assets/logo.ico generated successfully.")
        except Exception as e:
            print(f"[!] Failed to convert icon: {e}")
    return ico_path

def copy_lean_python(host_py_dir: Path, target_py_dir: Path):
    """
    Copies a lean, fully functional portable Python runtime.
    Excludes heavyweight compiler test suites, docs, and unused dev packages.
    """
    target_py_dir.mkdir(parents=True, exist_ok=True)
    log(f"Copying core Python binaries from {host_py_dir}...")
    
    # 1. Root binaries and runtime DLLs
    for fn in ["python.exe", "pythonw.exe", "python3.dll", "python314.dll", "vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll"]:
        src = host_py_dir / fn
        if src.exists():
            shutil.copy2(src, target_py_dir / fn)

    # 2. Standard DLLs (exclude test/tcl)
    dlls_src = host_py_dir / "DLLs"
    if dlls_src.exists():
        log("Copying Python standard DLLs...")
        shutil.copytree(
            dlls_src, target_py_dir / "DLLs",
            ignore=shutil.ignore_patterns("_test*", "*tcl*", "*tk*"),
            dirs_exist_ok=True
        )

    # 3. Standard Library (exclude test, idlelib, turtledemo, tkinter)
    lib_src = host_py_dir / "Lib"
    target_lib = target_py_dir / "Lib"
    target_lib.mkdir(parents=True, exist_ok=True)
    log("Copying Python standard library (optimized)...")
    
    lib_ignore = shutil.ignore_patterns(
        "test", "idlelib", "turtledemo", "tkinter", "__pycache__", "*.pyc", "site-packages"
    )
    for item in lib_src.iterdir():
        if item.name.lower() in ["site-packages", "test", "idlelib", "turtledemo", "tkinter"]:
            continue
        dest = target_lib / item.name
        if item.is_dir():
            shutil.copytree(item, dest, ignore=lib_ignore, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dest)

    # 4. Target site-packages: bundle essential packages needed by TaliGent NextGen
    target_sp = target_lib / "site-packages"
    target_sp.mkdir(parents=True, exist_ok=True)

    appdata_roaming = Path(os.environ.get("APPDATA", "")) / "Python" / "Python314" / "site-packages"
    sp_sources = [
        lib_src / "site-packages",
        appdata_roaming
    ]

    essential_packages = [
        "websockets",
        "pydantic",
        "pydantic_core",
        "annotated_types",
        "typing_extensions.py",
        "typing_inspection",
        "mss",
        "PIL",
        "yaml",
        "_yaml",
        "aiohttp",
        "multidict",
        "yarl",
        "frozenlist",
        "aiosignal",
        "comtypes",
        "cv2",
        "numpy",
        "numpy.libs",
        "pynput",
        "uiautomation",
        "six.py",
        "_distutils_hack",
        "edge_tts",
        "tabulate",
        "speech_recognition",
        "aifc",
        "chunk",
        "audioop",
        "pypdf",
        "docx",
        "lxml",
        "httpx",
        "httpcore",
        "anyio",
        "h11",
        "sniffio",
        "attr",
        "attrs",
        "idna",
        "propcache",
        "aiohappyeyeballs",
        "certifi",
        "pip",
        "setuptools"
    ]

    log("Bundling essential dependencies into portable site-packages...")
    copied_count = 0
    for pkg in essential_packages:
        found = False
        for sp_src in sp_sources:
            if not sp_src.exists():
                continue
            src_item = sp_src / pkg
            if src_item.exists():
                dest_item = target_sp / pkg
                if src_item.is_dir():
                    shutil.copytree(
                        src_item, dest_item,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests", "*.pdb"),
                        dirs_exist_ok=True
                    )
                else:
                    shutil.copy2(src_item, dest_item)
                # Also copy .dist-info if present
                base_name = pkg.replace(".py", "")
                for dist_info in sp_src.glob(f"{base_name}-*.dist-info"):
                    shutil.copytree(dist_info, target_sp / dist_info.name, dirs_exist_ok=True)
                found = True
                copied_count += 1
                break
        if not found:
            print(f"    [-] Optional/absent package: {pkg}")

    # Preserve native delvewheel *.libs directories and single-file _yaml*.pyd extensions
    for sp_src in sp_sources:
        if not sp_src.exists():
            continue
        for libs_dir in sp_src.glob("*.libs"):
            if libs_dir.is_dir():
                dest_libs = target_sp / libs_dir.name
                if not dest_libs.exists():
                    shutil.copytree(
                        libs_dir, dest_libs,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pdb"),
                        dirs_exist_ok=True
                    )
        for ext_pyd in sp_src.glob("_yaml*.pyd"):
            if ext_pyd.is_file() and not (target_sp / ext_pyd.name).exists():
                shutil.copy2(ext_pyd, target_sp / ext_pyd.name)

    log(f"Successfully packaged {copied_count} essential Python modules.")

    # Isolated runtime self-test (ensures no missing DLLs such as numpy.libs on clean PCs)
    portable_py_exe = target_py_dir / "python.exe"
    if portable_py_exe.exists():
        test_env = os.environ.copy()
        test_env["PYTHONNOUSERSITE"] = "1"
        test_env["PYTHONHOME"] = str(target_py_dir)
        test_env.pop("PYTHONPATH", None)
        test_env.pop("VIRTUAL_ENV", None)
        test_code = (
            "import numpy, cv2, PIL, mss, websockets, pydantic, yaml, aiohttp, edge_tts, "
            "speech_recognition, pypdf, docx; print('PORTABLE_PYTHON_OK')"
        )
        res = subprocess.run(
            [str(portable_py_exe), "-s", "-c", test_code],
            env=test_env,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0 or "PORTABLE_PYTHON_OK" not in (res.stdout or ""):
            if res.stdout:
                print(res.stdout)
            if res.stderr:
                print(res.stderr)
            raise RuntimeError(
                f"Portable Python isolated self-test failed (exit={res.returncode})."
            )
        log("[✓] Portable Python isolated self-test passed (numpy/cv2/core DLLs verified).")

def setup_clean_production_data(project_root: Path, target_data: Path, include_xtts_models: bool = False, include_pro: bool = False):
    """
    Creates a completely clean, sanitized data directory for release.
    Guarantees no personal API keys, phone numbers, WhatsApp sessions, or chat history leak.
    Optionally bundles Pro extensions and offline XTTS-v2 models when building the Pro edition.
    """
    target_data.mkdir(parents=True, exist_ok=True)
    (target_data / "custom_skills").mkdir(exist_ok=True)
    (target_data / "sessions").mkdir(exist_ok=True)
    (target_data / "whatsapp_media").mkdir(exist_ok=True)
    (target_data / "whatsapp_auth").mkdir(exist_ok=True)
    (target_data / "user_profile").mkdir(exist_ok=True)
    (target_data / "voices").mkdir(exist_ok=True)
    if include_pro:
        (target_data / "voices_env" / "models" / "xtts_v2").mkdir(parents=True, exist_ok=True)

    # 1. Clean fresh sessions.json (empty list)
    (target_data / "sessions.json").write_text("[]\n", encoding="utf-8")
    (target_data / "memory.json").write_text("{}\n", encoding="utf-8")

    # 2. Clean fresh providers.json (default presets, no personal keys)
    clean_providers = {
        "active_provider_id": "lm_studio",
        "auto_compact_context": True,
        "providers": [
            {
                "id": "lm_studio",
                "name": "LM Studio Local",
                "type": "lm_studio",
                "base_url": "http://127.0.0.1:1234/v1",
                "api_key": "",
                "default_model": "qwen2.5-coder-32b-instruct",
                "is_active": True
            },
            {
                "id": "openai",
                "name": "OpenAI Official",
                "type": "openai",
                "base_url": "https://api.openai.com/v1",
                "api_key": "",
                "default_model": "gpt-4o",
                "is_active": False
            },
            {
                "id": "custom",
                "name": "Custom OpenAI-Compatible",
                "type": "custom",
                "base_url": "http://localhost:8000/v1",
                "api_key": "",
                "default_model": "",
                "is_active": False
            }
        ]
    }
    (target_data / "providers.json").write_text(json.dumps(clean_providers, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. Clean fresh connectors_config.json (WhatsApp disconnected, no personal phones, no ElevenLabs key)
    clean_connectors = {
        "whatsapp": {
            "enabled": False,
            "mode": "self-chat",
            "allowed_users": [],
            "forward_to_engine": True,
            "allow_pc_control": True,
            "auto_connect": False,
            "session_timeout": 3600,
            "activation_keywords": [],
            "response_header": "🤖 TaliGent",
            "voice_mode": "fast",
            "voice_sample": "default_arabic.wav",
            "voice_speed": 1.0,
            "voice_temperature": 0.3,
            "voice_gender": "male",
            "edge_voice_id": "ar-JO-TaimNeural",
            "eleven_voice_id": "TX3LPaxmHKxFdv7VOQHJ",
            "eleven_api_key": ""
        },
        "telegram": {
            "enabled": False,
            "bot_token": "",
            "allowed_chats": [],
            "polling_interval": 1.0
        }
    }
    (target_data / "connectors_config.json").write_text(json.dumps(clean_connectors, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Clean tools_config.json
    (target_data / "tools_config.json").write_text('{\n  "disabled_tools": []\n}\n', encoding="utf-8")

    # 5. Clean assistants.json, souls.json, and public voice catalogs
    for cfg in ["assistants.json", "souls.json", "edge_voices.json", "elevenlabs_voices.json"]:
        src_c = project_root / "data" / cfg
        if src_c.exists():
            shutil.copy2(src_c, target_data / cfg)

    if not include_pro:
        log("Core Open-Source Edition selected: skipping Pro voice cloning runtime & BrainDB Pro packs.")
        return

    # 6. Pro Edition: Bundle neutral Pro voice samples & XTTS runtime
    pro_samples_src = project_root / "pro_extensions" / "voice_pro" / "samples"
    if pro_samples_src.exists():
        for wav in pro_samples_src.glob("*.wav"):
            shutil.copy2(wav, target_data / "voices" / wav.name)

    target_ve = target_data / "voices_env"
    target_ve.mkdir(parents=True, exist_ok=True)
    for vf in ["python.exe", "pythonw.exe", "python3.dll", "python311.dll", "vcruntime140.dll", "vcruntime140_1.dll"]:
        src_vf = project_root / "data" / "voices_env" / vf
        if src_vf.exists():
            shutil.copy2(src_vf, target_ve / vf)

    ve_ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "licenses", "tests")
    for sub in ["DLLs", "Scripts", "Lib"]:
        src_sub = project_root / "data" / "voices_env" / sub
        dst_sub = target_ve / sub
        if src_sub.exists():
            log(f"Bundling full standalone voices_env/{sub} directory for Pro local XTTS voice cloning...")
            if dst_sub.exists():
                shutil.rmtree(dst_sub, ignore_errors=True)
            shutil.copytree(src_sub, dst_sub, ignore=ve_ignore, dirs_exist_ok=True)

    (target_ve / "pyvenv.cfg").unlink(missing_ok=True)

    if include_xtts_models:
        log("Bundling full offline XTTS-v2 model files (~1.8 GB)...")
        src_xtts = project_root / "data" / "voices_env" / "models" / "xtts_v2"
        dst_xtts = target_data / "voices_env" / "models" / "xtts_v2"
        if src_xtts.exists():
            for item in src_xtts.iterdir():
                if item.is_file():
                    shutil.copy2(item, dst_xtts / item.name)
            log("Full offline XTTS-v2 model bundled successfully.")
        else:
            log("[!] Source XTTS directory not found; skipping model copy.")

def main():
    project_root = Path(__file__).resolve().parent
    dist_dir = project_root / "dist_release" / "TaliGent-NextGen"

    print("=" * 75)
    print("      🚀 TaliGent NextGen — Standalone Production Application Packager")
    print("=" * 75)
    print(f"[*] Project Source: {project_root}")
    print(f"[*] Target Package: {dist_dir}\n")

    # Check available disk space on target package drive
    target_drive = dist_dir.drive or "D:"
    try:
        free_bytes = shutil.disk_usage(f"{target_drive}\\").free
        free_gb = free_bytes / (1024 ** 3)
        print(f"[*] Disk Space on {target_drive}: {free_gb:.2f} GB Free")
    except Exception:
        free_gb = 10.0

    has_pro_dir = (project_root / "pro_extensions").is_dir()
    include_pro = ("--edition=pro" in sys.argv) or (has_pro_dir and "--edition=core" not in sys.argv)
    include_models = False

    if include_pro:
        print("🎙️ Pro Edition — Offline Voice Cloning Models Packaging Option:")
        print("  [1] Lightweight Pro Package (No offline XTTS weights, downloads on demand)")
        print("  [2] Complete Offline Pro Package (Bundles voices_env + XTTS-v2 ~1.8GB) [Default]")
        try:
            model_choice = input("Select packaging option [1 or 2] (Default: 2): ").strip()
        except (EOFError, KeyboardInterrupt):
            model_choice = "2"
        include_models = (model_choice != "1")
        if include_models and free_gb < 2.5:
            print(f"\n[!] WARNING: Low disk space detected on {target_drive} ({free_gb:.2f} GB free).")
            confirm = input("    Do you want to continue anyway? [y/N]: ").strip().lower()
            if confirm != "y":
                include_models = False
    else:
        print("🌱 Packaging TaliGent Core (Open-Source Edition)...")
    print()

    # 1. Clean previous package
    if dist_dir.exists():
        log("Cleaning previous release directory...")
        shutil.rmtree(dist_dir, ignore_errors=True)
    dist_dir.mkdir(parents=True, exist_ok=True)

    # 2. Icon verification / generation
    ico_path = ensure_ico_icon(project_root)

    # 3. Build Web UI
    web_ui_dir = project_root / "web_ui"
    log("Building Production Web UI (React/Vite)...")
    if (web_ui_dir / "package.json").exists():
        run_cmd("npm run build", cwd=str(web_ui_dir))

    # 4. Copy Application Code & Assets (Excluding all personal and legacy files)
    log("Bundling Application Modules (Sanitized)...")
    ignore_clean = shutil.ignore_patterns(
        "__pycache__", "*.pyc", ".git", ".vscode", "sessions", "auth_info_baileys",
        "*.log", "legacy_pyqt_archive", "dist_release", "node_modules", ".taligent",
        "user_profile", "whatsapp_auth"
    )

    core_dirs = ["assets", "config", "connectors", "core", "scripts", "skills", "tools", "vision", "voice_studio"]
    if include_pro and (project_root / "pro_extensions").exists():
        core_dirs.append("pro_extensions")
    for d in core_dirs:
        src = project_root / d
        if src.exists():
            shutil.copytree(src, dist_dir / d, ignore=ignore_clean, dirs_exist_ok=True)

    # Copy WhatsApp Bridge node_modules specifically (required by bridge.mjs)
    wa_bridge_src = project_root / "connectors" / "whatsapp" / "bridge" / "node_modules"
    wa_bridge_dst = dist_dir / "connectors" / "whatsapp" / "bridge" / "node_modules"
    if wa_bridge_src.exists():
        log("Bundling WhatsApp Bridge runtime modules...")
        shutil.copytree(wa_bridge_src, wa_bridge_dst, dirs_exist_ok=True)

    # Copy Web UI (dist + electron)
    target_web_ui = dist_dir / "web_ui"
    target_web_ui.mkdir(parents=True, exist_ok=True)
    if (web_ui_dir / "dist").exists():
        shutil.copytree(web_ui_dir / "dist", target_web_ui / "dist", dirs_exist_ok=True)
    if (web_ui_dir / "electron").exists():
        shutil.copytree(web_ui_dir / "electron", target_web_ui / "electron", ignore=ignore_clean, dirs_exist_ok=True)
    if (web_ui_dir / "package.json").exists():
        shutil.copy2(web_ui_dir / "package.json", target_web_ui / "package.json")

    # Copy Root Scripts & Utilities (Clean and unified, including CLI engine & docs)
    for root_file in [
        "headless_server.py", "run_desktop.py", "run_desktop.bat",
        "cli_launcher.py", "run_cli.bat", "CLI_HELP.md", "requirements.txt",
        "doctor.py", "doctor.bat", "install_app.py", "install_app.bat", "README.md", "README.ar.md"
    ]:
        src_f = project_root / root_file
        if src_f.exists():
            shutil.copy2(src_f, dist_dir / root_file)

    # 5. Bundle Runtime Environments (Zero installation for target user)
    runtime_dir = dist_dir / "runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)

    # A. Bundle Standalone Electron Runtime
    electron_src = web_ui_dir / "node_modules" / "electron" / "dist"
    if electron_src.exists():
        log("Bundling Portable Electron Desktop Runtime...")
        shutil.copytree(electron_src, runtime_dir / "electron", dirs_exist_ok=True)

    # B. Bundle Node.js Portable Binary
    node_exe_candidates = [
        Path(shutil.which("node.exe") or ""),
        Path(r"C:\Program Files\nodejs\node.exe"),
        project_root / "bin" / "node.exe"
    ]
    node_src = next((p for p in node_exe_candidates if p and p.exists()), None)
    if node_src:
        log(f"Bundling Portable Node.js Binary ({node_src.name})...")
        node_target_dir = runtime_dir / "node"
        node_target_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(node_src, node_target_dir / "node.exe")

    # C. Bundle Python Portable Environment (Lean & Optimized)
    host_py_dir = Path(sys.executable).parent
    copy_lean_python(host_py_dir, runtime_dir / "python")

    # D. Bundle FFmpeg media conversion binary
    ffmpeg_candidates = [
        project_root / "runtime" / "ffmpeg" / "ffmpeg.exe",
        project_root / "dist_release" / "TaliGent-NextGen" / "runtime" / "ffmpeg" / "ffmpeg.exe",
        Path(shutil.which("ffmpeg.exe") or "")
    ]
    ffmpeg_src = next((p for p in ffmpeg_candidates if p and p.exists()), None)
    if ffmpeg_src:
        log(f"Bundling Portable FFmpeg Binary ({ffmpeg_src})...")
        ffmpeg_target_dir = runtime_dir / "ffmpeg"
        ffmpeg_target_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ffmpeg_src, ffmpeg_target_dir / "ffmpeg.exe")

    # 6. Sanitize and initialize data/ folder cleanly
    log("Sanitizing production data/ directory (Privacy & Security Cleanse)...")
    setup_clean_production_data(project_root, dist_dir / "data", include_xtts_models=include_models, include_pro=include_pro)

    # 7. Create Master Desktop Launcher with Icon
    log("Creating Standalone Master Executable Launcher & Desktop Shortcut...")

    # Main Start Launcher (Direct Double-Click to run anywhere)
    # Includes self-initializing first-run setup: automatically creates desktop shortcut
    # and validates Edge-TTS neural engine health on first launch
    start_app_bat = """@echo off
title TaliGent NextGen
chcp 65001 >nul
cd /d "%~dp0"

REM Configure local portable runtimes on PATH & SSL environment
if exist "%~dp0runtime\\python\\python.exe" (
    set "PATH=%~dp0runtime\\python;%~dp0runtime\\python\\Lib\\site-packages;%~dp0runtime\\python\\Lib\\site-packages\\numpy.libs;%~dp0runtime\\node;%~dp0runtime\\ffmpeg;%PATH%"
    set "PYTHONEXECUTABLE=%~dp0runtime\\python\\python.exe"
    set "PYTHONHOME=%~dp0runtime\\python"
    set "PYTHONNOUSERSITE=1"
    set "SSL_CERT_FILE=%~dp0runtime\\python\\Lib\\site-packages\\certifi\\cacert.pem"
)

REM First-run automatic initialization: Create desktop shortcut & verify environment
if not exist "%~dp0.initialized" (
    echo [*] First-time launch initialization...
    echo [*] Creating Desktop shortcut...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $desktop = [Environment]::GetFolderPath('Desktop'); $s = $ws.CreateShortcut((Join-Path $desktop 'TaliGent NextGen.lnk')); $s.TargetPath = '%~dp0Start-TaliGent.bat'; $s.WorkingDirectory = '%~dp0'; $s.IconLocation = '%~dp0assets\\logo.ico'; $s.Description = 'TaliGent NextGen Autonomous AI Assistant'; $s.Save()" >nul 2>&1
    
    REM Verify Edge-TTS module health in portable python
    if exist "%~dp0runtime\\python\\python.exe" (
        "%~dp0runtime\\python\\python.exe" -c "import edge_tts.constants; print('Edge-TTS ready')" >nul 2>&1
    )
    echo 1 > "%~dp0.initialized"
    echo [✓] Initialization complete!
    echo.
)

REM Launch interactive multilingual desktop runner
if exist "%~dp0runtime\\python\\python.exe" (
    "%~dp0runtime\\python\\python.exe" run_desktop.py %*
) else (
    python run_desktop.py %*
)

if errorlevel 1 (
    echo.
    echo [!] Notice: The application exited. Press any key to close.
    pause >nul
)
"""
    (dist_dir / "Start-TaliGent.bat").write_text(start_app_bat, encoding="utf-8")

    # Windows Shortcut Creator with Custom Icon
    shortcut_creator_bat = r'''@echo off
title Create TaliGent NextGen Desktop Shortcut
chcp 65001 >nul
cd /d "%~dp0"

set "TARGET_DIR=%~dp0"
set "ICON_FILE=%~dp0assets\logo.ico"

powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $desktop = [Environment]::GetFolderPath('Desktop'); $s = $ws.CreateShortcut((Join-Path $desktop 'TaliGent NextGen.lnk')); $s.TargetPath = '%~dp0Start-TaliGent.bat'; $s.WorkingDirectory = '%~dp0'; $s.IconLocation = '%ICON_FILE%'; $s.Description = 'TaliGent NextGen Autonomous AI Assistant'; $s.Save()"
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('%~dp0TaliGent NextGen.lnk'); $s.TargetPath = '%~dp0Start-TaliGent.bat'; $s.WorkingDirectory = '%~dp0'; $s.IconLocation = '%ICON_FILE%'; $s.Description = 'TaliGent NextGen Autonomous AI Assistant'; $s.Save()"

echo.
echo ==============================================================================
echo  [OK] Shortcut 'TaliGent NextGen.lnk' created with custom logo on your Desktop!
echo ==============================================================================
echo.
ping 127.0.0.1 -n 3 >nul
'''
    (dist_dir / "Create-Desktop-Shortcut.bat").write_text(shortcut_creator_bat, encoding="utf-8")

    # Run shortcut creator once so the folder immediately has the .lnk ready
    run_cmd(str(dist_dir / "Create-Desktop-Shortcut.bat"), cwd=str(dist_dir))

    print("\n" + "=" * 75)
    print("🎉 FULL APPLICATION STANDALONE PACKAGING COMPLETE!")
    print(f"📍 Package Location: {dist_dir}")
    print(f"🖼️ Application Icon: {ico_path}")
    print("💡 To run on any PC: Simply copy the folder and double-click 'Start-TaliGent.bat' or 'TaliGent NextGen.lnk'")
    print("=" * 75)

if __name__ == "__main__":
    main()
