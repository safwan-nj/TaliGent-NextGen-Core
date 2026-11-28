import os
import sys
import math
import struct
import io
import wave
import logging
from typing import List, Union, Optional

logger = logging.getLogger("AudioFeedback")


def _generate_wav(
    frequencies: Union[float, List[float]],
    duration: float = 0.20,
    sample_rate: int = 22050,
    volume: float = 0.35,
    envelope: str = "smooth",
    vibrato_rate: float = 0.0,
    vibrato_depth: float = 0.0,
    freq_slide: float = 0.0
) -> bytes:
    """Generate in-memory PCM 16-bit mono WAV bytes for smooth synthesized audio cues."""
    return _generate_sequence_wav([
        {
            "frequencies": frequencies,
            "duration": duration,
            "volume": volume,
            "envelope": envelope,
            "vibrato_rate": vibrato_rate,
            "vibrato_depth": vibrato_depth,
            "freq_slide": freq_slide
        }
    ], sample_rate=sample_rate)


def _generate_sequence_wav(
    sequence: List[dict],
    sample_rate: int = 22050
) -> bytes:
    """Generate in-memory PCM 16-bit mono WAV bytes for a sequence of musical tones/cues as a single valid WAV file."""
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        all_samples = []
        for note in sequence:
            freqs = note.get("frequencies", note.get("freq", 440.0))
            if not isinstance(freqs, list):
                freqs = [freqs]
            duration = float(note.get("duration", 0.12))
            volume = float(note.get("volume", 0.32))
            envelope = note.get("envelope", "smooth")
            vibrato_rate = float(note.get("vibrato_rate", 0.0))
            vibrato_depth = float(note.get("vibrato_depth", 0.0))
            freq_slide = float(note.get("freq_slide", 0.0))

            num_frames = int(sample_rate * duration)
            phase = 0.0
            for i in range(num_frames):
                t = i / float(sample_rate)
                t_ratio = i / float(max(1, num_frames))

                # Envelope shaping
                if envelope == "percussive":
                    env = math.exp(-t_ratio * 4.8)
                elif envelope == "bell":
                    env = (math.sin(t_ratio * math.pi) ** 0.5) * math.exp(-t_ratio * 1.8)
                else:
                    env = math.sin(t_ratio * math.pi) ** 0.8

                # Pitch slide
                slide_mult = 1.0 + (freq_slide * t_ratio)
                # Vibrato
                vib = math.sin(2.0 * math.pi * vibrato_rate * t) * vibrato_depth if vibrato_rate > 0 else 0.0

                sample_val = 0.0
                for freq in freqs:
                    effective_freq = freq * slide_mult + vib
                    phase += 2.0 * math.pi * effective_freq / sample_rate
                    sample_val += math.sin(phase)

                sample_val = (sample_val / max(1, len(freqs))) * volume * env
                clamped = max(-1.0, min(1.0, sample_val))
                all_samples.append(int(clamped * 32767.0))

        data = struct.pack(f'<{len(all_samples)}h', *all_samples)
        wf.writeframes(data)
    return buf.getvalue()


from pathlib import Path

def get_sounds_dir() -> Path:
    """Returns directory for physical audio sound assets."""
    if getattr(sys, "frozen", False):
        base = Path(sys._MEIPASS)
        candidate = base / "assets" / "sounds"
        if candidate.exists():
            return candidate
    root = Path(__file__).resolve().parent.parent
    sounds_dir = root / "assets" / "sounds"
    sounds_dir.mkdir(parents=True, exist_ok=True)
    return sounds_dir


class SoundManager:
    """
    Focused, clean procedural audio feedback engine.
    Supports only 3 essential user events with physical WAV files in assets/sounds/:
    1. Completion / Answer (إنجاز المهمة والإجابة)
    2. Permission / Confirmation (طلب الإذن والبيانات)
    3. Error / Failure (حدوث خطأ)
    Zero Windows warning beeps. Completely silent when disabled or muted.
    """
    _instance: Optional["SoundManager"] = None

    def __init__(self):
        self.muted: bool = False
        self.completion_sound: str = "chime"
        self.permission_sound: str = "knock_ding"
        self.error_sound: str = "warning_chord"
        self._cache = {}
        self.sounds_dir = get_sounds_dir()
        self._ensure_sound_files()

    @classmethod
    def get_instance(cls) -> "SoundManager":
        if cls._instance is None:
            cls._instance = SoundManager()
        return cls._instance

    def _ensure_sound_files(self):
        """Generate and save real, physical WAV files into assets/sounds/ so they are inspectable and customizable."""
        sound_generators = {
            # --- 1. Completion Variants ---
            "completion_chime": lambda: _generate_sequence_wav([
                {"freq": 523.25, "duration": 0.08, "envelope": "bell", "volume": 0.82},
                {"freq": 659.25, "duration": 0.08, "envelope": "bell", "volume": 0.85},
                {"freq": 783.99, "duration": 0.10, "envelope": "bell", "volume": 0.88},
                {"freq": 1046.50, "duration": 0.32, "envelope": "bell", "volume": 0.92}
            ]),
            "completion_knock_fanfare": lambda: _generate_sequence_wav([
                {"freq": [1200.0, 2400.0], "duration": 0.045, "envelope": "percussive", "volume": 0.88},
                {"freq": 100.0, "duration": 0.065, "envelope": "smooth", "volume": 0.0},
                {"freq": [1280.0, 2560.0], "duration": 0.050, "envelope": "percussive", "volume": 0.90},
                {"freq": 100.0, "duration": 0.085, "envelope": "smooth", "volume": 0.0},
                {"freq": 523.25, "duration": 0.08, "envelope": "bell", "volume": 0.80},
                {"freq": 659.25, "duration": 0.08, "envelope": "bell", "volume": 0.84},
                {"freq": 783.99, "duration": 0.26, "envelope": "bell", "volume": 0.88}
            ]),
            "completion_gentle": lambda: _generate_wav(783.99, duration=0.35, envelope="bell", volume=0.80),

            # --- 2. Permission Variants ---
            "permission_knock_ding": lambda: _generate_sequence_wav([
                {"freq": [1200.0, 2400.0], "duration": 0.045, "envelope": "percussive", "volume": 0.88},
                {"freq": 100.0, "duration": 0.065, "envelope": "smooth", "volume": 0.0},
                {"freq": [1280.0, 2560.0], "duration": 0.050, "envelope": "percussive", "volume": 0.90},
                {"freq": 100.0, "duration": 0.085, "envelope": "smooth", "volume": 0.0},
                {"freq": 587.33, "duration": 0.10, "envelope": "bell", "volume": 0.80},
                {"freq": 880.00, "duration": 0.25, "envelope": "bell", "volume": 0.88}
            ]),
            "permission_dual_tone": lambda: _generate_sequence_wav([
                {"freq": 659.25, "duration": 0.10, "envelope": "bell", "volume": 0.82},
                {"freq": 987.77, "duration": 0.22, "envelope": "bell", "volume": 0.86}
            ]),
            "permission_soft": lambda: _generate_wav(880.0, duration=0.22, envelope="bell", volume=0.75),

            # --- 3. Error Variants ---
            "error_warning_chord": lambda: _generate_wav([220.0, 311.13], duration=0.28, envelope="percussive", volume=0.88),
            "error_crisp_tap": lambda: _generate_sequence_wav([
                {"freq": [1100.0, 2200.0], "duration": 0.045, "envelope": "percussive", "volume": 0.84},
                {"freq": 100.0, "duration": 0.065, "envelope": "smooth", "volume": 0.0},
                {"freq": [950.0, 1900.0], "duration": 0.065, "envelope": "percussive", "volume": 0.88}
            ]),
        }

        # Mirror target directory for dist if built
        dist_sounds = Path(__file__).resolve().parent.parent / "dist" / "TaliGent" / "assets" / "sounds"
        if dist_sounds.parent.exists():
            dist_sounds.mkdir(parents=True, exist_ok=True)

        for name, gen_fn in sound_generators.items():
            wav_file = self.sounds_dir / f"{name}.wav"
            try:
                wav_bytes = gen_fn()
                self._cache[name] = wav_bytes
                if not wav_file.exists() or wav_file.stat().st_size == 0:
                    with open(wav_file, "wb") as f:
                        f.write(wav_bytes)
                if dist_sounds.exists():
                    dist_file = dist_sounds / f"{name}.wav"
                    if not dist_file.exists() or dist_file.stat().st_size == 0:
                        with open(dist_file, "wb") as f:
                            f.write(wav_bytes)
            except Exception as e:
                logger.error(f"Failed to generate sound file {name}: {e}")

    def get_sound_file(self, sound_key: str) -> Optional[Path]:
        """Returns the physical Path of the WAV sound file."""
        wav_file = self.sounds_dir / f"{sound_key}.wav"
        if wav_file.exists():
            return wav_file
        # Check dist location fallback
        dist_file = Path(__file__).resolve().parent.parent / "dist" / "TaliGent" / "assets" / "sounds" / f"{sound_key}.wav"
        if dist_file.exists():
            return dist_file
        # Generate on-demand if missing
        self._ensure_sound_files()
        if wav_file.exists():
            return wav_file
        return None

    def _play_sound_key(self, sound_key: str):
        """Play WAV audio by key using physical file via Windows WinMM."""
        if sys.platform != "win32" or self.muted:
            return
        wav_file = self.get_sound_file(sound_key)
        try:
            import winsound
            if wav_file and wav_file.exists():
                winsound.PlaySound(str(wav_file.resolve()), winsound.SND_FILENAME | winsound.SND_ASYNC)
            elif sound_key in self._cache:
                # In-memory fallback
                winsound.PlaySound(self._cache[sound_key], winsound.SND_MEMORY | winsound.SND_ASYNC)
        except Exception as e:
            logger.error(f"Audio playback error for {sound_key}: {e}")

    # ================= User Configurable Event Methods =================
    def play_task_complete(self):
        """Plays user-selected completion sound."""
        if self.muted or self.completion_sound == "mute":
            return
        self._play_sound_key(f"completion_{self.completion_sound}")

    def play_permission_request(self):
        """Plays user-selected permission request sound."""
        if self.muted or self.permission_sound == "mute":
            return
        self._play_sound_key(f"permission_{self.permission_sound}")

    def play_error(self):
        """Plays user-selected error sound."""
        if self.muted or self.error_sound == "mute":
            return
        self._play_sound_key(f"error_{self.error_sound}")

    def preview_sound(self, event_type: str, variant: str):
        """Preview a specific sound variant in Assistant Studio."""
        if not variant or variant == "mute":
            return
        key = f"{event_type}_{variant}"
        # For preview testing, bypass mute state
        was_muted = self.muted
        self.muted = False
        try:
            self._play_sound_key(key)
        finally:
            self.muted = was_muted

    # Legacy compatibility stubs (completely silent as requested by user)
    def play_task_start(self):
        pass

    def play_jelly_squish(self):
        pass

    def play_thinking_chime(self):
        pass

    def play_celebration_fanfare(self):
        pass

    def play_boredom_whistle(self):
        pass


sound_manager = SoundManager.get_instance()

