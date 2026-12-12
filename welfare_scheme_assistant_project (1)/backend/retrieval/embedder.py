import pickle
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from backend.utils.remote_hf_client import RemoteHFClient


class BaseEmbedder(ABC):
    @abstractmethod
    def fit(self, texts: List[str]) -> None:
        pass

    @abstractmethod
    def encode(self, texts: List[str]) -> np.ndarray:
        pass

    def save(self, path: Path) -> None:
        pass

    def load(self, path: Path) -> bool:
        return False


class TfidfDenseEmbedder(BaseEmbedder):
    """Lightweight CPU-friendly dense L2-normalized vector embedder for FAISS."""

    def __init__(self, max_features: int = 4096):
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=max_features,
            sublinear_tf=True,
            lowercase=True,
        )
        self._fitted = False

    def fit(self, texts: List[str]) -> None:
        if texts:
            self.vectorizer.fit(texts)
            self._fitted = True

    def encode(self, texts: List[str]) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError("TfidfDenseEmbedder must be fitted before encode().")
        mat = self.vectorizer.transform(texts).toarray().astype(np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return mat / norms

    def save(self, path: Path) -> None:
        with open(path, "wb") as f:
            pickle.dump({"vectorizer": self.vectorizer, "fitted": self._fitted}, f)

    def load(self, path: Path) -> bool:
        if not path.exists():
            return False
        with open(path, "rb") as f:
            data = pickle.load(f)
        self.vectorizer = data["vectorizer"]
        self._fitted = data["fitted"]
        return True


class BGEM3Embedder(BaseEmbedder):
    """
    BAAI/bge-m3 multilingual embedder supporting:
    1) Remote GPU Inference via Hugging Face Inference API (USE_REMOTE_GPU_INFERENCE=true + HF_API_TOKEN)
    2) Local GPU sentence-transformers
    3) Safe fallback to TfidfDenseEmbedder when fallback_to_cpu=True
    """

    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        remote_client: Optional[RemoteHFClient] = None,
        fallback_embedder: Optional[TfidfDenseEmbedder] = None,
    ):
        self.model_name = model_name
        self._model = None
        self.remote_client = remote_client or RemoteHFClient()
        self.fallback_embedder = fallback_embedder or TfidfDenseEmbedder()
        self.last_backend_used = "uninitialized"

    def _ensure_local_model(self) -> bool:
        if self._model is not None:
            return True
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
            return True
        except Exception:
            return False

    def fit(self, texts: List[str]) -> None:
        if texts:
            self.fallback_embedder.fit(texts)

    def encode(self, texts: List[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 1), dtype=np.float32)

        if self.remote_client.is_available():
            resp = self.remote_client.post_json(self.model_name, {"inputs": texts})
            if isinstance(resp, list) and len(resp) == len(texts):
                arr = np.asarray(resp, dtype=np.float32)
                if arr.ndim == 3:
                    arr = arr.mean(axis=1)
                norms = np.linalg.norm(arr, axis=1, keepdims=True)
                norms = np.where(norms == 0, 1.0, norms)
                self.last_backend_used = "remote_hf_gpu:BAAI/bge-m3"
                return arr / norms

        if self._ensure_local_model():
            emb = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            self.last_backend_used = "local_gpu:BAAI/bge-m3"
            return np.asarray(emb, dtype=np.float32)

        if self.remote_client.fallback_to_cpu and self.fallback_embedder._fitted:
            self.last_backend_used = "cpu_fallback:tfidf_dense"
            return self.fallback_embedder.encode(texts)

        raise RuntimeError(
            "BGE-M3 requires HF_API_TOKEN with USE_REMOTE_GPU_INFERENCE=true, "
            "or local sentence-transformers, or fitted CPU fallback."
        )

    def save(self, path: Path) -> None:
        self.fallback_embedder.save(path)

    def load(self, path: Path) -> bool:
        return self.fallback_embedder.load(path)


def create_embedder(backend: str, model_name: str = "BAAI/bge-m3") -> BaseEmbedder:
    if backend == "bge_m3":
        return BGEM3Embedder(model_name=model_name)
    return TfidfDenseEmbedder()
