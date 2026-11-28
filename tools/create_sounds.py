"""
Direct generator script to write physical WAV sound files to disk immediately.
Run this script: python create_sounds.py
"""
import sys
import os
from pathlib import Path

# Ensure root directory in path
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))

from core.audio_feedback import sound_manager, get_sounds_dir

if __name__ == "__main__":
    sounds_dir = get_sounds_dir()
    print(f"Generating physical sound files in: {sounds_dir}")
    sound_manager._ensure_sound_files()
    files = list(sounds_dir.glob("*.wav"))
    print(f"Generated {len(files)} WAV files successfully:")
    for f in files:
        print(f"  - {f.name} ({f.stat().st_size} bytes)")

