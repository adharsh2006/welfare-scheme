import os
from typing import Any, Dict, List, Optional
import httpx

from backend.config.settings import load_settings


class RemoteHFClient:
    """
    Shared Remote GPU Inference client using Hugging Face Inference Router API.
    Activated when USE_REMOTE_GPU_INFERENCE=true and HF_API_TOKEN is set.
    Always fails safely so callers can fall back to CPU models without crashing.
    """

    def __init__(
        self,
        api_token: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ):
        cfg = load_settings().get("remote_gpu", {})
        token_env = cfg.get("hf_api_token_env", "HF_API_TOKEN")
        self.api_token = api_token if api_token is not None else os.getenv(token_env, "").strip()
        self.enabled = bool(cfg.get("use_remote_gpu_inference", False) and self.api_token)
        self.base_url = (base_url or cfg.get("hf_router_base", "https://router.huggingface.co/hf-inference/models")).rstrip("/")
        self.timeout_seconds = float(timeout_seconds or cfg.get("timeout_seconds", 15))
        self.fallback_to_cpu = bool(cfg.get("fallback_to_cpu", True))

    def is_available(self) -> bool:
        return self.enabled and bool(self.api_token)

    def post_json(self, model_id: str, payload: Dict[str, Any]) -> Optional[Any]:
        if not self.is_available():
            return None
        url = f"{self.base_url}/{model_id}"
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)",
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=payload)
                if resp.status_code == 200:
                    return resp.json()
        except Exception:
            return None
        return None

    def post_bytes(self, model_id: str, data: bytes, content_type: str = "audio/wav") -> Optional[Any]:
        if not self.is_available():
            return None
        url = f"{self.base_url}/{model_id}"
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": content_type,
            "User-Agent": "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)",
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(url, headers=headers, content=data)
                if resp.status_code == 200:
                    return resp.json()
        except Exception:
            return None
        return None
