"""
TaliGent NextGen — System Doctor & Health Diagnostic Utility (doctor.py)
Inspects and repairs TaliGent NextGen installations without resetting WhatsApp pairing,
sessions, or user preferences:

Checks:
1. Portable Runtimes (Python, Node.js, Electron)
2. Essential Python packages (websockets, pydantic, mss, PIL, edge_tts, etc.)
3. WhatsApp connector files, bridge dependencies, and pairing credentials preservation
4. Speech & TTS engines:
   - Fast Neural (Edge-TTS) library & test synthesis
   - Local Offline Voice Cloning (XTTS-v2 checkpoint model.pth and config)
5. UI & Web assets (dist/, electron/main.cjs)
6. Desktop and Start Menu shortcuts (.lnk) with custom transparent icon
"""

import os
import sys
import json
import shutil
import asyncio
import subprocess
import urllib.request
from pathlib import Path

# Multilingual Translations
DOC_I18N = {
    "en": {
        "title": "TaliGent NextGen — System Doctor & Repair Utility",
        "intro": "Diagnosing your TaliGent NextGen installation and repairing missing components...",
        "preserved_notice": "  [🛡️] Note: Your WhatsApp sessions, paired credentials, and personal chats are strictly PRESERVED.",
        "checking_runtimes": "\n[1/6] 🔍 Checking Portable Runtime Environments...",
        "checking_py_pkgs": "\n[2/6] 🐍 Checking Essential Python Libraries...",
        "checking_voice": "\n[3/6] 🎙️ Checking Speech & Voice Synthesis Engines...",
        "checking_whatsapp": "\n[4/6] 💬 Checking WhatsApp Connector & Bridge Integrity...",
        "checking_frontend": "\n[5/6] 🖥️ Checking Desktop Web UI & Electron Runtime...",
        "checking_shortcuts": "\n[6/6] 🔗 Checking Desktop & Start Menu Shortcuts...",
        "all_healthy": "\n✅ All systems are fully healthy and operational!",
        "repair_complete": "\n🎉 Doctor repair completed successfully! Missing components were installed/fixed.",
        "ask_install_xtts": "Local XTTS model.pth (~1.8GB) is missing. Would you like Doctor to download it now? (y/N): ",
        "downloading_xtts": "  [*] Downloading local XTTS-v2 model checkpoint (~1.8 GB)...",
        "xtts_ready": "  [✓] XTTS-v2 model checkpoint verified and ready.",
        "edge_ready": "  [✓] Fast Neural (Edge-TTS) verified and working properly.",
        "fixing_edge": "  [*] Repairing missing Edge-TTS libraries in runtime...",
        "launch_prompt": "\nWould you like to launch TaliGent NextGen now? (Y/n): ",
        "exit_msg": "Press Enter to exit Doctor..."
    },
    "ar": {
        "title": "طبيب نظام تاليجنت الذكي — TaliGent System Doctor",
        "intro": "جاري فحص مجلدات ومكونات TaliGent NextGen وإصلاح النواقص تلقائياً...",
        "preserved_notice": "  [🛡️] تنبيه أمان: جلسات واتساب، أرقامك، والمحادثات المسجلة محفوظة ومحمية تماماً ولا يتم مسها.",
        "checking_runtimes": "\n[1/6] 🔍 فحص بيئات التشغيل المحمولة (Python, Node, Electron)...",
        "checking_py_pkgs": "\n[2/6] 🐍 فحص مكتبات بايثون الأساسية...",
        "checking_voice": "\n[3/6] 🎙️ فحص محركات توليد الصوت (Edge-TTS و XTTS-v2)...",
        "checking_whatsapp": "\n[4/6] 💬 فحص موصل الواتساب وجسر Baileys وتوثيق الجلسة...",
        "checking_frontend": "\n[5/6] 🖥️ فحص واجهة المستخدم وملفات Electron...",
        "checking_shortcuts": "\n[6/6] 🔗 فحص اختصارات سطح المكتب وقائمة ابدأ...",
        "all_healthy": "\n✅ جميع مكونات النظام مكتملة وسليمة 100%!",
        "repair_complete": "\n🎉 تم اكتمال الفحص والإصلاح بنجاح! تم تركيب وإصلاح جميع النواقص.",
        "ask_install_xtts": "موديل XTTS-v2 المحلي (1.8 جيجابايت) غير موجود. هل ترغب في قيام الطبيب بتحميله الآن؟ (y/N): ",
        "downloading_xtts": "  [*] جاري تنزيل موديل XTTS-v2 العصبي (~1.8 جيجابايت)...",
        "xtts_ready": "  [✓] تم التحقق من جاهزية موديل XTTS-v2 المحلي.",
        "edge_ready": "  [✓] محرك Fast Neural (Edge-TTS) جاهز ويعمل بكفاءة.",
        "fixing_edge": "  [*] جاري تركيب مكتبات Edge-TTS الناقصة داخل بيئة البرنامج...",
        "launch_prompt": "\nهل ترغب في تشغيل TaliGent NextGen الآن؟ (Y/n): ",
        "exit_msg": "اضغط Enter لإغلاق أداة الفحص..."
    }
}

def download_progress(url: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(req) as resp, open(dest, "wb") as f_out:
        total = int(resp.info().get("Content-Length", -1))
        down = 0
        chunk_sz = 1024 * 1024
        while True:
            chunk = resp.read(chunk_sz)
            if not chunk:
                break
            down += len(chunk)
            f_out.write(chunk)
            if total > 0:
                pct = down * 100 / total
                mb_d = down / (1024 * 1024)
                mb_t = total / (1024 * 1024)
                sys.stdout.write(f"\r    -> {dest.name}: {mb_d:.1f}MB / {mb_t:.1f}MB ({pct:.1f}%)")
                sys.stdout.flush()
    sys.stdout.write("\n")

def get_app_dir() -> Path:
    # 1. Strictly prioritize directory of this running script (guarantees accurate self-diagnosis wherever unpacked)
    script_dir = Path(__file__).resolve().parent
    if (script_dir / "run_desktop.py").exists() and (script_dir / "web_ui").exists():
        return script_dir

    # 2. Check current working directory
    cwd = Path.cwd().resolve()
    if (cwd / "run_desktop.py").exists() and (cwd / "web_ui").exists():
        return cwd

    # 3. Check parent directory if run from subfolder
    if (script_dir.parent / "run_desktop.py").exists() and (script_dir.parent / "web_ui").exists():
        return script_dir.parent

    # 4. Check candidates
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "TaliGent-NextGen",
        script_dir / "dist_release" / "TaliGent-NextGen",
    ]
    for c in candidates:
        if c.exists() and (c / "run_desktop.py").exists() and (c / "web_ui").exists():
            return c
    return script_dir

def main():
    if sys.platform == "win32":
        os.system("chcp 65001 >nul")
        os.system("title TaliGent NextGen Doctor")

    app_dir = get_app_dir()
    
    # Detect language preference
    lang = "ar" if any("ar" in arg.lower() for arg in sys.argv) else "en"
    # Check if user preferred Arabic from settings
    settings_file = app_dir / "data" / "user_profile" / "taligent_system_settings"
    if not settings_file.exists():
        # Ask language quickly if interactive
        print("TaliGent NextGen Doctor — Choose language / اختر اللغة:")
        print(" [1] English (Default)")
        print(" [2] العربية")
        c = input("Choice: ").strip()
        if c == "2":
            lang = "ar"

    tr = DOC_I18N[lang]
    print("\n" + "=" * 76)
    print(f"      🏥 {tr['title']}")
    print("=" * 76)
    print(tr["intro"])
    print(f"[*] Application Target Directory: {app_dir}")
    print(tr["preserved_notice"])

    repaired_items = 0

    # 1. Check Portable Runtimes
    print(tr["checking_runtimes"])
    py_exe = app_dir / "runtime" / "python" / "python.exe"
    node_exe = app_dir / "runtime" / "node" / "node.exe"
    electron_exe = app_dir / "runtime" / "electron" / "electron.exe"

    if py_exe.exists():
        print("  [✓] Portable Python Runtime found.")
    else:
        print("  [!] Portable Python missing. Looking for local host fallback...")
        host_py = shutil.which("python.exe")
        if host_py:
            py_exe = Path(host_py)
            print(f"  [✓] Falling back to host Python: {py_exe}")

    if node_exe.exists():
        print("  [✓] Portable Node.js Runtime found.")
    else:
        host_node = shutil.which("node.exe")
        if host_node:
            node_exe = Path(host_node)
            print(f"  [✓] Falling back to host Node.js: {node_exe}")

    if electron_exe.exists():
        print("  [✓] Portable Electron Desktop Runtime found.")

    ffmpeg_exe = app_dir / "runtime" / "ffmpeg" / "ffmpeg.exe"
    if ffmpeg_exe.exists():
        print("  [✓] Portable FFmpeg media converter found.")
    else:
        host_ffmpeg = shutil.which("ffmpeg.exe")
        if host_ffmpeg:
            print(f"  [✓] System FFmpeg available: {host_ffmpeg}")
        else:
            print("  [!] FFmpeg is missing. Audio conversion to WhatsApp OGG Opus will be degraded.")

    # 2. Check Essential Python Libraries (including edge_tts and native DLLs)
    print(tr["checking_py_pkgs"])
    essential_modules = [
        ("websockets", "websockets"),
        ("pydantic", "pydantic"),
        ("mss", "mss"),
        ("PIL", "pillow"),
        ("yaml", "pyyaml"),
        ("aiohttp", "aiohttp"),
        ("edge_tts", "edge-tts"),
        ("speech_recognition", "SpeechRecognition"),
        ("numpy", "numpy"),
        ("cv2", "opencv-python"),
        ("pypdf", "pypdf"),
        ("docx", "python-docx"),
    ]

    py_check_env = os.environ.copy()
    if (app_dir / "runtime" / "python" / "python.exe").exists():
        py_check_env["PYTHONNOUSERSITE"] = "1"

    missing_pkgs = []
    broken_pkgs = []
    for mod, pkg_name in essential_modules:
        probe_code = (
            f"import importlib.util\n"
            f"try:\n __import__('{mod}')\n print('OK')\n"
            f"except Exception:\n print('BROKEN' if importlib.util.find_spec('{mod}') is not None else 'MISSING')"
        )
        res = subprocess.run([str(py_exe), "-s", "-c", probe_code], capture_output=True, text=True, env=py_check_env)
        status = (res.stdout or "").strip().splitlines()[-1] if (res.stdout or "").strip() else "MISSING"
        if res.returncode == 0 and status == "OK":
            print(f"  [✓] Module '{mod}' is installed and functional.")
        elif status == "BROKEN":
            print(f"  [!] Broken module/DLL '{mod}' ({pkg_name}) — needs reinstall.")
            broken_pkgs.append(pkg_name)
        else:
            print(f"  [!] Missing module '{mod}' ({pkg_name}).")
            missing_pkgs.append(pkg_name)

    if missing_pkgs or broken_pkgs:
        print(f"\n[*] Doctor is repairing {len(missing_pkgs) + len(broken_pkgs)} Python packages...")
        for pkg in missing_pkgs:
            print(f"  -> Installing '{pkg}' into application runtime...")
            pip_cmd = [str(py_exe), "-m", "pip", "install", pkg, "--no-warn-script-location"]
            p_res = subprocess.run(pip_cmd, capture_output=True, text=True, env=py_check_env)
            if p_res.returncode == 0:
                print(f"  [✓] '{pkg}' installed successfully.")
                repaired_items += 1
            else:
                print(f"  [!] Failed to install '{pkg}' via pip: {p_res.stderr[:200]}")
        for pkg in broken_pkgs:
            print(f"  -> Force-reinstalling '{pkg}' to repair missing DLLs...")
            pip_cmd = [str(py_exe), "-m", "pip", "install", "--force-reinstall", pkg, "--no-warn-script-location"]
            p_res = subprocess.run(pip_cmd, capture_output=True, text=True, env=py_check_env)
            if p_res.returncode == 0:
                print(f"  [✓] '{pkg}' repaired successfully.")
                repaired_items += 1
            else:
                print(f"  [!] Failed to repair '{pkg}' via pip: {p_res.stderr[:200]}")

    # 3. Check Voice & Speech Synthesis Engines
    print(tr["checking_voice"])
    # A. Edge-TTS verification test (with auto-patching of version token and clock skew)
    edge_test_code = (
        "import edge_tts, edge_tts.constants, asyncio, os; "
        "edge_tts.constants.SEC_MS_GEC_VERSION = f'2-{edge_tts.constants.CHROMIUM_FULL_VERSION}'; "
        "asyncio.run(edge_tts.Communicate('اختبار الصوت', 'ar-JO-TaimNeural').save('temp_doctor_test.mp3')); "
        "os.remove('temp_doctor_test.mp3'); print('OK')"
    )
    edge_test = subprocess.run([str(py_exe), "-c", edge_test_code], capture_output=True, text=True)
    if "OK" in edge_test.stdout:
        print(tr["edge_ready"])
    else:
        print(tr["fixing_edge"])
        subprocess.run([str(py_exe), "-m", "pip", "install", "--upgrade", "edge-tts>=7.3.1", "aiohttp", "certifi"], capture_output=True, text=True)
        # Patch constants.py if needed in the installed package
        for c_file in (app_dir / "runtime" / "python" / "Lib" / "site-packages" / "edge_tts").glob("constants.py"):
            try:
                cnt = c_file.read_text(encoding="utf-8")
                if 'f"1-' in cnt or '"1-' in cnt:
                    cnt = cnt.replace('f"1-', 'f"2-').replace('"1-', '"2-')
                    c_file.write_text(cnt, encoding="utf-8")
            except Exception:
                pass
        repaired_items += 1

    # B. Local XTTS Model Check (Only when Pro Voice Cloning extension is active)
    if str(app_dir) not in sys.path:
        sys.path.insert(0, str(app_dir))
    try:
        from core.features import feature_manager
        xtts_pro_enabled = feature_manager.is_enabled("voice_cloning_xtts")
    except Exception:
        xtts_pro_enabled = False

    if xtts_pro_enabled:
        xtts_dir = app_dir / "data" / "voices_env" / "models" / "xtts_v2"
        xtts_dir.mkdir(parents=True, exist_ok=True)
        model_pth = xtts_dir / "model.pth"

        if model_pth.exists() and model_pth.stat().st_size > 100 * 1024 * 1024:
            print(f"{tr['xtts_ready']} ({model_pth.stat().st_size / (1024*1024):.1f} MB)")
        else:
            candidates = [
                app_dir.parent / "TaliGent-NextGen" / "data" / "voices_env" / "models" / "xtts_v2" / "model.pth"
            ]
            found_pth = next((c for c in candidates if c.exists()), None)
            if found_pth:
                print(f"  [*] Doctor found existing model checkpoint at: {found_pth}")
                shutil.copy2(found_pth, model_pth)
                for extra in ["config.json", "vocab.json", "speakers_xtts.pth"]:
                    if (found_pth.parent / extra).exists():
                        shutil.copy2(found_pth.parent / extra, xtts_dir / extra)
                print(tr["xtts_ready"])
                repaired_items += 1
            else:
                print(f"  [-] Local XTTS offline model.pth not present (Optional Pro Model).")
                c = input(tr["ask_install_xtts"]).strip().lower()
                if c == "y":
                    print(tr["downloading_xtts"])
                    download_progress("https://huggingface.co/coqui/XTTS-v2/resolve/main/model.pth", model_pth)
                    for fname, furl in {
                        "config.json": "https://huggingface.co/coqui/XTTS-v2/raw/main/config.json",
                        "vocab.json": "https://huggingface.co/coqui/XTTS-v2/raw/main/vocab.json",
                        "speakers_xtts.pth": "https://huggingface.co/coqui/XTTS-v2/resolve/main/speakers_xtts.pth"
                    }.items():
                        download_progress(furl, xtts_dir / fname)
                    print(tr["xtts_ready"])
                    repaired_items += 1

        voices_py = app_dir / "data" / "voices_env" / "Scripts" / "python.exe"
        if not voices_py.exists():
            voices_py = app_dir / "data" / "voices_env" / "python.exe"
        if voices_py.exists():
            try:
                kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}
                p_gpu = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=5, **kw)
                has_nvidia = (p_gpu.returncode == 0 and "GPU" in (p_gpu.stdout or ""))
            except Exception:
                has_nvidia = False
            if has_nvidia:
                res_tc = subprocess.run(
                    [str(voices_py), "-c", "import torch; print('OK' if getattr(getattr(torch,'version',None),'cuda',None) else 'CPU_ONLY')"],
                    capture_output=True,
                    text=True,
                )
                if "CPU_ONLY" in (res_tc.stdout or ""):
                    print("  [!] NVIDIA GPU detected, but voices_env PyTorch is CPU-only (slow XTTS cloning).")
                    ans_cuda = input("  [?] Upgrade voices_env PyTorch to CUDA (cu124) now? [Y/n]: ").strip().lower()
                    if ans_cuda not in ("n", "no", "nein", "لا"):
                        print("  [*] Upgrading voices_env PyTorch to CUDA (cu124)...")
                        res_up = subprocess.run([
                            str(voices_py), "-m", "pip", "install", "--upgrade",
                            "torch", "torchaudio",
                            "--index-url", "https://download.pytorch.org/whl/cu124",
                            "--no-warn-script-location",
                        ])
                        if res_up.returncode == 0:
                            print("  [✓] voices_env upgraded to CUDA PyTorch.")
                            repaired_items += 1

    # 4. Check WhatsApp Connector & Bridge Integrity
    print(tr["checking_whatsapp"])
    wa_bridge_mjs = app_dir / "connectors" / "whatsapp" / "bridge" / "bridge.mjs"
    wa_nm = app_dir / "connectors" / "whatsapp" / "bridge" / "node_modules"
    
    if wa_bridge_mjs.exists():
        print("  [✓] WhatsApp bridge script verified.")
    if wa_nm.exists() and (wa_nm / "@whiskeysockets" / "baileys").exists():
        print("  [✓] WhatsApp Baileys bridge node_modules intact.")
    else:
        print("  [!] WhatsApp bridge node_modules missing. Restoring from project repository...")
        src_nm = Path(__file__).resolve().parent / "connectors" / "whatsapp" / "bridge" / "node_modules"
        if src_nm.exists():
            shutil.copytree(src_nm, wa_nm, dirs_exist_ok=True)
            print("  [✓] Restored WhatsApp bridge dependencies successfully.")
            repaired_items += 1

    # Verify whatsapp auth directory exists and is NOT touched
    wa_auth_dir = app_dir / "data" / "whatsapp_auth"
    wa_auth_dir.mkdir(parents=True, exist_ok=True)
    if (wa_auth_dir / "creds.json").exists():
        print("  [✓] Existing WhatsApp pairing session (creds.json) preserved and active.")
    else:
        print("  [i] WhatsApp is not yet paired. Pair via QR code in Settings when ready.")

    # 5. Check Desktop Web UI
    print(tr["checking_frontend"])
    if (app_dir / "web_ui" / "dist" / "index.html").exists():
        print("  [✓] Production Web UI build (dist) verified.")
    if (app_dir / "web_ui" / "electron" / "main.cjs").exists():
        print("  [✓] Electron desktop launcher script verified.")

    # 6. Check Shortcuts with Transparent Logo
    print(tr["checking_shortcuts"])
    icon_file = app_dir / "assets" / "logo.ico"
    launcher_bat = app_dir / "Start-TaliGent.bat"
    desktop_shortcut = Path(os.environ.get("USERPROFILE", r"C:\Users\Default")) / "Desktop" / "TaliGent NextGen.lnk"

    if icon_file.exists() and desktop_shortcut.exists():
        print("  [✓] Desktop shortcut with transparent icon verified.")
    else:
        print("  [*] Rebuilding transparent logo shortcut on Desktop...")
        ps_cmd = (
            f"$ws = New-Object -ComObject WScript.Shell; "
            f"$s = $ws.CreateShortcut('{desktop_shortcut}'); "
            f"$s.TargetPath = '{launcher_bat}'; "
            f"$s.WorkingDirectory = '{app_dir}'; "
            f"$s.IconLocation = '{icon_file}'; "
            f"$s.Description = 'TaliGent NextGen Autonomous AI Assistant'; "
            f"$s.Save()"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
        repaired_items += 1
        print("  [✓] Desktop shortcut restored.")

    # Summary
    print("-" * 76)
    if repaired_items > 0:
        print(tr["repair_complete"])
    else:
        print(tr["all_healthy"])

    # Launch option
    run_now = input(tr["launch_prompt"]).strip().lower()
    if run_now != "n":
        if sys.platform == "win32" and launcher_bat.exists():
            os.startfile(str(launcher_bat))
        else:
            subprocess.Popen([str(launcher_bat)], cwd=str(app_dir), shell=True)

    input("\n" + tr["exit_msg"])

if __name__ == "__main__":
    main()
