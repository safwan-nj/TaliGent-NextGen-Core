"""
TaliGent NextGen — Dedicated Desktop Application Launcher.
Runs the application as a standalone desktop app (outside the browser).
Features interactive service detection (prompt to restart or keep running servers),
and multilingual wizard support (English default, German, Arabic).
"""

import sys
import os
import subprocess
import time
import socket
import urllib.request
import json
from typing import Dict, List, Optional, Tuple

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        if sys.stdout and hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        if sys.stderr and hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from core.paths import build_isolated_subprocess_env, suppress_windows_dll_popups
from pathlib import Path

suppress_windows_dll_popups()

WEB_UI_DIR = os.path.join(PROJECT_ROOT, "web_ui")

# Check for bundled portable runtimes
PORTABLE_PYTHON = os.path.join(PROJECT_ROOT, "runtime", "python", "python.exe")
if os.path.exists(PORTABLE_PYTHON):
    # Always prioritize bundled python for sub-processes spawned by launcher
    ACTUAL_PYTHON = PORTABLE_PYTHON
else:
    ACTUAL_PYTHON = sys.executable

# Multilingual UI strings for the wizard
TRANSLATIONS = {
    "en": {
        "title": "🔍 Active TaliGent services / servers detected:",
        "port": "Port",
        "pid": "Process ID (PID)",
        "command": "Command",
        "options_header": "Options:",
        "opt_1": "[1] Yes, terminate existing servers and restart cleanly (Recommended)",
        "opt_2": "[2] No, keep currently running servers and open desktop UI immediately",
        "opt_3": "[3] Cancel and exit completely",
        "prompt": "Choose the desired action [1/2/3] (default: 1): ",
        "terminating": "\n[Launcher] Shutting down previous servers to ensure a clean start...",
        "terminating_proc": " - Terminating process {pid} ({label})...",
        "term_success": "[Launcher] Successfully terminated existing processes.",
        "keeping": "\n[Launcher] Keeping active servers and attaching interface directly...",
        "cancelled": "\n[Launcher] Launch cancelled by user.",
        "starting_backend": "[Launcher] Starting TaliGent Headless Bus Server...",
        "starting_static_frontend": "[Launcher] Starting Production Static Frontend Server (port 3000)...",
        "starting_vite_frontend": "[Launcher] Starting Vite Frontend Server...",
        "starting_electron": "[Launcher] Starting TaliGent Electron Desktop Windows (Transparent Droplet & Spotlight)...",
        "opening_window": "[Launcher] Opening Desktop Application Window at {url}...",
        "opened_browser": "[Launcher] Opened in default web browser at {url}"
    },
    "de": {
        "title": "🔍 Aktive TaliGent-Dienste / Server wurden erkannt:",
        "port": "Port",
        "pid": "Prozess-ID (PID)",
        "command": "Befehl",
        "options_header": "Optionen:",
        "opt_1": "[1] Ja, bestehende Server beenden und sauber neu starten (Empfohlen)",
        "opt_2": "[2] Nein, laufende Server beibehalten und Desktop-Oberfläche sofort öffnen",
        "opt_3": "[3] Abbrechen und vollständig beenden",
        "prompt": "Wählen Sie die gewünschte Aktion [1/2/3] (Standard: 1): ",
        "terminating": "\n[Launcher] Beende vorherige Server für einen sauberen Neustart...",
        "terminating_proc": " - Beende Prozess {pid} ({label})...",
        "term_success": "[Launcher] Vorherige Prozesse erfolgreich beendet.",
        "keeping": "\n[Launcher] Laufende Server beibehalten, Desktop-UI wird gestartet...",
        "cancelled": "\n[Launcher] Start durch Benutzer abgebrochen.",
        "starting_backend": "[Launcher] Starte TaliGent Headless Bus Server...",
        "starting_static_frontend": "[Launcher] Starte statischen Produktions-Webserver (Port 3000)...",
        "starting_vite_frontend": "[Launcher] Starte Vite Frontend-Server...",
        "starting_electron": "[Launcher] Starte TaliGent Electron Desktop Fenster...",
        "opening_window": "[Launcher] Öffne Desktop-Anwendungsfenster unter {url}...",
        "opened_browser": "[Launcher] Im Standard-Webbrowser geöffnet unter {url}"
    },
    "ar": {
        "title": "🔍 تم العثور على خوادم وخدمات سابقة لـ TaliGent قيد التشغيل بالفعل:",
        "port": "المنفذ",
        "pid": "معرف العملية (PID)",
        "command": "الأمر",
        "options_header": "الخيارات المتاحة:",
        "opt_1": "[1] نعم، قم بإنهاء الخوادم السابقة وإعادة تشغيلها من جديد بنظافة (موصى به)",
        "opt_2": "[2] لا، استمر باستخدام الخوادم الحالية وافتح واجهة سطح المكتب فوراً",
        "opt_3": "[3] إلغاء الأمر والخروج نهائياً",
        "prompt": "اختر الإجراء المطلوب [1/2/3] (الافتراضي: 1): ",
        "terminating": "\n[Launcher] جارٍ إنهاء الخوادم السابقة لتحرير المنافذ وإعادة التشغيل بنظافة...",
        "terminating_proc": " - إنهاء العملية {pid} ({label})...",
        "term_success": "[Launcher] تم إنهاء العمليات السابقة بنجاح.",
        "keeping": "\n[Launcher] سيتم الإبقاء على الخوادم العاملة وفتح الواجهة مباشرة...",
        "cancelled": "\n[Launcher] تم إلغاء التشغيل بناءً على طلبك.",
        "starting_backend": "[Launcher] جارٍ تشغيل خادم TaliGent Headless Bus Server...",
        "starting_static_frontend": "[Launcher] جارٍ تشغيل خادم الواجهة الإنتاجي المستقر (المنفذ 3000)...",
        "starting_vite_frontend": "[Launcher] جارٍ تشغيل خادم Vite للواجهة...",
        "starting_electron": "[Launcher] جارٍ تشغيل نوافذ إلكترون لسطح المكتب (المساعد والـ Spotlight)...",
        "opening_window": "[Launcher] جارٍ فتح نافذة تطبيق سطح المكتب على {url}...",
        "opened_browser": "[Launcher] تم الفتح في متصفح الويب الافتراضي على {url}"
    }
}

def resolve_language() -> str:
    """Determine the wizard language from CLI flag, environment, or saved settings."""
    for arg in sys.argv:
        if arg in ("--lang=ar", "--ar"): return "ar"
        if arg in ("--lang=de", "--de"): return "de"
        if arg in ("--lang=en", "--en"): return "en"
    
    # Check TALIGENT_LANG environment variable
    env_lang = os.environ.get("TALIGENT_LANG", "").lower().strip()
    if env_lang in ("ar", "arabic"): return "ar"
    if env_lang in ("de", "german", "deutsch"): return "de"
    if env_lang in ("en", "english"): return "en"

    # Default to English
    return "en"

def is_port_in_use(port: int) -> bool:
    for host in ('127.0.0.1', 'localhost'):
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            continue
    return False

def get_listening_pids() -> Dict[int, int]:
    """Retrieve mapping of port -> PID for active listening TCP ports."""
    pids = {}
    try:
        out = subprocess.check_output(['netstat', '-ano', '-p', 'tcp'], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[3].upper() == 'LISTENING':
                addr, pid_str = parts[1], parts[4]
                try:
                    port = int(addr.split(':')[-1])
                    pid = int(pid_str)
                    if pid > 0:
                        pids[port] = pid
                except ValueError:
                    continue
    except Exception:
        pass
    return pids

def get_process_info(pid: int) -> Dict[str, str]:
    """Get descriptive details (name, command line) for a process."""
    info = {"name": f"PID {pid}", "cmdline": ""}
    if sys.platform == "win32":
        try:
            ps_script = f"Get-CimInstance Win32_Process -Filter {chr(34)}ProcessId = {pid}{chr(34)} | Select-Object -Property Name, CommandLine | ConvertTo-Json -Compress"
            out = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', ps_script], text=True, stderr=subprocess.DEVNULL).strip()
            if out:
                data = json.loads(out)
                info["name"] = data.get("Name") or f"PID {pid}"
                info["cmdline"] = (data.get("CommandLine") or "").strip()
        except Exception:
            pass
    return info

def kill_process_tree(pid: int) -> bool:
    """Gracefully or forcefully terminate process and its child processes."""
    if sys.platform == "win32":
        try:
            res = subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True, text=True)
            return res.returncode == 0
        except Exception:
            return False
    else:
        try:
            import signal
            os.kill(pid, signal.SIGTERM)
            return True
        except Exception:
            return False

def check_and_prompt_existing_servers(t: Dict[str, str]):
    """
    Detects if any previous TaliGent backend or frontend servers are already running.
    Prompts the user interactively in their chosen language to decide whether to restart or keep them.
    """
    listening_pids = get_listening_pids()
    server_ports = {
        8765: "TaliGent Headless Bus Server (Python/WebSocket)",
        3000: "Frontend Server (Web UI / Vite / Static)"
    }

    running_found = []
    for port, label in server_ports.items():
        if port in listening_pids:
            pid = listening_pids[port]
            info = get_process_info(pid)
            running_found.append({
                "port": port,
                "label": label,
                "pid": pid,
                "name": info["name"],
                "cmdline": info["cmdline"]
            })

    if not running_found:
        return

    # Non-interactive CLI flag override
    if "--force-restart" in sys.argv:
        print("\n[Launcher] --force-restart flag detected. Terminating existing instances...")
        for srv in running_found:
            kill_process_tree(srv["pid"])
        time.sleep(1.0)
        return
    elif "--keep-existing" in sys.argv:
        print("\n[Launcher] --keep-existing flag detected. Attaching to running instances...")
        return

    print("\n" + "=" * 65)
    print(f" {t['title']}")
    print("=" * 65)
    for idx, srv in enumerate(running_found, 1):
        print(f" {idx}. [{srv['label']}]")
        print(f"    - {t['port']}: {srv['port']}  |  {t['pid']}: {srv['pid']} ({srv['name']})")
        if srv["cmdline"]:
            cmd_preview = srv["cmdline"][:100] + ("..." if len(srv["cmdline"]) > 100 else "")
            print(f"    - {t['command']}: {cmd_preview}")
        print()

    print(t["options_header"])
    print(f" {t['opt_1']}")
    print(f" {t['opt_2']}")
    print(f" {t['opt_3']}")
    print("-" * 65)

    try:
        choice = input(t["prompt"]).strip()
    except (EOFError, KeyboardInterrupt):
        choice = "1"

    if choice in ("", "1"):
        print(t["terminating"])
        for srv in running_found:
            print(t["terminating_proc"].format(pid=srv['pid'], label=srv['label']))
            kill_process_tree(srv["pid"])
        time.sleep(1.2)
        print(t["term_success"])
    elif choice == "2":
        print(t["keeping"])
    else:
        print(t["cancelled"])
        sys.exit(0)

def check_and_prompt_dependencies(lang: str = "en"):
    """Verify core runtime libraries, WhatsApp bridge dependencies, and voice cloning environment on startup."""
    if "--skip-dep-check" in sys.argv:
        return

    missing_core = []
    broken_core = []
    core_map = {
        "websockets": "websockets",
        "pydantic": "pydantic",
        "mss": "mss",
        "PIL": "Pillow",
        "yaml": "PyYAML",
        "aiohttp": "aiohttp",
        "edge_tts": "edge-tts",
        "speech_recognition": "SpeechRecognition",
        "numpy": "numpy",
        "cv2": "opencv-python",
        "pypdf": "pypdf",
        "docx": "python-docx",
    }
    check_code = (
        "import importlib.util\n"
        "missing, broken = [], []\n"
        + "\n".join(
            [
                f"try:\n __import__('{mod}')\nexcept Exception:\n "
                f"(broken if importlib.util.find_spec('{mod}') is not None else missing).append('{pkg}')"
                for mod, pkg in core_map.items()
            ]
        )
        + "\nprint(','.join(missing) + '|' + ','.join(broken))"
    )
    py_check_env = os.environ.copy()
    if os.path.exists(PORTABLE_PYTHON) and os.path.normcase(ACTUAL_PYTHON) == os.path.normcase(PORTABLE_PYTHON):
        py_check_env["PYTHONNOUSERSITE"] = "1"
    try:
        res = subprocess.run([ACTUAL_PYTHON, "-s", "-c", check_code], capture_output=True, text=True, env=py_check_env)
        out = (res.stdout or "").strip()
        if "|" in out:
            m_part, b_part = out.split("|", 1)
            missing_core = [x for x in m_part.split(",") if x]
            broken_core = [x for x in b_part.split(",") if x]
        elif out:
            missing_core = [x for x in out.split(",") if x]
    except Exception:
        pass

    wa_bridge_dir = os.path.join(PROJECT_ROOT, "connectors", "whatsapp", "bridge")
    missing_wa_bridge = not os.path.exists(os.path.join(wa_bridge_dir, "node_modules", "@whiskeysockets", "baileys"))

    from core.features import feature_manager
    voices_env_dir = os.path.join(PROJECT_ROOT, "data", "voices_env")
    voices_py = os.path.join(voices_env_dir, "python.exe")
    if not os.path.exists(voices_py):
        voices_py = os.path.join(voices_env_dir, "Scripts", "python.exe")

    def _has_nvidia_gpu() -> bool:
        try:
            kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}
            p_gpu = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=5, **kw)
            return p_gpu.returncode == 0 and "GPU" in (p_gpu.stdout or "")
        except Exception:
            return False

    missing_voice_pkgs = []
    needs_cuda_torch = False
    voices_env_vars = None
    if feature_manager.is_enabled("voice_cloning_xtts") and os.path.exists(voices_py):
        voices_env_vars = build_isolated_subprocess_env(Path(voices_py))
        v_map = {"torch": "torch", "soundfile": "soundfile", "TTS": "TTS", "transformers": "transformers==4.46.3"}
        v_code = "missing = []; cpu_only = False;\n" + "\n".join(
            [
                f"try:\n _m = __import__('{mod}')\n if '{mod}' == 'torch' and getattr(getattr(_m, 'version', None), 'cuda', None) is None: cpu_only = True\nexcept Exception:\n missing.append('{pkg}')"
                for mod, pkg in v_map.items()
            ]
        ) + "\nprint(','.join(missing) + ('|TORCH_CPU_ONLY' if cpu_only else ''))"
        try:
            res_v = subprocess.run(
                [voices_py, "-c", v_code],
                capture_output=True,
                text=True,
                env=voices_env_vars,
                cwd=voices_env_dir,
            )
            out_v = (res_v.stdout or "").strip()
            cpu_only_flag = "|TORCH_CPU_ONLY" in out_v
            missing_part = out_v.split("|", 1)[0]
            if missing_part:
                missing_voice_pkgs = [x for x in missing_part.split(",") if x]
            if _has_nvidia_gpu() and ("torch" in missing_voice_pkgs or cpu_only_flag):
                needs_cuda_torch = True
                missing_voice_pkgs = [x for x in missing_voice_pkgs if x != "torch"]
                missing_voice_pkgs.append("torch (CUDA cu124)")
        except Exception:
            pass

    all_broken_or_missing_core = list(dict.fromkeys(missing_core + broken_core))
    if not all_broken_or_missing_core and not missing_wa_bridge and not missing_voice_pkgs:
        return

    print("\n" + "=" * 65)
    if lang == "ar":
        print(" ⚠️  تم اكتشاف بعض المكتبات أو المكونات الناقصة قبل التشغيل:")
        if missing_core:
            print(f"   • مكتبات المساعد الأساسية الناقصة: {', '.join(missing_core)}")
        if broken_core:
            print(f"   • مكتبات متضررة أو ينقصها ملفات DLL: {', '.join(broken_core)}")
        if missing_wa_bridge:
            print("   • حزم جسر واتساب (Baileys Node.js modules)")
        if missing_voice_pkgs:
            print(f"   • مكتبات بيئة استنساخ الصوت (voices_env): {', '.join(missing_voice_pkgs)}")
        prompt_msg = "\nهل ترغب في تحميل وتثبيت/إصلاح النواقص الآن تلقائياً؟ [Y/n]: "
    elif lang == "de":
        print(" ⚠️  Einige erforderliche Bibliotheken fehlen oder sind beschädigt:")
        if missing_core:
            print(f"   • Kernbibliotheken: {', '.join(missing_core)}")
        if broken_core:
            print(f"   • Beschädigte DLL-Pakete: {', '.join(broken_core)}")
        if missing_wa_bridge:
            print("   • WhatsApp-Bridge-Module (Baileys)")
        if missing_voice_pkgs:
            print(f"   • Sprachklon-Umgebung (voices_env): {', '.join(missing_voice_pkgs)}")
        prompt_msg = "\nMöchten Sie die fehlenden Komponenten jetzt automatisch installieren? [Y/n]: "
    else:
        print(" ⚠️  Missing or broken libraries/components detected:")
        if missing_core:
            print(f"   • Core Python packages (missing): {', '.join(missing_core)}")
        if broken_core:
            print(f"   • Core Python packages (broken DLLs): {', '.join(broken_core)}")
        if missing_wa_bridge:
            print("   • WhatsApp Bridge modules (Baileys Node.js)")
        if missing_voice_pkgs:
            print(f"   • Voice Cloning environment (voices_env): {', '.join(missing_voice_pkgs)}")
        prompt_msg = "\nWould you like to download and install/repair the components now? [Y/n]: "
    print("=" * 65)

    try:
        ans = input(prompt_msg).strip().lower()
    except (EOFError, KeyboardInterrupt):
        ans = "y"

    if ans not in ("n", "no", "nein", "لا"):
        if missing_core:
            print(f"[*] Installing missing core packages: {', '.join(missing_core)}...")
            subprocess.run([ACTUAL_PYTHON, "-m", "pip", "install", *missing_core, "--no-warn-script-location"], env=py_check_env)
        if broken_core:
            print(f"[*] Repairing broken core DLL packages: {', '.join(broken_core)}...")
            subprocess.run([ACTUAL_PYTHON, "-m", "pip", "install", "--force-reinstall", *broken_core, "--no-warn-script-location"], env=py_check_env)
        if missing_wa_bridge and os.path.exists(os.path.join(wa_bridge_dir, "package.json")):
            print("[*] Installing WhatsApp Bridge Node.js packages...")
            npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
            subprocess.run([npm_cmd, "install"], cwd=wa_bridge_dir, shell=True)
        if missing_voice_pkgs and os.path.exists(voices_py):
            pypi_voice_pkgs = [p for p in missing_voice_pkgs if p not in ("torch", "torch (CUDA cu124)")]
            if pypi_voice_pkgs:
                print(f"[*] Installing voice cloning packages in voices_env: {', '.join(pypi_voice_pkgs)}...")
                subprocess.run(
                    [voices_py, "-m", "pip", "install", *pypi_voice_pkgs, "--no-warn-script-location"],
                    env=voices_env_vars,
                    cwd=voices_env_dir,
                )
            if needs_cuda_torch:
                print("[*] Installing CUDA PyTorch (cu124) into voices_env for NVIDIA GPU acceleration...")
                res_cuda = subprocess.run(
                    [voices_py, "-m", "pip", "install", "--upgrade", "torch", "torchaudio", "--index-url", "https://download.pytorch.org/whl/cu124", "--no-warn-script-location"],
                    env=voices_env_vars,
                    cwd=voices_env_dir,
                )
                if res_cuda.returncode != 0:
                    subprocess.run(
                        [voices_py, "-m", "pip", "install", "torch", "--no-warn-script-location"],
                        env=voices_env_vars,
                        cwd=voices_env_dir,
                    )
        print("[✓] Dependency installation finished.\n")


def ensure_services(t: Dict[str, str]):
    # 0. Verify all required libraries and ask user to install if anything is missing
    check_and_prompt_dependencies(resolve_language())

    # 1. Interactive check & prompt for existing servers
    check_and_prompt_existing_servers(t)

    # 2. Headless Bus Server (port 8765)
    if not is_port_in_use(8765):
        print(t["starting_backend"])
        backend_env = os.environ.copy()
        if os.path.exists(PORTABLE_PYTHON) and os.path.normcase(ACTUAL_PYTHON) == os.path.normcase(PORTABLE_PYTHON):
            backend_env["PYTHONNOUSERSITE"] = "1"
        backend_proc = subprocess.Popen(
            [ACTUAL_PYTHON, os.path.join(PROJECT_ROOT, "headless_server.py")],
            cwd=PROJECT_ROOT,
            env=backend_env,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
        )
        for _ in range(30):
            if is_port_in_use(8765):
                break
            exit_code = backend_proc.poll()
            if exit_code is not None:
                print(f"[!] TaliGent Headless Bus Server exited unexpectedly with code {exit_code}.")
                break
            time.sleep(0.5)

    # 3. Frontend Web Server (Static Built Dist on port 3000, fallback to Vite dev if dist not built)
    if not is_port_in_use(3000):
        dist_dir = os.path.join(WEB_UI_DIR, "dist")
        if os.path.exists(dist_dir) and os.path.exists(os.path.join(dist_dir, "index.html")):
            print(t["starting_static_frontend"])
            subprocess.Popen(
                [ACTUAL_PYTHON, "-m", "http.server", "3000", "--directory", dist_dir],
                cwd=dist_dir,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
            )
        else:
            print(t["starting_vite_frontend"])
            npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
            subprocess.Popen(
                [npm_cmd, "run", "dev"],
                cwd=WEB_UI_DIR,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
            )
        for _ in range(30):
            if is_port_in_use(3000):
                break
            time.sleep(0.5)

def main():
    lang = resolve_language()
    t = TRANSLATIONS.get(lang, TRANSLATIONS["en"])

    ensure_services(t)
    url = "http://localhost:3000"
    
    # If explicitly requested to open in standard web browser
    if "--browser" in sys.argv:
        import webbrowser
        webbrowser.open(url)
        print(t["opened_browser"].format(url=url))
        return

    # 1. Primary: Launch Electron Native Transparent Desktop Overlay (Droplet + Spotlight)
    electron_candidates = [
        os.path.join(PROJECT_ROOT, "runtime", "electron", "electron.exe"),
        os.path.join(WEB_UI_DIR, "electron_runtime", "electron.exe"),
        os.path.join(PROJECT_ROOT, "electron_runtime", "electron.exe"),
        os.path.join(WEB_UI_DIR, "node_modules", "electron", "dist", "electron.exe"),
        os.path.join(WEB_UI_DIR, "node_modules", ".bin", "electron.cmd" if sys.platform == "win32" else "electron")
    ]
    electron_cmd = next((c for c in electron_candidates if os.path.exists(c)), None)
    main_script = os.path.join(WEB_UI_DIR, "electron", "main.cjs")
    if electron_cmd and os.path.exists(main_script) and "--no-electron" not in sys.argv:
        print(t["starting_electron"])
        try:
            electron_env = os.environ.copy()
            electron_env.pop("ELECTRON_RUN_AS_NODE", None)
            subprocess.run([electron_cmd, main_script], cwd=WEB_UI_DIR, env=electron_env)
            return
        except Exception as e:
            print(f"[Launcher] Electron launch note ({e}), trying fallback...")

    print(t["opening_window"].format(url=url))

    # Try pywebview first
    try:
        import webview
        window = webview.create_window(
            title="TaliGent NextGen — By SAFI",
            url=url,
            width=1280,
            height=860,
            min_size=(960, 640),
            background_color="#0f172a"
        )
        webview.start(debug=False)
        return
    except Exception as e:
        print(f"[Launcher] pywebview note ({e}), falling back to standalone App Mode...")

    # Fallback to Chromium/Edge Standalone App Mode
    edge_paths = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe")
    ]
    for p in edge_paths:
        if os.path.exists(p):
            subprocess.Popen([p, f"--app={url}", "--window-size=1280,860", "--name=TaliGent NextGen"])
            print(f"[Launcher] Launched Standalone Desktop App via {os.path.basename(p)}")
            return

    # Default fallback
    import webbrowser
    webbrowser.open(url)

if __name__ == "__main__":
    main()
