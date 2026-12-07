"""
TaliGent NextGen — Smart Interactive Installer & Setup Wizard
Guarantees a frictionless, guided installation experience on any Windows computer:
1. Multilingual Wizard (English / العربية / Deutsch)
2. Interactive Installation Path Selection (Default: %LocalAppData%\\Programs\\TaliGent-NextGen)
3. Prerequisite & System Checks (Python, Node.js, Hardware) with:
   - Built-in Portable Runtimes detection (Zero external dependencies needed)
   - Option to auto-install missing global runtimes via winget or keep portable
4. Local Neural Voice Engine (XTTS-v2) Setup:
   - Fast Basic Install (Uses Edge-TTS cloud / Instant setup)
   - Local Neural Voice Model Downloader (Downloads or links XTTS-v2 checkpoint locally)
5. Custom Transparent Icon desktop & start menu shortcut creation (assets/logo.ico)
6. Instant launch option after setup.
"""

import os
import sys
import shutil
import subprocess
import urllib.request
from pathlib import Path

# Multilingual UI dictionary
I18N = {
    "en": {
        "title": "TaliGent NextGen — Setup & Installation Wizard",
        "welcome": "Welcome to the TaliGent NextGen Setup Wizard!",
        "desc": "This wizard will install and configure TaliGent NextGen on your computer.",
        "lang_select": "Choose installer language / اختر لغة التثبيت [1: English, 2: العربية, 3: Deutsch] (Default: 1): ",
        "target_prompt": "Installation directory [Default: {default_path}]: ",
        "checking_reqs": "🔍 Checking system prerequisites & runtime environments...",
        "portable_found": "  [✓] Bundled self-contained portable runtime detected (Zero external installation required).",
        "node_found": "  [✓] Node.js is available: {ver}",
        "node_missing": "  [!] Global Node.js not found in PATH.",
        "python_found": "  [✓] Python is available: {ver}",
        "python_missing": "  [!] Global Python not found in PATH.",
        "runtime_choice": "\nHow would you like to handle system runtimes?",
        "rt_opt_1": "  [1] Use bundled standalone runtimes (100% portable, isolated, no global changes) [Recommended]",
        "rt_opt_2": "  [2] Automatically install missing global tools via Windows Package Manager (winget)",
        "rt_opt_3": "  [3] Skip, I will install missing components manually later",
        "voice_title": "\n🎙️ Speech & Voice Synthesis Configuration:",
        "v_desc": "TaliGent supports both lightning-fast cloud neural voices (Edge-TTS) and local offline voice cloning (XTTS-v2).",
        "v_opt_1": "  [1] Standard Installation (Fast Edge-TTS cloud voices, lightweight, instant setup) [Recommended]",
        "v_opt_2": "  [2] Full Local Voice Cloning (Download & configure XTTS-v2 offline models ~1.8 GB)",
        "voice_prompt": "Select voice option [1 or 2] (Default: 1): ",
        "wa_detected_title": "\n📱 Existing WhatsApp Connection Detected:",
        "wa_detected_desc": "Found an active WhatsApp pairing session and configuration in the target directory.",
        "wa_opt_keep": "  [1] Preserve existing WhatsApp credentials & settings (Keep paired) [Recommended]",
        "wa_opt_clean": "  [2] Fresh clean install (Reset WhatsApp, remove credentials and pairing)",
        "wa_prompt": "Select WhatsApp configuration option [1 or 2] (Default: 1): ",
        "wa_preserving": "  [🛡️] Preserving existing WhatsApp pairing session and credentials...",
        "wa_clearing": "  [🧹] Performing clean reset of WhatsApp credentials and connection...",
        "installing": "\n📦 Installing TaliGent NextGen files to {target}...",
        "copying": "Copying application core, frontend, and portable runtimes...",
        "copy_done": "  [✓] Application files installed successfully.",
        "downloading_xtts": "  [*] Downloading local XTTS-v2 neural model files (~1.8 GB)...",
        "installing_voice_pkgs": "  [*] Installing neural voice cloning runtime libraries (torch, soundfile, coqpit)...",
        "voice_pkgs_done": "  [✓] Voice cloning libraries installed and verified.",
        "xtts_done": "  [✓] Local voice models downloaded and configured.",
        "xtts_failed": "  [!] Could not complete automatic model download. Edge-TTS will remain primary voice engine.",
        "creating_shortcuts": "🖥️ Creating Desktop and Start Menu shortcuts with transparent logo...",
        "shortcut_done": "  [✓] Desktop shortcut created: 'TaliGent NextGen.lnk'",
        "finished": "\n🎉 Installation completed successfully!",
        "launch_prompt": "Would you like to launch TaliGent NextGen now? (Y/n): ",
        "starting": "🚀 Starting TaliGent NextGen...",
        "exit_msg": "Press Enter to exit the installer..."
    },
    "ar": {
        "title": "معالج تثبيت وإعداد TaliGent NextGen الذكي",
        "welcome": "مرحباً بك في معالج تثبيت برنامج TaliGent NextGen!",
        "desc": "سيرشدك هذا المعالج لتثبيت وضبط البرنامج على جهازك خطوة بخطوة بأسهل طريقة.",
        "lang_select": "اختر لغة التثبيت [1: English, 2: العربية, 3: Deutsch] (الافتراضي: 2): ",
        "target_prompt": "مسار مجلد التثبيت [الافتراضي: {default_path}]: ",
        "checking_reqs": "🔍 جاري فحص متطلبات النظام وبيئات التشغيل...",
        "portable_found": "  [✓] تم العثور على بيئات التشغيل المحمولة المدمجة (لا يتطلب تثبيت أي برامج خارجية).",
        "node_found": "  [✓] محرك Node.js متوفر عالمياً: {ver}",
        "node_missing": "  [!] محرك Node.js غير مثبت في مسار النظام العالمي.",
        "python_found": "  [✓] لغة بايثون متوفرة عالمياً: {ver}",
        "python_missing": "  [!] لغة بايثون غير مثبتة في مسار النظام العالمي.",
        "runtime_choice": "\nكيف ترغب في إدارة بيئات التشغيل؟",
        "rt_opt_1": "  [1] الاعتماد كلياً على المحركات المحمولة المدمجة (مستقلة 100% ولا تعدل النظام) [موصى به]",
        "rt_opt_2": "  [2] التثبيت التلقائي للنواقص العالمية عبر مدير حزم ويندوز (winget)",
        "rt_opt_3": "  [3] تخطي، سأقوم بتثبيت النواقص يدوياً في وقت لاحق",
        "voice_title": "\n🎙️ إعدادات محرك الصوت وتوليد الكلام:",
        "v_desc": "يدعم TaliGent الأصوات السحابية فائقة السرعة (Edge-TTS) وكذلك استنساخ الصوت محلياً بالكامل (XTTS-v2).",
        "v_opt_1": "  [1] تثبيت قياسي خفيف (أصوات Edge-TTS السريعة، جاهز فوراً دون استهلاك مساحة) [موصى به]",
        "v_opt_2": "  [2] تثبيت كامل مع محرك استنساخ الصوت المحلي (تحميل موديلات XTTS-v2 بحجم ~1.8 GB)",
        "voice_prompt": "اختر نوع تثبيت الصوت [1 أو 2] (الافتراضي: 1): ",
        "wa_detected_title": "\n📱 تم العثور على ربط واتساب (WhatsApp) سابق في المسار المحدد:",
        "wa_detected_desc": "توجد جلسة اقتران وإعدادات واتساب نشطة ومحفوظة مسبقاً في هذا المجلد.",
        "wa_opt_keep": "  [1] الحفاظ على جلسة واتساب المقترنة والإعدادات السابقة (عدم طلب مسح QR مجدداً) [موصى به]",
        "wa_opt_clean": "  [2] تثبيت نظيف بالكامل (إعادة ضبط اتصال واتساب وحذف بيانات الجلسة السابقة)",
        "wa_prompt": "اختر طريقة التعامل مع واتساب [1 أو 2] (الافتراضي: 1): ",
        "wa_preserving": "  [🛡️] جاري الحفاظ على جلسة وبيانات واتساب السابقة دون أي مساس...",
        "wa_clearing": "  [🧹] جاري إجراء تثبيت نظيف وحذف بيانات جلسة واتساب السابقة...",
        "installing": "\n📦 جاري تثبيت ملفات TaliGent NextGen إلى: {target}...",
        "copying": "نسخ محرك الباك إند، واجهة الويب، وبيئات التشغيل المحمولة...",
        "copy_done": "  [✓] تم تثبيت ملفات البرنامج بنجاح.",
        "downloading_xtts": "  [*] جاري تحميل ملفات موديل XTTS-v2 العصبي المحلي (~1.8 GB)...",
        "installing_voice_pkgs": "  [*] جاري تثبيت وتجهيز مكتبات استنساخ الصوت في البيئة المحمولة (torch, soundfile)...",
        "voice_pkgs_done": "  [✓] تم تجهيز مكتبات الذكاء الاصطناعي لاستنساخ الصوت بنجاح.",
        "xtts_done": "  [✓] تم تحميل وضبط موديلات الصوت المحلي بنجاح.",
        "xtts_failed": "  [!] تعذر إكمال التحميل التلقائي للموديل، سيعمل محرك Edge-TTS كخيار أساسي فائق السرعة.",
        "creating_shortcuts": "🖥️ إنشاء اختصارات سطح المكتب وقائمة ابدأ بالأيقونة الشفافة المخصصة...",
        "shortcut_done": "  [✓] تم إنشاء اختصار سطح المكتب بنجاح: 'TaliGent NextGen.lnk'",
        "finished": "\n🎉 تم الانتهاء من التثبيت والإعداد بنجاح!",
        "launch_prompt": "هل ترغب في تشغيل TaliGent NextGen الآن؟ (Y/n): ",
        "starting": "🚀 جاري تشغيل TaliGent NextGen...",
        "exit_msg": "اضغط Enter لإغلاق المعالج..."
    },
    "de": {
        "title": "TaliGent NextGen — Installations-Assistent",
        "welcome": "Willkommen beim Installations-Assistenten von TaliGent NextGen!",
        "desc": "Dieser Assistent führt Sie durch die Installation und Einrichtung auf Ihrem Computer.",
        "lang_select": "Sprache wählen / Choose language [1: English, 2: العربية, 3: Deutsch] (Standard: 3): ",
        "target_prompt": "Installationsverzeichnis [Standard: {default_path}]: ",
        "checking_reqs": "🔍 Systemanforderungen und Laufzeitumgebungen werden überprüft...",
        "portable_found": "  [✓] Integrierte portable Laufzeitumgebungen erkannt (Keine externe Installation erforderlich).",
        "node_found": "  [✓] Node.js ist verfügbar: {ver}",
        "node_missing": "  [!] Node.js wurde im System-PATH nicht gefunden.",
        "python_found": "  [✓] Python ist verfügbar: {ver}",
        "python_missing": "  [!] Python wurde im System-PATH nicht gefunden.",
        "runtime_choice": "\nWie möchten Sie mit Laufzeitumgebungen verfahren?",
        "rt_opt_1": "  [1] Integrierte portable Laufzeiten nutzen (100% isoliert, keine Systemänderung) [Empfohlen]",
        "rt_opt_2": "  [2] Fehlende Komponenten automatisch über Windows-Paketmanager (winget) installieren",
        "rt_opt_3": "  [3] Überspringen, ich installiere fehlende Komponenten später manuell",
        "voice_title": "\n🎙️ Konfiguration der Sprachausgabe:",
        "v_desc": "TaliGent unterstützt schnelle Cloud-Stimmen (Edge-TTS) und offline Stimm-Klonen (XTTS-v2).",
        "v_opt_1": "  [1] Standard-Installation (Schnelle Edge-TTS Cloud-Stimmen, sofort einsatzbereit) [Empfohlen]",
        "v_opt_2": "  [2] Vollständige lokale Stimmengenerierung (XTTS-v2 Modelle herunterladen ~1.8 GB)",
        "voice_prompt": "Option wählen [1 oder 2] (Standard: 1): ",
        "wa_detected_title": "\n📱 Vorhandene WhatsApp-Verbindung erkannt:",
        "wa_detected_desc": "Eine aktive WhatsApp-Kopplungssitzung wurde im Zielverzeichnis gefunden.",
        "wa_opt_keep": "  [1] Vorhandene WhatsApp-Zugangsdaten & Einstellungen beibehalten [Empfohlen]",
        "wa_opt_clean": "  [2] Saubere Neuinstallation (WhatsApp-Sitzung und Zugangsdaten zurücksetzen)",
        "wa_prompt": "WhatsApp-Option wählen [1 oder 2] (Standard: 1): ",
        "wa_preserving": "  [🛡️] Vorhandene WhatsApp-Sitzung und Einstellungen werden beibehalten...",
        "wa_clearing": "  [🧹] WhatsApp-Zugangsdaten werden für eine saubere Installation gelöscht...",
        "installing": "\n📦 TaliGent NextGen wird installiert nach: {target}...",
        "copying": "Dateien und portable Laufzeiten werden kopiert...",
        "copy_done": "  [✓] Programmdateien erfolgreich installiert.",
        "downloading_xtts": "  [*] Lokale XTTS-v2 Sprachmodelle werden heruntergeladen (~1.8 GB)...",
        "installing_voice_pkgs": "  [*] Bibliotheken für Stimmklonung werden installiert (torch, soundfile)...",
        "voice_pkgs_done": "  [✓] KI-Bibliotheken für Stimmklonung erfolgreich eingerichtet.",
        "xtts_done": "  [✓] Lokale Sprachmodelle erfolgreich konfiguriert.",
        "xtts_failed": "  [!] Automatischer Download fehlgeschlagen. Edge-TTS bleibt Standard.",
        "creating_shortcuts": "🖥️ Verknüpfungen mit transparentem Logo werden erstellt...",
        "shortcut_done": "  [✓] Desktop-Verknüpfung 'TaliGent NextGen.lnk' erstellt.",
        "finished": "\n🎉 Installation erfolgreich abgeschlossen!",
        "launch_prompt": "Möchten Sie TaliGent NextGen jetzt starten? (Y/n): ",
        "starting": "🚀 TaliGent NextGen wird gestartet...",
        "exit_msg": "Drücken Sie die Eingabetaste zum Beenden..."
    }
}

def clear_screen():
    os.system("cls" if sys.platform == "win32" else "clear")

def get_app_source_dir() -> Path:
    """Finds the source distribution package."""
    script_dir = Path(__file__).resolve().parent
    candidates = [
        script_dir / "dist_release" / "TaliGent-NextGen",
        script_dir / "TaliGent-NextGen",
        script_dir
    ]
    for c in candidates:
        if (c / "run_desktop.py").exists() and (c / "web_ui").exists():
            return c
    return script_dir

def check_global_cmd(cmd: str) -> str:
    try:
        res = subprocess.run([cmd, "--version"], capture_output=True, text=True, shell=True)
        if res.returncode == 0:
            return res.stdout.strip().splitlines()[0]
    except Exception:
        pass
    return ""

def create_windows_shortcut(target_exe: Path, shortcut_path: Path, icon_path: Path, work_dir: Path, desc: str):
    """Creates a Windows shortcut (.lnk) with custom icon using PowerShell COM object."""
    ps_cmd = (
        f"$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{shortcut_path}'); "
        f"$s.TargetPath = '{target_exe}'; "
        f"$s.WorkingDirectory = '{work_dir}'; "
        f"$s.IconLocation = '{icon_path}'; "
        f"$s.Description = '{desc}'; "
        f"$s.Save()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)

def download_file_with_progress(url: str, dest_path: Path):
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(req) as response, open(dest_path, "wb") as out_file:
        total_size = int(response.info().get("Content-Length", -1))
        downloaded = 0
        chunk_size = 1024 * 1024
        while True:
            chunk = response.read(chunk_size)
            if not chunk:
                break
            downloaded += len(chunk)
            out_file.write(chunk)
            if total_size > 0:
                percent = downloaded * 100 / total_size
                mb_down = downloaded / (1024 * 1024)
                mb_tot = total_size / (1024 * 1024)
                sys.stdout.write(f"\r    -> {dest_path.name}: {mb_down:.1f}MB / {mb_tot:.1f}MB ({percent:.1f}%)")
                sys.stdout.flush()
    sys.stdout.write("\n")

def main():
    if sys.platform == "win32":
        os.system("chcp 65001 >nul")
        os.system("title TaliGent NextGen Setup Wizard")

    clear_screen()
    print("=" * 76)
    print("      🚀 TaliGent NextGen — Smart Interactive Installer & Setup Wizard")
    print("=" * 76)

    # 1. Select Language
    print("\nSelect language / اختر لغة التثبيت / Sprache wählen:")
    print("  [1] English (US)")
    print("  [2] العربية (Arabic)")
    print("  [3] Deutsch (German)")
    lang_choice = input("Choice [1/2/3] (Default: 1): ").strip()
    lang = "en"
    if lang_choice == "2":
        lang = "ar"
    elif lang_choice == "3":
        lang = "de"

    tr = I18N[lang]

    clear_screen()
    print("=" * 76)
    print(f"      {tr['title']}")
    print("=" * 76)
    print(f"\n{tr['welcome']}")
    print(tr['desc'])
    print("-" * 76)

    # 2. Source and Target Selection
    source_dir = get_app_source_dir()
    default_install_dir = Path(os.environ.get("LOCALAPPDATA", r"C:\Program Files")) / "Programs" / "TaliGent-NextGen"
    
    print(f"\n{tr['target_prompt'].format(default_path=default_install_dir)}")
    target_input = input(" > ").strip()
    install_target = Path(target_input).resolve() if target_input else default_install_dir

    # 3. Check Prerequisites
    print(f"\n{tr['checking_reqs']}")
    has_portable_py = (source_dir / "runtime" / "python" / "python.exe").exists()
    has_portable_node = (source_dir / "runtime" / "node" / "node.exe").exists()
    has_portable_electron = (source_dir / "runtime" / "electron" / "electron.exe").exists()

    global_py_ver = check_global_cmd("python")
    global_node_ver = check_global_cmd("node")

    if has_portable_py and has_portable_node and has_portable_electron:
        print(tr["portable_found"])

    if global_node_ver:
        print(tr["node_found"].format(ver=global_node_ver))
    else:
        print(tr["node_missing"])

    if global_py_ver:
        print(tr["python_found"].format(ver=global_py_ver))
    else:
        print(tr["python_missing"])

    # If global runtimes missing and user wants to install them
    if not (global_py_ver and global_node_ver):
        print(tr["runtime_choice"])
        print(tr["rt_opt_1"])
        print(tr["rt_opt_2"])
        print(tr["rt_opt_3"])
        rt_choice = input("Choice [1/2/3] (Default: 1): ").strip()
        if rt_choice == "2":
            print("\n[*] Invoking Windows Package Manager (winget) to install missing tools...")
            if not global_py_ver:
                print("  -> Installing Python via winget...")
                subprocess.run("winget install --id Python.Python.3.11 -e --silent --accept-package-agreements --accept-source-agreements", shell=True)
            if not global_node_ver:
                print("  -> Installing Node.js via winget...")
                subprocess.run("winget install --id OpenJS.NodeJS.LTS -e --silent --accept-package-agreements --accept-source-agreements", shell=True)

    # 4. Voice Model Setup Option
    print(tr["voice_title"])
    print(tr["v_desc"])
    print(tr["v_opt_1"])
    print(tr["v_opt_2"])
    voice_choice = input(tr["voice_prompt"]).strip()

    # 5. WhatsApp Pairing & State Detection in Target Directory
    existing_wa_creds = install_target / "data" / "whatsapp_auth" / "creds.json"
    existing_wa_alt = install_target / ".taligent" / "whatsapp_auth" / "creds.json"
    existing_conn_cfg = install_target / "data" / "connectors_config.json"
    has_existing_whatsapp = existing_wa_creds.exists() or existing_wa_alt.exists()

    keep_whatsapp = True
    backup_wa_dir = None
    backup_cfg_file = None

    if has_existing_whatsapp:
        print(tr["wa_detected_title"])
        print(tr["wa_detected_desc"])
        print(tr["wa_opt_keep"])
        print(tr["wa_opt_clean"])
        wa_choice = input(tr["wa_prompt"]).strip()
        if wa_choice == "2":
            keep_whatsapp = False
            print(tr["wa_clearing"])
        else:
            keep_whatsapp = True
            print(tr["wa_preserving"])

    # 6. Execute Installation
    print(tr["installing"].format(target=install_target))
    print(tr["copying"])

    # Clean target if it's not the source directory itself
    if install_target.resolve() != source_dir.resolve():
        install_target.mkdir(parents=True, exist_ok=True)

        # If preserving WhatsApp, temporarily back up credentials and config in memory / temp folder
        temp_backup = None
        if has_existing_whatsapp and keep_whatsapp:
            import tempfile
            temp_backup = Path(tempfile.mkdtemp(prefix="taligent_wa_backup_"))
            if existing_wa_creds.parent.exists():
                shutil.copytree(existing_wa_creds.parent, temp_backup / "whatsapp_auth", dirs_exist_ok=True)
            elif existing_wa_alt.parent.exists():
                shutil.copytree(existing_wa_alt.parent, temp_backup / "whatsapp_auth", dirs_exist_ok=True)
            if existing_conn_cfg.exists():
                shutil.copy2(existing_conn_cfg, temp_backup / "connectors_config.json")
        
        # Exclude development files, personal sessions, and cache
        ignore_patterns = shutil.ignore_patterns(
            ".git", ".vscode", "__pycache__", "*.pyc", "dist_release", "legacy_pyqt_archive",
            "node_modules", "user_profile", "whatsapp_auth", "licenses"
        )
        
        # Copy core folders
        for item in ["assets", "config", "connectors", "core", "scripts", "skills", "tools", "vision", "voice_studio", "pro_extensions", "web_ui", "runtime"]:
            s = source_dir / item
            if s.exists():
                d = install_target / item
                if s.is_dir():
                    shutil.copytree(s, d, ignore=ignore_patterns, dirs_exist_ok=True)
                else:
                    shutil.copy2(s, d)

        # Copy sanitized data/ directory
        s_data = source_dir / "data"
        d_data = install_target / "data"
        if s_data.exists():
            shutil.copytree(s_data, d_data, ignore=ignore_patterns, dirs_exist_ok=True)

        # Restore preserved WhatsApp credentials and config if requested
        if temp_backup:
            target_wa_dir = install_target / "data" / "whatsapp_auth"
            target_wa_dir.mkdir(parents=True, exist_ok=True)
            if (temp_backup / "whatsapp_auth").exists():
                shutil.copytree(temp_backup / "whatsapp_auth", target_wa_dir, dirs_exist_ok=True)
            if (temp_backup / "connectors_config.json").exists():
                shutil.copy2(temp_backup / "connectors_config.json", install_target / "data" / "connectors_config.json")
            try:
                shutil.rmtree(temp_backup, ignore_errors=True)
            except Exception:
                pass
        elif not keep_whatsapp:
            # If user explicitly chose clean install, ensure whatsapp_auth in target is purged
            target_wa_dir = install_target / "data" / "whatsapp_auth"
            if target_wa_dir.exists():
                shutil.rmtree(target_wa_dir, ignore_errors=True)
            target_wa_dir.mkdir(parents=True, exist_ok=True)

        # Copy launcher files and doctor utility
        for f in [
            "headless_server.py", "run_desktop.py", "run_desktop.bat", "Start-TaliGent.bat",
            "TaliGent-Launcher.bat", "TaliGent-Silent.vbs", "doctor.py", "doctor.bat",
            "cli_launcher.py", "run_cli.bat", "CLI_HELP.md", "requirements.txt",
            "install_app.py", "install_app.bat", "README.md", "README.ar.md",
        ]:
            sf = source_dir / f
            if sf.exists():
                shutil.copy2(sf, install_target / f)

        # Copy WhatsApp Bridge node_modules specifically if source has them
        wa_nm = source_dir / "connectors" / "whatsapp" / "bridge" / "node_modules"
        if wa_nm.exists():
            shutil.copytree(wa_nm, install_target / "connectors" / "whatsapp" / "bridge" / "node_modules", dirs_exist_ok=True)

    print(tr["copy_done"])

    # Always verify and repair core runtime & WhatsApp bridge dependencies if anything is missing or mismatched
    target_py = install_target / "runtime" / "python" / "python.exe"
    using_portable_py = target_py.exists()
    if not using_portable_py:
        target_py = Path(sys.executable)
    if target_py.exists():
        check_core = (
            "import importlib.util\n"
            "missing, broken = [], []\n"
            "for m, p in [('websockets','websockets'),('pydantic','pydantic'),('mss','mss'),('PIL','Pillow'),('yaml','PyYAML'),('aiohttp','aiohttp'),('edge_tts','edge-tts'),('speech_recognition','SpeechRecognition'),('numpy','numpy'),('cv2','opencv-python'),('pypdf','pypdf'),('docx','python-docx')]:\n"
            " try:\n  __import__(m)\n"
            " except Exception:\n  (broken if importlib.util.find_spec(m) is not None else missing).append(p)\n"
            "print(','.join(missing) + '|' + ','.join(broken))"
        )
        check_env = os.environ.copy()
        if using_portable_py:
            check_env["PYTHONNOUSERSITE"] = "1"
        res_c = subprocess.run([str(target_py), "-s", "-c", check_core], capture_output=True, text=True, env=check_env)
        out_c = (res_c.stdout or "").strip()
        missing_c, broken_c = [], []
        if "|" in out_c:
            m_part, b_part = out_c.split("|", 1)
            missing_c = [x for x in m_part.split(",") if x]
            broken_c = [x for x in b_part.split(",") if x]
        elif out_c:
            missing_c = [x for x in out_c.split(",") if x]
        if missing_c:
            print(f"  [*] Installing missing core packages: {', '.join(missing_c)}...")
            subprocess.run([str(target_py), "-m", "pip", "install", *missing_c, "--no-warn-script-location"], env=check_env)
        if broken_c:
            print(f"  [*] Repairing broken core DLL packages (--force-reinstall): {', '.join(broken_c)}...")
            subprocess.run([str(target_py), "-m", "pip", "install", "--force-reinstall", *broken_c, "--no-warn-script-location"], env=check_env)

    wa_bridge_dir = install_target / "connectors" / "whatsapp" / "bridge"
    if (wa_bridge_dir / "package.json").exists() and not (wa_bridge_dir / "node_modules" / "@whiskeysockets" / "baileys").exists():
        print("  [*] Installing missing WhatsApp Bridge (Baileys) Node.js dependencies...")
        npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
        subprocess.run([npm_cmd, "install"], cwd=str(wa_bridge_dir), shell=True)

    # Verify standalone voices_env Python 3.11 environment
    voices_py = install_target / "data" / "voices_env" / "python.exe"
    if not voices_py.exists():
        voices_py = install_target / "data" / "voices_env" / "Scripts" / "python.exe"

    # Handle Local XTTS Voice Models if chosen (or if already present)
    if voice_choice == "2" or (source_dir / "data" / "voices_env" / "models" / "xtts_v2" / "model.pth").exists():
        models_dir = install_target / "data" / "voices_env" / "models" / "xtts_v2"
        models_dir.mkdir(parents=True, exist_ok=True)
        
        # Check candidate locations if user already has model.pth on disk
        candidate_model_dirs = [
            source_dir / "data" / "voices_env" / "models" / "xtts_v2",
            Path(__file__).resolve().parent / "data" / "voices_env" / "models" / "xtts_v2",
        ]
        found_local = None
        for cd in candidate_model_dirs:
            if (cd / "model.pth").exists():
                found_local = cd
                break

        if found_local:
            print(f"  [*] Copying local model checkpoint files from: {found_local.name}...")
            for mf in ["config.json", "vocab.json", "speakers_xtts.pth", "model.pth"]:
                src_m = found_local / mf
                dst_m = models_dir / mf
                if src_m.exists() and (not dst_m.exists() or dst_m.stat().st_size != src_m.stat().st_size):
                    print(f"    -> Copying {mf} ({src_m.stat().st_size / (1024*1024):.1f} MB)...")
                    shutil.copy2(src_m, dst_m)
            print(tr["xtts_done"])
        elif voice_choice == "2":
            print(tr["downloading_xtts"])
            files_to_download = {
                "config.json": "https://huggingface.co/coqui/XTTS-v2/raw/main/config.json",
                "vocab.json": "https://huggingface.co/coqui/XTTS-v2/raw/main/vocab.json",
                "speakers_xtts.pth": "https://huggingface.co/coqui/XTTS-v2/resolve/main/speakers_xtts.pth",
                "model.pth": "https://huggingface.co/coqui/XTTS-v2/resolve/main/model.pth"
            }
            try:
                for fname, furl in files_to_download.items():
                    target_file = models_dir / fname
                    if not target_file.exists() or target_file.stat().st_size < 1000:
                        download_file_with_progress(furl, target_file)
                    else:
                        print(f"    [✓] {fname} already downloaded.")
                print(tr["xtts_done"])
            except Exception as e:
                print(f"{tr['xtts_failed']} ({e})")

        # Verify required neural voice libraries inside standalone data/voices_env
        v_exe = voices_py if voices_py.exists() else target_py
        if v_exe.exists():
            print(f"\n{tr['installing_voice_pkgs']}")

            def _has_nvidia_gpu() -> bool:
                try:
                    kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}
                    p_gpu = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=5, **kw)
                    return p_gpu.returncode == 0 and "GPU" in (p_gpu.stdout or "")
                except Exception:
                    return False

            v_check = (
                "missing=[]; cpu_only=False;\n"
                "for m,p in [('torch','torch'),('soundfile','soundfile'),('TTS','TTS'),('transformers','transformers==4.46.3'),('tokenizers','tokenizers==0.20.3')]:\n"
                " try:\n"
                "  mod=__import__(m)\n"
                "  if m=='torch' and getattr(getattr(mod,'version',None),'cuda',None) is None: cpu_only=True\n"
                " except Exception: missing.append(p)\n"
                "print(','.join(missing) + ('|TORCH_CPU_ONLY' if cpu_only else ''))"
            )
            res_v = subprocess.run([str(v_exe), "-c", v_check], capture_output=True, text=True)
            raw_v = (res_v.stdout or "").strip()
            torch_cpu_only = "|TORCH_CPU_ONLY" in raw_v
            missing_part = raw_v.split("|", 1)[0]
            missing_v = [x for x in missing_part.split(",") if x]

            cuda_ok = True
            if _has_nvidia_gpu() and ("torch" in missing_v or torch_cpu_only):
                print("  [*] NVIDIA GPU detected — installing CUDA-enabled PyTorch (cu124) for XTTS...")
                cuda_cmd = [
                    str(v_exe), "-m", "pip", "install", "--upgrade",
                    "torch", "torchaudio",
                    "--index-url", "https://download.pytorch.org/whl/cu124",
                    "--no-warn-script-location",
                ]
                res_cuda = subprocess.run(cuda_cmd, capture_output=True, text=True)
                if res_cuda.returncode == 0:
                    missing_v = [x for x in missing_v if x != "torch"]
                    print("  [✓] CUDA PyTorch (cu124) installed inside voices_env.")
                else:
                    cuda_ok = False
                    print(f"  [!] CUDA PyTorch install fell back to standard PyPI ({res_cuda.stderr[:160]})")

            if missing_v:
                install_cmd = [str(v_exe), "-m", "pip", "install", *missing_v, "--no-warn-script-location"]
                res = subprocess.run(install_cmd, capture_output=True, text=True)
                if res.returncode == 0 and cuda_ok:
                    print(tr["voice_pkgs_done"])
                elif res.returncode != 0:
                    print(f"  [!] Note: Neural library setup finished with notice: {res.stderr[:200]}")
                else:
                    print(tr["voice_pkgs_done"])
            else:
                print(tr["voice_pkgs_done"])

    # 6. Create Desktop & Start Menu Shortcuts with Transparent Icon
    print(f"\n{tr['creating_shortcuts']}")
    icon_path = install_target / "assets" / "logo.ico"
    launcher_bat = install_target / "Start-TaliGent.bat"

    desktop_dir = Path(os.environ.get("USERPROFILE", r"C:\Users\Default")) / "Desktop"
    desktop_shortcut = desktop_dir / "TaliGent NextGen.lnk"
    create_windows_shortcut(launcher_bat, desktop_shortcut, icon_path, install_target, "TaliGent NextGen Autonomous AI Assistant")

    # Local folder shortcut
    local_shortcut = install_target / "TaliGent NextGen.lnk"
    create_windows_shortcut(launcher_bat, local_shortcut, icon_path, install_target, "TaliGent NextGen Autonomous AI Assistant")

    # Start Menu Programs shortcut
    start_menu = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    if start_menu.exists():
        start_shortcut = start_menu / "TaliGent NextGen.lnk"
        create_windows_shortcut(launcher_bat, start_shortcut, icon_path, install_target, "TaliGent NextGen Autonomous AI Assistant")

    print(tr["shortcut_done"])
    print(tr["finished"])

    # 7. Post-install prompt
    run_now = input(f"\n{tr['launch_prompt']}").strip().lower()
    if run_now != "n":
        print(tr["starting"])
        # Launch Start-TaliGent.bat directly via os.startfile on Windows for full terminal & runtime initialization
        if sys.platform == "win32" and launcher_bat.exists():
            os.startfile(str(launcher_bat))
        else:
            subprocess.Popen([str(launcher_bat)], cwd=str(install_target), shell=True)

    print("\n" + "=" * 76)
    input(tr["exit_msg"])

if __name__ == "__main__":
    main()
