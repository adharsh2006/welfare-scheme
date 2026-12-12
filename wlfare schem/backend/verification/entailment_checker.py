import os
import re
from typing import Any, Dict, Literal, Optional

from backend.config.settings import load_settings
from backend.utils.remote_hf_client import RemoteHFClient
from backend.verification.numeric_validator import validate_claim_numerics

NLILabel = Literal["Entailment", "Contradiction", "Neutral"]

NEGATION_WORDS = {
    "not",
    "no",
    "never",
    "exclude",
    "excludes",
    "excluded",
    "ineligible",
    "neither",
    "nor",
}


class NLIVerifier:
    """
    Multilingual NLI verifier supporting:
    1) Remote GPU mDeBERTa/IndicXNLI via Hugging Face Inference API
    2) Calibrated lexical + negation + numeric heuristic on CPU
    """

    def __init__(
        self,
        backend: str = None,
        entailment_threshold: float = 0.60,
        contradiction_threshold: float = 0.55,
        remote_client: Optional[RemoteHFClient] = None,
    ):
        self.backend = backend or os.getenv("NLI_BACKEND", "calibrated_heuristic")
        self.entailment_threshold = entailment_threshold
        self.contradiction_threshold = contradiction_threshold
        self.remote_client = remote_client or RemoteHFClient()
        self.nli_model = load_settings().get("remote_gpu", {}).get(
            "nli_model", "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
        )
        self.last_backend_used = "calibrated_heuristic"

    def _tokenize(self, text: str) -> set:
        stop = {
            "the", "a", "an", "is", "are", "of", "to", "in", "for",
            "and", "or", "with", "under", "per", "by",
        }
        tokens = set(re.findall(r"[a-z0-9₹]+", (text or "").lower()))
        return tokens - stop

    def verify(self, premise: str, hypothesis: str) -> Dict[str, Any]:
        # Always run deterministic numeric validation first
        num_check = validate_claim_numerics(hypothesis, premise)
        if not num_check["passed"]:
            return {
                "label": "Contradiction",
                "entailment_score": 0.05,
                "contradiction_score": 0.92,
                "neutral_score": 0.03,
                "numeric_validation": num_check,
                "backend": "deterministic_numeric_validator",
            }

        if self.backend in ("indicxnli", "mdeberta") or self.remote_client.is_available():
            remote_res = self._verify_remote_nli(premise, hypothesis, num_check)
            if remote_res is not None:
                self.last_backend_used = f"remote_hf_gpu:{self.nli_model}"
                return remote_res
            if self.backend in ("indicxnli", "mdeberta") and not self.remote_client.fallback_to_cpu:
                raise RuntimeError(
                    f"NLI backend '{self.backend}' requires HF_API_TOKEN with USE_REMOTE_GPU_INFERENCE=true."
                )

        self.last_backend_used = "cpu_calibrated_heuristic"
        return self._verify_calibrated_heuristic(premise, hypothesis, num_check=num_check)

    def _verify_remote_nli(
        self, premise: str, hypothesis: str, num_check: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        if not self.remote_client.is_available():
            return None
        resp = self.remote_client.post_json(
            self.nli_model,
            {"inputs": f"{premise} </s></s> {hypothesis}"},
        )
        items = resp[0] if isinstance(resp, list) and resp and isinstance(resp[0], list) else resp
        if not isinstance(items, list):
            return None

        scores = {"entailment": 0.0, "contradiction": 0.0, "neutral": 0.0}
        for row in items:
            if not isinstance(row, dict):
                continue
            lbl = str(row.get("label", "")).lower()
            sc = float(row.get("score", 0.0))
            if "entail" in lbl:
                scores["entailment"] = sc
            elif "contradict" in lbl:
                scores["contradiction"] = sc
            elif "neutral" in lbl:
                scores["neutral"] = sc

        if scores["contradiction"] >= self.contradiction_threshold:
            label = "Contradiction"
        elif scores["entailment"] >= self.entailment_threshold:
            label = "Entailment"
        else:
            label = "Neutral"

        return {
            "label": label,
            "entailment_score": round(scores["entailment"], 4),
            "contradiction_score": round(scores["contradiction"], 4),
            "neutral_score": round(scores["neutral"], 4),
            "numeric_validation": num_check,
            "backend": f"remote_hf_gpu:{self.nli_model}",
        }

    def _verify_calibrated_heuristic(
        self, premise: str, hypothesis: str, num_check: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        num_check = num_check or validate_claim_numerics(hypothesis, premise)
        if not num_check["passed"]:
            return {
                "label": "Contradiction",
                "entailment_score": 0.05,
                "contradiction_score": 0.92,
                "neutral_score": 0.03,
                "numeric_validation": num_check,
                "backend": "cpu_calibrated_heuristic",
            }

        h_clean = re.sub(r"\s*\[S\d+\]", "", hypothesis or "").strip(" .").lower()
        if h_clean and len(h_clean) >= 8 and h_clean in (premise or "").lower():
            return {
                "label": "Entailment",
                "entailment_score": 0.98,
                "contradiction_score": 0.01,
                "neutral_score": 0.01,
                "numeric_validation": num_check,
                "backend": "cpu_calibrated_heuristic",
            }

        p_toks = self._tokenize(premise)
        h_toks = self._tokenize(hypothesis)
        if not h_toks:
            return {
                "label": "Neutral",
                "entailment_score": 0.0,
                "contradiction_score": 0.0,
                "neutral_score": 1.0,
                "numeric_validation": num_check,
                "backend": "cpu_calibrated_heuristic",
            }

        coverage = len(h_toks & p_toks) / len(h_toks)
        p_neg = len(NEGATION_WORDS & set(re.findall(r"[a-z]+", premise.lower())))
        h_neg = len(NEGATION_WORDS & set(re.findall(r"[a-z]+", hypothesis.lower())))
        polarity_flip = (p_neg > 0) != (h_neg > 0) and coverage >= 0.45

        if polarity_flip:
            return {
                "label": "Contradiction",
                "entailment_score": 0.12,
                "contradiction_score": 0.80,
                "neutral_score": 0.08,
                "numeric_validation": num_check,
                "backend": "cpu_calibrated_heuristic",
            }

        if coverage >= self.entailment_threshold:
            ent_score = min(0.98, 0.55 + 0.43 * coverage)
            return {
                "label": "Entailment",
                "entailment_score": round(ent_score, 4),
                "contradiction_score": 0.04,
                "neutral_score": round(1.0 - ent_score - 0.04, 4),
                "numeric_validation": num_check,
                "backend": "cpu_calibrated_heuristic",
            }

        return {
            "label": "Neutral",
            "entailment_score": round(coverage * 0.7, 4),
            "contradiction_score": 0.10,
            "neutral_score": round(max(0.0, 0.90 - coverage * 0.7), 4),
            "numeric_validation": num_check,
            "backend": "cpu_calibrated_heuristic",
        }
