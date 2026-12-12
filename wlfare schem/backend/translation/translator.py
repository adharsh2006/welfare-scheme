import os
import re
from typing import Dict, Optional, Tuple

from backend.config.settings import load_settings
from backend.translation.span_locker import SpanLocker
from backend.utils.remote_hf_client import RemoteHFClient


TAMIL_QUERY_GLOSSARY: Dict[str, str] = {
    "விவசாயி": "farmer",
    "விவசாய": "agriculture",
    "மாணவர்": "student",
    "கல்வி": "education",
    "உதவித்தொகை": "scholarship",
    "மருத்துவம்": "healthcare",
    "காப்பீடு": "insurance",
    "வீடு": "housing",
    "கடன்": "loan",
    "ஓய்வூதியம்": "pension",
    "பெண்கள்": "women",
    "தகுதி": "eligibility",
    "ஆவணங்கள்": "documents",
    "நன்மைகள்": "benefits",
    "விண்ணப்பம்": "application",
    "வருமானம்": "income",
    "வயது": "age",
    "தமிழ்நாடு": "Tamil Nadu",
    "மத்திய அரசு": "Central Government",
    "திட்டம்": "scheme",
    "புதுமைப் பெண்": "Pudhumai Penn",
    "தமிழ் புதல்வன்": "Tamil Pudhalvan",
    "முத்ரா": "Mudra PMMY",
    "கிசான்": "PM-KISAN",
    "ஆவாஸ்": "PMAY housing",
    "உஜ்வாலா": "PMUY Ujjwala",
    "வேலை": "employment",
    "உணவு": "food",
    "ரேஷன்": "ration",
}

EN_TO_TA_LABELS: Dict[str, str] = {
    "Central Government Scheme": "மத்திய அரசு திட்டம்",
    "State Government Scheme": "மாநில அரசு திட்டம்",
    "Eligibility": "தகுதி வரம்புகள்",
    "Financial Benefits": "நிதி நன்மைகள்",
    "Required Documents": "தேவையான ஆவணங்கள்",
    "Application Procedure": "விண்ணப்பிக்கும் முறை",
    "Official Source": "அதிகாரப்பூர்வ ஆதாரம்",
    "Last Verified": "கடைசியாக சரிபார்க்கப்பட்டது",
    "UNKNOWN": "தெரியவில்லை (அதிகாரப்பூர்வ தரவு இல்லை)",
}


def detect_language(text: str) -> str:
    if re.search(r"[\u0B80-\u0BFF]", text or ""):
        return "ta"
    return "en"


class BilingualTranslator:
    def __init__(
        self,
        backend: Optional[str] = None,
        remote_client: Optional[RemoteHFClient] = None,
    ):
        self.backend = backend or os.getenv("TRANSLATION_BACKEND", "dictionary_fallback")
        self.locker = SpanLocker()
        self.remote_client = remote_client or RemoteHFClient()
        cfg = load_settings().get("remote_gpu", {})
        self.translation_model = cfg.get("translation_model", "ai4bharat/indictrans2-en-indic-1B")
        self._cache: Dict[Tuple[str, str, str], str] = {}

    def translate_ta_to_en_for_retrieval(self, query: str) -> Tuple[str, Dict]:
        if detect_language(query) == "en":
            return query, {"translated": False, "backend": "none", "span_validation": {"is_consistent": True}}

        cache_key = ("ta", "en", query)
        if cache_key in self._cache:
            return self._cache[cache_key], {
                "translated": True,
                "cached": True,
                "backend": self.backend,
                "span_validation": {"is_consistent": True},
            }

        locked, mapping = self.locker.lock(query)
        used_backend = "dictionary_fallback"

        if self.backend == "indictrans2" or self.remote_client.is_available():
            remote_out = self._run_indictrans2_remote(locked, src="tam_Taml", tgt="eng_Latn")
            if remote_out:
                en_text = remote_out
                used_backend = f"remote_hf_gpu:{self.translation_model}"
            elif self.backend == "indictrans2" and not self.remote_client.fallback_to_cpu:
                raise RuntimeError("IndicTrans2 remote GPU unavailable and fallback_to_cpu=false.")
            else:
                en_text = self._glossary_ta_to_en(locked)
                used_backend = "cpu_fallback:dictionary_fallback"
        else:
            en_text = self._glossary_ta_to_en(locked)

        restored = self.locker.unlock(en_text, mapping)
        val = self.locker.validate_restored(restored, mapping)
        self._cache[cache_key] = restored
        return restored, {
            "translated": True,
            "cached": False,
            "backend": used_backend,
            "span_validation": val,
        }

    def translate_en_to_ta(self, text: str) -> Tuple[str, Dict]:
        cache_key = ("en", "ta", text)
        if cache_key in self._cache:
            return self._cache[cache_key], {
                "translated": True,
                "cached": True,
                "backend": self.backend,
                "span_validation": {"is_consistent": True},
            }

        locked, mapping = self.locker.lock(text)
        used_backend = "dictionary_fallback"

        if self.backend == "indictrans2" or self.remote_client.is_available():
            remote_out = self._run_indictrans2_remote(locked, src="eng_Latn", tgt="tam_Taml")
            if remote_out:
                ta_text = remote_out
                used_backend = f"remote_hf_gpu:{self.translation_model}"
            elif self.backend == "indictrans2" and not self.remote_client.fallback_to_cpu:
                raise RuntimeError("IndicTrans2 remote GPU unavailable and fallback_to_cpu=false.")
            else:
                ta_text = self._labels_en_to_ta(locked)
                used_backend = "cpu_fallback:dictionary_fallback"
        else:
            ta_text = self._labels_en_to_ta(locked)

        restored = self.locker.unlock(ta_text, mapping)
        val = self.locker.validate_restored(restored, mapping)
        self._cache[cache_key] = restored
        return restored, {
            "translated": True,
            "cached": False,
            "backend": used_backend,
            "span_validation": val,
        }

    def _glossary_ta_to_en(self, locked: str) -> str:
        en_parts = [en_w for ta_w, en_w in TAMIL_QUERY_GLOSSARY.items() if ta_w in locked]
        ascii_tokens = re.findall(r"[A-Za-z0-9₹._/-]+", locked)
        return " ".join(en_parts + ascii_tokens).strip() or locked

    def _labels_en_to_ta(self, locked: str) -> str:
        ta_text = locked
        for en_phrase, ta_phrase in EN_TO_TA_LABELS.items():
            ta_text = ta_text.replace(en_phrase, ta_phrase)
        return ta_text

    def _run_indictrans2_remote(self, text: str, src: str, tgt: str) -> Optional[str]:
        if not self.remote_client.is_available():
            return None
        resp = self.remote_client.post_json(
            self.translation_model,
            {"inputs": text, "parameters": {"src_lang": src, "tgt_lang": tgt}},
        )
        if isinstance(resp, list) and resp and isinstance(resp[0], dict):
            return resp[0].get("translation_text") or resp[0].get("generated_text")
        if isinstance(resp, dict):
            return resp.get("translation_text") or resp.get("generated_text")
        return None
