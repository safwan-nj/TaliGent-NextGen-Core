import ctypes
import sys
import os
from pathlib import Path
from typing import Dict, Optional

def get_base_dir() -> Path:
    """
    Returns the root directory of the application.
    If running as a PyInstaller bundle, returns sys._MEIPASS.
    Otherwise returns the repository root.
    """
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS).resolve()
    return Path(__file__).resolve().parent.parent

def get_app_data_dir() -> Path:
    """
    Returns the directory where mutable data (sessions, assistants, souls) should persist.
    If frozen, returns the directory containing the .exe file.
    Otherwise returns the repository root.
    """
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent

def get_assets_dir() -> Path:
    """
    Returns the assets directory.
    Checks user app data dir first (so user can add custom images next to .exe),
    then falls back to bundled assets.
    """
    user_assets = get_app_data_dir() / "assets"
    if user_assets.exists():
        return user_assets
    return get_base_dir() / "assets"

def get_characters_dir() -> Path:
    """Returns the characters directory."""
    chars_dir = get_assets_dir() / "characters"
    if not chars_dir.exists():
        chars_dir.mkdir(parents=True, exist_ok=True)
    return chars_dir

def get_data_file(rel_path: str) -> Path:
    """
    Returns the path to a data file (e.g. data/assistants.json).
    Ensures the parent directory exists in the persistent app data dir.
    """
    target = get_app_data_dir() / rel_path
    if not target.exists():
        # Fall back to bundle copy if available
        bundled = get_base_dir() / rel_path
        if bundled.exists() and not target.exists():
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                import shutil
                shutil.copy2(bundled, target)
            except Exception:
                pass
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def suppress_windows_dll_popups() -> None:
    """Prevent blocking Windows native LoadLibrary/critical DLL error modal dialogs."""
    if sys.platform != "win32":
        return
    try:
        # SEM_FAILCRITICALERRORS (0x0001) | SEM_NOGPFAULTERRORBOX (0x0002) | SEM_NOOPENFILEERRORBOX (0x8000)
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    except Exception:
        pass


def build_isolated_subprocess_env(
    target_python: Optional[Path] = None,
    strip_runtime: bool = True,
) -> Dict[str, str]:
    """Build a subprocess environment isolated from TaliGent's bundled runtime Python leakage."""
    env = os.environ.copy()
    for var in ("PYTHONHOME", "PYTHONEXECUTABLE", "PYTHONPATH", "VIRTUAL_ENV"):
        env.pop(var, None)

    path_parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    if strip_runtime:
        runtime_py_dirs = [
            os.path.normcase(os.path.normpath(str(get_app_data_dir() / "runtime" / "python"))),
            os.path.normcase(os.path.normpath(str(get_base_dir() / "runtime" / "python"))),
        ]
        cleaned_parts = []
        for entry in path_parts:
            norm_entry = os.path.normcase(os.path.normpath(entry.strip().strip('"')))
            if any(norm_entry == rp or norm_entry.startswith(rp + os.sep) for rp in runtime_py_dirs):
                continue
            cleaned_parts.append(entry)
        path_parts = cleaned_parts

    if target_python is not None:
        tp = Path(target_python).resolve()
        env_root = tp.parent.parent if tp.parent.name.lower() == "scripts" else tp.parent
        env["PYTHONNOUSERSITE"] = "1"
        env.pop("CONDA_PREFIX", None)
        env.pop("CONDA_DEFAULT_ENV", None)
        prepend_candidates = [
            env_root,
            env_root / "Scripts",
            env_root / "DLLs",
            env_root / "Library" / "bin",
            env_root / "Lib" / "site-packages" / "torch" / "lib",
        ]
        existing_prepend = [str(p) for p in prepend_candidates if p.exists()]
        existing_norm = {os.path.normcase(os.path.normpath(p)) for p in existing_prepend}
        filtered_tail = [
            p for p in path_parts
            if os.path.normcase(os.path.normpath(p.strip().strip('"'))) not in existing_norm
        ]
        path_parts = existing_prepend + filtered_tail

    env["PATH"] = os.pathsep.join(path_parts)
    return env

