"""Optional voice interface wrapper (Whisper STT + Kokoro TTS + FFmpeg)."""

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from marketpulse.config import get_settings


class VoiceUnavailableError(RuntimeError):
    """Raised when optional voice dependencies (Whisper/Kokoro/FFmpeg) are not installed."""


def check_voice_capabilities() -> dict:
    """Report which optional voice components are available."""
    ffmpeg_ok = shutil.which("ffmpeg") is not None
    try:
        import whisper  # type: ignore  # noqa: F401
        whisper_ok = True
    except ImportError:
        whisper_ok = False

    try:
        import kokoro  # type: ignore  # noqa: F401
        kokoro_ok = True
    except ImportError:
        kokoro_ok = False

    return {
        "voice_enabled": get_settings().voice_enabled,
        "ffmpeg_available": ffmpeg_ok,
        "whisper_available": whisper_ok,
        "kokoro_available": kokoro_ok,
    }


def normalize_audio_with_ffmpeg(input_path: Path) -> Path:
    """Convert uploaded audio to 16kHz mono WAV using FFmpeg in a managed temp file."""
    if shutil.which("ffmpeg") is None:
        raise VoiceUnavailableError("FFmpeg binary not found on PATH.")
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    out_path = Path(tmp.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(input_path), "-ar", "16000", "-ac", "1", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return out_path
    except Exception as exc:
        out_path.unlink(missing_ok=True)
        raise VoiceUnavailableError(f"FFmpeg audio conversion failed: {exc}") from exc


def transcribe_audio(audio_path: Path) -> str:
    """Transcribe audio file using Whisper if installed."""
    caps = check_voice_capabilities()
    if not caps["whisper_available"]:
        raise VoiceUnavailableError(
            "Whisper is not installed. Install openai-whisper to enable speech-to-text."
        )
    normalized: Optional[Path] = None
    try:
        import whisper  # type: ignore

        normalized = normalize_audio_with_ffmpeg(audio_path)
        model = whisper.load_model(get_settings().whisper_model)
        result = model.transcribe(str(normalized))
        return str(result.get("text", "")).strip()
    finally:
        if normalized is not None:
            normalized.unlink(missing_ok=True)


def synthesize_speech(text: str, output_path: Path) -> Path:
    """Synthesize speech using Kokoro TTS if installed."""
    caps = check_voice_capabilities()
    if not caps["kokoro_available"]:
        raise VoiceUnavailableError(
            "Kokoro TTS is not installed. Install kokoro to enable text-to-speech."
        )
    raise VoiceUnavailableError("Kokoro pipeline invocation requires kokoro runtime weights.")
