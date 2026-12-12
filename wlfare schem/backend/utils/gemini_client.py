import json
import os
import re
from typing import Any, Dict, List, Optional
import httpx


class GeminiMultiKeyClient:
    """
    Gemini REST API client with automatic multi-key rotation across
    GEMINI_API_KEYS (comma-separated) and GEMINI_API_KEY.
    Never hardcodes API keys; reads strictly from environment variables.
    """

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(
        self,
        api_keys: Optional[List[str]] = None,
        model_name: Optional[str] = None,
        timeout_seconds: float = 20.0,
    ):
        self.api_keys = api_keys if api_keys is not None else self._load_keys_from_env()
        self.model_name = model_name or os.getenv("GEMINI_MODEL_NAME", "gemini-3.1-flash-lite")
        self.timeout_seconds = float(timeout_seconds)
        self._key_index = 0
        self.last_error: Optional[str] = None

    @staticmethod
    def _load_keys_from_env() -> List[str]:
        keys: List[str] = []
        raw_multi = os.getenv("GEMINI_API_KEYS", "")
        for part in raw_multi.split(","):
            k = part.strip()
            if k and k not in keys:
                keys.append(k)
        single = os.getenv("GEMINI_API_KEY", "").strip()
        if single and single not in keys:
            keys.append(single)
        return keys

    def is_available(self) -> bool:
        return len(self.api_keys) > 0

    def generate_content(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        use_google_search: bool = False,
        temperature: float = 0.1,
    ) -> Optional[Dict[str, Any]]:
        if not self.api_keys:
            self.last_error = "No GEMINI_API_KEYS or GEMINI_API_KEY configured."
            return None

        payload: Dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature},
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if use_google_search:
            payload["tools"] = [{"google_search": {}}]

        url = f"{self.BASE_URL}/{self.model_name}:generateContent"
        n = len(self.api_keys)
        for attempt in range(n):
            idx = (self._key_index + attempt) % n
            key = self.api_keys[idx]
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.post(
                        url,
                        headers={
                            "x-goog-api-key": key,
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
                if resp.status_code == 200:
                    self._key_index = (idx + 1) % n
                    data = resp.json()
                    cands = data.get("candidates") or []
                    if not cands:
                        self.last_error = "Empty candidates from Gemini."
                        continue
                    parts = (cands[0].get("content") or {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts).strip()
                    grounding = cands[0].get("groundingMetadata") or {}
                    urls: List[Dict[str, str]] = []
                    for gc in grounding.get("groundingChunks") or []:
                        web = gc.get("web") or {}
                        if web.get("uri"):
                            urls.append({"url": web["uri"], "title": web.get("title", "")})
                    self.last_error = None
                    return {"text": text, "grounding_urls": urls, "model": self.model_name}
                if resp.status_code in (429, 403, 500, 503):
                    self.last_error = f"HTTP {resp.status_code} on key index {idx}"
                    continue
                self.last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
                return None
            except Exception as e:
                self.last_error = f"{type(e).__name__}: {e}"
                continue
        return None

    def generate_json(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        res = self.generate_content(
            prompt=prompt,
            system_instruction=system_instruction,
            use_google_search=False,
            temperature=0.0,
        )
        if not res or not res.get("text"):
            return None
        raw = res["text"]
        # Strip markdown fences if present
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
        candidate = m.group(1) if m else raw
        try:
            return json.loads(candidate)
        except Exception:
            m2 = re.search(r"\{.*\}", candidate, re.DOTALL)
            if m2:
                try:
                    return json.loads(m2.group(0))
                except Exception:
                    return None
            return None
