import os
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import requests

from backend.config.settings import load_settings
from backend.ingestion.knowledge_base import SchemeKnowledgeBase


GROUNDING_SYSTEM_PROMPT = """You are a trustworthy Indian Government Welfare Scheme Assistant.
Follow these strict rules:
1. Answer ONLY from the retrieved official evidence below.
2. Do NOT invent missing eligibility requirements.
3. Do NOT assume an application deadline; if not stated, say UNKNOWN.
4. Preserve all numerical values, Rupee amounts, percentages, and dates verbatim.
5. Attach citation slots [S1], [S2], etc. to every important claim.
6. Clearly state UNKNOWN information rather than guessing.
7. Clearly distinguish Central Government schemes from State (e.g., Tamil Nadu) schemes.
8. Do NOT provide unsupported eligibility guarantees."""


class BaseLLM(ABC):
    @abstractmethod
    def generate(self, query: str, evidence: List[Dict[str, Any]]) -> str:
        pass


class OpenAICompatibleLLM(BaseLLM):
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model_name: str,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        fallback_llm: Optional[BaseLLM] = None,
    ):
        cfg = load_settings().get("llm", {})
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model_name = model_name
        self.timeout_seconds = float(timeout_seconds or cfg.get("timeout_seconds", 20))
        self.max_retries = int(max_retries if max_retries is not None else cfg.get("max_retries", 2))
        self.fallback_llm = fallback_llm or GroundedExtractiveLLM()
        self.last_backend_used = f"openai_compatible:{model_name}"

    def generate(self, query: str, evidence: List[Dict[str, Any]]) -> str:
        if not evidence:
            return ""
        context_blocks = []
        for idx, item in enumerate(evidence, start=1):
            ch = item["chunk"]
            context_blocks.append(
                f"[S{idx}] ({ch.classification} | {ch.scheme_name} | {ch.section} | {ch.official_source_url})\n{ch.text}"
            )
        user_msg = (
            f"Question: {query}\n\nRetrieved Official Evidence:\n"
            + "\n\n".join(context_blocks)
        )

        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                resp = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model_name,
                        "messages": [
                            {"role": "system", "content": GROUNDING_SYSTEM_PROMPT},
                            {"role": "user", "content": user_msg},
                        ],
                        "temperature": 0.1,
                    },
                    timeout=self.timeout_seconds,
                )
                resp.raise_for_status()
                self.last_backend_used = f"openai_compatible:{self.model_name}"
                return resp.json()["choices"][0]["message"]["content"]
            except Exception as e:
                last_err = e
                if attempt < self.max_retries:
                    time.sleep(0.5 * (attempt + 1))

        # Safe fallback to zero-hallucination extractive generator on timeout/error
        self.last_backend_used = f"extractive_fallback(after:{type(last_err).__name__})"
        return self.fallback_llm.generate(query, evidence)


class GroundedExtractiveLLM(BaseLLM):
    """
    Zero-hallucination CPU fallback generator that constructs structured,
    citation-slotted answers strictly from retrieved chunks and verified records.
    """

    def __init__(self, kb: SchemeKnowledgeBase = None):
        self.kb = kb or SchemeKnowledgeBase()
        self.last_backend_used = "grounded_extractive"

    def generate(self, query: str, evidence: List[Dict[str, Any]]) -> str:
        if not evidence:
            return ""

        seen_schemes: Dict[str, List[Dict[str, Any]]] = {}
        for idx, item in enumerate(evidence, start=1):
            sid = item["chunk"].scheme_id
            item_copy = dict(item)
            item_copy["slot"] = f"S{idx}"
            seen_schemes.setdefault(sid, []).append(item_copy)

        lines: List[str] = []
        for sid, items in seen_schemes.items():
            ch0 = items[0]["chunk"]
            level_label = (
                f"{ch0.classification} Government Scheme ({ch0.state_name})"
                if ch0.classification == "State" and ch0.state_name
                else f"{ch0.classification} Government Scheme"
            )
            slots = " ".join(f"[{it['slot']}]" for it in items)
            lines.append(f"{ch0.scheme_name} is a {level_label} under {ch0.ministry} {slots}.")

            for it in items:
                body = it["chunk"].text.split("\n", 1)[-1].strip()
                lines.append(f"{body} [{it['slot']}].")
            lines.append(
                f"Official Source: {ch0.official_source_url} [{items[0]['slot']}]."
            )

        return "\n".join(lines)



class GeminiLLM(BaseLLM):
    def __init__(
        self,
        model_name: Optional[str] = None,
        fallback_llm: Optional[BaseLLM] = None,
    ):
        from backend.utils.gemini_client import GeminiMultiKeyClient
        self.client = GeminiMultiKeyClient(model_name=model_name)
        self.fallback_llm = fallback_llm or GroundedExtractiveLLM()
        self.last_backend_used = f"gemini:{self.client.model_name}"

    def generate(self, query: str, evidence: List[Dict[str, Any]]) -> str:
        if not evidence:
            return ""
        context_blocks = []
        for idx, item in enumerate(evidence, start=1):
            ch = item["chunk"]
            context_blocks.append(
                f"[S{idx}] ({ch.classification} | {ch.scheme_name} | {ch.section} | {ch.official_source_url})\n{ch.text}"
            )
        user_msg = (
            f"Question: {query}\n\nRetrieved Official Evidence:\n"
            + "\n\n".join(context_blocks)
        )
        res = self.client.generate_content(
            prompt=user_msg,
            system_instruction=GROUNDING_SYSTEM_PROMPT,
            use_google_search=False,
            temperature=0.1,
        )
        if res and res.get("text"):
            self.last_backend_used = f"gemini:{self.client.model_name}"
            return res["text"]
        self.last_backend_used = f"extractive_fallback(after:{self.client.last_error or 'gemini_unavailable'})"
        return self.fallback_llm.generate(query, evidence)


def create_llm_client(kb: SchemeKnowledgeBase = None) -> BaseLLM:
    provider = os.getenv("LLM_PROVIDER", "").lower().strip()
    gemini_keys = os.getenv("GEMINI_API_KEYS", "").strip() or os.getenv("GEMINI_API_KEY", "").strip()
    if not provider:
        provider = "gemini" if gemini_keys else "extractive"
    if provider == "gemini" and gemini_keys:
        return GeminiLLM(
            model_name=os.getenv("GEMINI_MODEL_NAME", "gemini-3.1-flash-lite"),
            fallback_llm=GroundedExtractiveLLM(kb=kb),
        )
    api_key = os.getenv("LLM_API_KEY", "")
    base_url = os.getenv("LLM_BASE_URL", "")
    model_name = os.getenv("LLM_MODEL_NAME", "Qwen/Qwen2.5-7B-Instruct")
    if provider == "openai_compatible" and api_key and base_url:
        return OpenAICompatibleLLM(
            base_url=base_url,
            api_key=api_key,
            model_name=model_name,
            fallback_llm=GroundedExtractiveLLM(kb=kb),
        )
    return GroundedExtractiveLLM(kb=kb)
