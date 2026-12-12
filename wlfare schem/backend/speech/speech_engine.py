import os
from pathlib import Path
from typing import Any, Dict, Optional

from backend.config.settings import load_settings
from backend.utils.remote_hf_client import RemoteHFClient


class SpeechEngine:
    """
    Whisper STT (remote GPU via HF Inference API or local whisper) and Tamil/English TTS engine.
    Gracefully reports availability if optional audio libraries or remote tokens are not configured.
    """

    def __init__(self, remote_client: Optional[RemoteHFClient] = None):
        self.stt_backend = os.getenv("STT_BACKEND", "disabled")
        self.tts_backend = os.getenv("TTS_BACKEND", "disabled")
        self.remote_client = remote_client or RemoteHFClient()
        self.whisper_model = load_settings().get("remote_gpu", {}).get(
            "whisper_model", "openai/whisper-small"
        )

    def status(self) -> Dict[str, Any]:
        return {
            "stt_backend": self.stt_backend,
            "tts_backend": self.tts_backend,
            "remote_gpu_stt_available": self.remote_client.is_available(),
            "stt_available": self.stt_backend != "disabled" or self.remote_client.is_available(),
            "tts_available": self.tts_backend != "disabled",
        }

    def transcribe_audio(self, audio_path: Path, language: Optional[str] = None) -> Dict[str, Any]:
        if self.remote_client.is_available() and audio_path.exists():
            data = audio_path.read_bytes()
            resp = self.remote_client.post_bytes(self.whisper_model, data, content_type="audio/wav")
            if isinstance(resp, dict) and resp.get("text"):
                return {
                    "success": True,
                    "text": resp["text"].strip(),
                    "language": language or "en",
                    "backend": f"remote_hf_gpu:{self.whisper_model}",
                }

        if self.stt_backend == "whisper":
            try:
                import whisper  # type: ignore
                model = whisper.load_model("base")
                res = model.transcribe(str(audio_path), language=language)
                return {
                    "success": True,
                    "text": res.get("text", "").strip(),
                    "language": res.get("language", language or "en"),
                    "backend": "local_whisper",
                }
            except ImportError:
                pass
        return {
            "success": False,
            "text": "",
            "error": "Whisper STT is not enabled. Set HF_API_TOKEN + USE_REMOTE_GPU_INFERENCE=true for remote GPU Whisper, or STT_BACKEND=whisper locally.",
        }

    def synthesize_speech(self, text: str, language: str = "ta", output_path: Optional[Path] = None) -> Dict[str, Any]:
        if self.tts_backend == "gtts":
            try:
                from gtts import gTTS  # type: ignore
                out = output_path or Path("data/uploads/tts_output.mp3")
                out.parent.mkdir(parents=True, exist_ok=True)
                tts = gTTS(text=text, lang="ta" if language == "ta" else "en")
                tts.save(str(out))
                return {"success": True, "audio_path": str(out), "backend": "gtts"}
            except ImportError:
                pass
        return {
            "success": False,
            "error": "Tamil/English TTS is not enabled in this environment. Set TTS_BACKEND=gtts with gTTS installed.",
        }
