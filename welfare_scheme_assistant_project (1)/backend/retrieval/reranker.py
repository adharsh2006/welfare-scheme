import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from backend.utils.remote_hf_client import RemoteHFClient


class BaseReranker(ABC):
    @abstractmethod
    def rerank(
        self, query: str, candidates: List[Dict[str, Any]], top_n: int = 5
    ) -> List[Dict[str, Any]]:
        pass


class LexicalCrossReranker(BaseReranker):
    """CPU-fast cross-scoring reranker prioritizing exact scheme names, numbers, and Central Govt."""

    def _tokenize(self, text: str) -> set:
        stop = {"what", "is", "the", "and", "or", "for", "to", "in", "of", "a", "an", "under", "who", "are", "how", "much", "do", "can", "i", "my", "with", "on", "by"}
        return set(re.findall(r"[a-z]{2,}|₹?[0-9]+(?:,[0-9]+)*", text.lower())) - stop

    def rerank(
        self, query: str, candidates: List[Dict[str, Any]], top_n: int = 5
    ) -> List[Dict[str, Any]]:
        q_tokens = self._tokenize(query)
        q_lower = query.lower()
        scored: List[Dict[str, Any]] = []

        for item in candidates:
            chunk = item["chunk"]
            c_tokens = self._tokenize(chunk.text)

            overlap = len(q_tokens & c_tokens) / max(len(q_tokens), 1)
            scheme_bonus = 0.35 if chunk.scheme_name.lower() in q_lower else 0.0
            acronym_hits = sum(
                1 for t in q_tokens if len(t) >= 3 and t in chunk.scheme_id.lower()
            )
            acronym_bonus = 0.25 * min(acronym_hits, 2)
            central_bonus = 0.05 if chunk.classification == "Central" else 0.0

            if overlap < 0.20 and scheme_bonus == 0.0 and acronym_hits == 0:
                rerank_score = 0.0
            else:
                rrf_score = float(item.get("rrf_score", 0.0))
                rerank_score = round(
                    0.55 * overlap + 0.35 * min(rrf_score * 15.0, 1.0) + scheme_bonus + acronym_bonus + central_bonus,
                    4,
                )
            enriched = dict(item)
            enriched["rerank_score"] = rerank_score
            scored.append(enriched)

        scored.sort(key=lambda x: x["rerank_score"], reverse=True)
        return scored[:top_n]


class BGERerankerV2M3(BaseReranker):
    """
    BAAI/bge-reranker-v2-m3 cross-encoder reranker supporting:
    1) Remote GPU Inference via Hugging Face Inference API
    2) Local FlagEmbedding GPU model
    3) Safe fallback to LexicalCrossReranker
    """

    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-v2-m3",
        remote_client: Optional[RemoteHFClient] = None,
    ):
        self.model_name = model_name
        self._reranker = None
        self.remote_client = remote_client or RemoteHFClient()
        self.fallback_reranker = LexicalCrossReranker()
        self.last_backend_used = "uninitialized"

    def _ensure_local_model(self) -> bool:
        if self._reranker is not None:
            return True
        try:
            from FlagEmbedding import FlagReranker
            self._reranker = FlagReranker(self.model_name, use_fp16=True)
            return True
        except Exception:
            return False

    def rerank(
        self, query: str, candidates: List[Dict[str, Any]], top_n: int = 5
    ) -> List[Dict[str, Any]]:
        if not candidates:
            return []

        if self.remote_client.is_available():
            docs = [c["chunk"].text for c in candidates]
            resp = self.remote_client.post_json(
                self.model_name,
                {"inputs": {"source_sentence": query, "sentences": docs}},
            )
            if isinstance(resp, list) and len(resp) == len(candidates):
                out: List[Dict[str, Any]] = []
                for item, sc in zip(candidates, resp):
                    enriched = dict(item)
                    enriched["rerank_score"] = round(float(sc), 4)
                    out.append(enriched)
                out.sort(key=lambda x: x["rerank_score"], reverse=True)
                self.last_backend_used = "remote_hf_gpu:BAAI/bge-reranker-v2-m3"
                return out[:top_n]

        if self._ensure_local_model():
            pairs = [[query, c["chunk"].text] for c in candidates]
            scores = self._reranker.compute_score(pairs, normalize=True)
            if isinstance(scores, float):
                scores = [scores]
            out = []
            for item, sc in zip(candidates, scores):
                enriched = dict(item)
                enriched["rerank_score"] = float(sc)
                out.append(enriched)
            out.sort(key=lambda x: x["rerank_score"], reverse=True)
            self.last_backend_used = "local_gpu:BAAI/bge-reranker-v2-m3"
            return out[:top_n]

        if self.remote_client.fallback_to_cpu:
            self.last_backend_used = "cpu_fallback:lexical_cross"
            return self.fallback_reranker.rerank(query, candidates, top_n=top_n)

        raise RuntimeError("BGERerankerV2M3 unavailable and CPU fallback disabled.")


def create_reranker(backend: str, model_name: str = "BAAI/bge-reranker-v2-m3") -> BaseReranker:
    if backend == "bge_reranker_v2_m3":
        return BGERerankerV2M3(model_name=model_name)
    return LexicalCrossReranker()
