import re
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


FOLLOWUP_PRONOUNS = {"it", "this", "that", "they", "them", "its", "scheme", "same", "more", "documents", "deadline", "apply"}


class ConversationStore:
    """
    Thread-safe multi-turn session store for conversation history and
    incremental user profile extraction across follow-up queries.
    """

    def __init__(self, max_turns: int = 20):
        self._lock = threading.Lock()
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self.max_turns = max_turns

    def get_session(self, session_id: str) -> Dict[str, Any]:
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = {
                    "session_id": session_id,
                    "history": [],
                    "profile_context": {},
                    "last_scheme_names": [],
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            return {
                "session_id": self._sessions[session_id]["session_id"],
                "history": list(self._sessions[session_id]["history"]),
                "profile_context": dict(self._sessions[session_id]["profile_context"]),
                "last_scheme_names": list(self._sessions[session_id]["last_scheme_names"]),
                "updated_at": self._sessions[session_id]["updated_at"],
            }

    def extract_profile_signals(self, text: str) -> Dict[str, Any]:
        q = (text or "").lower()
        signals: Dict[str, Any] = {}

        age_m = re.search(r"\b(?:i am|age|aged)\s+(\d{1,2})\s*(?:years?|yrs?)?\b", q)
        if age_m:
            age_val = int(age_m.group(1))
            if 1 <= age_val <= 110:
                signals["age"] = age_val

        if any(w in q for w in ["woman", "women", "female", "girl", "mother", "pregnant", "பெண்"]):
            signals["gender"] = "Female"
        elif any(w in q for w in ["man", "boy", "male", "ஆண்"]):
            signals["gender"] = "Male"

        if "tamil nadu" in q or "chennai" in q or "madurai" in q or "தமிழ்நாடு" in q:
            signals["state"] = "Tamil Nadu"

        if "rural" in q or "village" in q or "கிராம" in q:
            signals["is_rural"] = True
        elif "urban" in q or "city" in q or "town" in q:
            signals["is_rural"] = False

        if any(w in q for w in ["farmer", "farming", "agriculture", "விவசாயி"]):
            signals["occupation"] = "farmer"
        elif any(w in q for w in ["student", "college", "scholarship", "மாணவர்"]):
            signals["occupation"] = "student"
            signals["is_student"] = True
        elif any(w in q for w in ["vendor", "hawker", "street vendor"]):
            signals["occupation"] = "street vendor"
        elif any(w in q for w in ["artisan", "carpenter", "blacksmith", "weaver", "potter"]):
            signals["occupation"] = "artisan"

        inc_m = re.search(r"(?:income|earn|salary)[^\d]{0,15}(?:rs\.?|₹)?\s*([0-9,]+)\s*(lakh|lakhs)?", q)
        if inc_m:
            raw = int(inc_m.group(1).replace(",", ""))
            if inc_m.group(2):
                raw *= 100000
            signals["annual_income"] = raw

        return signals

    def append_turn(
        self,
        session_id: str,
        user_query: str,
        assistant_answer: str,
        scheme_names: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            sess = self._sessions.setdefault(
                session_id,
                {
                    "session_id": session_id,
                    "history": [],
                    "profile_context": {},
                    "last_scheme_names": [],
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            signals = self.extract_profile_signals(user_query)
            sess["profile_context"].update(signals)
            if scheme_names:
                sess["last_scheme_names"] = list(dict.fromkeys(scheme_names))[:5]
            sess["history"].append(
                {
                    "user": user_query,
                    "assistant": assistant_answer,
                    "scheme_names": scheme_names or [],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            if len(sess["history"]) > self.max_turns:
                sess["history"] = sess["history"][-self.max_turns :]
            sess["updated_at"] = datetime.now(timezone.utc).isoformat()
            return dict(sess)

    def build_contextual_query(self, session_id: Optional[str], current_query: str) -> Tuple[str, Dict[str, Any]]:
        if not session_id:
            return current_query, {"history": [], "profile_context": self.extract_profile_signals(current_query)}
        sess = self.get_session(session_id)
        merged_profile = dict(sess["profile_context"])
        merged_profile.update(self.extract_profile_signals(current_query))

        q_tokens = set(re.findall(r"[a-z]+", (current_query or "").lower()))
        is_followup = bool(sess["last_scheme_names"]) and (
            len(q_tokens) <= 7 or bool(q_tokens & FOLLOWUP_PRONOUNS)
        )
        expanded_query = current_query
        if is_followup and sess["last_scheme_names"]:
            expanded_query = f"{current_query} (context: {', '.join(sess['last_scheme_names'][:2])})"
        return expanded_query, {
            "history": sess["history"][-3:],
            "profile_context": merged_profile,
            "last_scheme_names": sess["last_scheme_names"],
        }

    def clear_session(self, session_id: str) -> bool:
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                return True
            return False
