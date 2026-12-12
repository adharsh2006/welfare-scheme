import re
from typing import Any, Dict, List, Optional, Tuple

from backend.ingestion.knowledge_base import SchemeKnowledgeBase
from backend.ingestion.schema import SchemeRecord
from backend.nlu.query_understanding import QueryUnderstanding, understand_query


def _extract_record_amounts(rec: SchemeRecord) -> List[float]:
    blob = f"{rec.financial_benefits} {rec.subsidy_details}"
    pat = re.compile(
        r"(?:₹|rs\.?|inr)\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|crore|crores|cr)?",
        re.IGNORECASE,
    )
    vals: List[float] = []
    for m in pat.finditer(blob):
        v = float(m.group(1).replace(",", ""))
        u = (m.group(2) or "").lower()
        if u in ("lakh", "lakhs", "lac", "lacs"):
            v *= 100_000.0
        elif u in ("crore", "crores", "cr"):
            v *= 10_000_000.0
        vals.append(v)
    return vals


class ClueBasedSchemeIdentifier:
    """
    Identifies candidate government schemes from natural-language clues:
    monetary amounts, payment frequency, beneficiary group, purpose,
    eligibility criteria, partial/alternative names, and state.
    """

    def __init__(self, kb: Optional[SchemeKnowledgeBase] = None):
        self.kb = kb or SchemeKnowledgeBase()

    def identify(
        self,
        query: str,
        nlu: Optional[QueryUnderstanding] = None,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        nlu = nlu or understand_query(query)
        records = self.kb.list_schemes()
        candidates: List[Dict[str, Any]] = []

        q_low = nlu.expanded_search_query.lower()
        q_tokens = set(re.findall(r"[a-z]{3,}", q_low))

        for rec in records:
            score = 0.0
            matched_clues: List[str] = []
            rec_blob = " ".join([
                rec.scheme_name,
                rec.scheme_short_name or "",
                " ".join(rec.alternative_names),
                rec.scheme_category,
                rec.objectives,
                rec.target_beneficiaries,
                rec.occupation_requirements,
                rec.financial_benefits,
                rec.subsidy_details,
            ]).lower()

            # 1. Partial or alternative name match
            if nlu.partial_scheme_name != "UNKNOWN":
                p_low = nlu.partial_scheme_name.lower()
                if p_low in rec_blob or p_low in rec.scheme_id.lower():
                    score += 3.5
                    matched_clues.append(f"Name/alias match: {nlu.partial_scheme_name}")

            # 2. Monetary amount match (never blindly select on number alone!)
            rec_amounts = _extract_record_amounts(rec)
            for amt in nlu.monetary_amounts:
                if any(abs(ra - amt) <= max(1.0, 0.01 * amt) for ra in rec_amounts):
                    score += 2.2
                    matched_clues.append(f"Monetary amount match: ₹{int(amt):,}")

            # 3. Payment frequency match
            if nlu.payment_frequency != "UNKNOWN":
                if nlu.payment_frequency == "ANNUAL" and any(w in rec_blob for w in ["per year", "per annum", "annually"]):
                    score += 1.0
                    matched_clues.append("Annual frequency match")
                elif nlu.payment_frequency == "MONTHLY" and any(w in rec_blob for w in ["per month", "monthly"]):
                    score += 1.0
                    matched_clues.append("Monthly frequency match")
                elif nlu.payment_frequency == "INSTALMENT" and "installment" in rec_blob or "instalment" in rec_blob:
                    score += 1.0
                    matched_clues.append("Instalment structure match")

            # 4. Beneficiary category match
            ben = nlu.beneficiary_category
            if ben == "FARMER" and any(w in rec_blob for w in ["farmer", "agri", "crop", "irrigation", "kisan"]):
                score += 2.0
                matched_clues.append("Farmer beneficiary match")
            elif ben == "STUDENT" and any(w in rec_blob for w in ["student", "scholar", "higher education", "college"]):
                score += 2.0
                matched_clues.append("Student beneficiary match")
            elif ben == "WOMEN" and any(w in rec_blob for w in ["women", "woman", "girl", "maternity"]):
                score += 2.0
                matched_clues.append("Women beneficiary match")
            elif ben == "SENIOR_CITIZEN" and any(w in rec_blob for w in ["60 years", "old age", "pension"]):
                score += 2.0
                matched_clues.append("Senior citizen match")
            elif ben == "ENTREPRENEUR_MSME" and any(w in rec_blob for w in ["mudra", "micro", "vendor", "artisan", "enterprise"]):
                score += 2.0
                matched_clues.append("Entrepreneur / MSME match")
            elif ben == "PERSONS_WITH_DISABILITY" and any(w in rec_blob for w in ["disab", "pwd", "differently abled"]):
                score += 1.8
                matched_clues.append("Disability support match")

            # 5. Multi-objective / problem keyword overlap
            rec_tokens = set(re.findall(r"[a-z]{3,}", rec_blob))
            overlap = q_tokens & rec_tokens
            if overlap:
                score += min(2.0, 0.28 * len(overlap))

            # 6. State alignment
            if nlu.state != "UNKNOWN" and rec.classification == "State":
                if rec.state_name and rec.state_name.lower() == nlu.state.lower():
                    score += 0.8
                    matched_clues.append(f"State match: {rec.state_name}")
                else:
                    score -= 1.5

            only_amount_clue = all(c.startswith("Monetary amount match") for c in matched_clues)
            if score >= 1.5 and matched_clues and not (only_amount_clue and len(overlap) == 0):
                candidates.append({
                    "scheme_id": rec.scheme_id,
                    "scheme_name": rec.scheme_name,
                    "classification": rec.classification,
                    "state_name": rec.state_name,
                    "scheme_category": rec.scheme_category,
                    "financial_benefits": rec.financial_benefits,
                    "official_source_url": rec.official_source_url,
                    "last_verified_date": rec.last_verified_date,
                    "confidence_score": round(score, 2),
                    "matched_clues": matched_clues,
                })

        candidates.sort(key=lambda c: (-c["confidence_score"], 0 if c["classification"] == "Central" else 1, c["scheme_name"]))
        top_candidates = candidates[:top_k]

        # Disambiguation check
        is_ambiguous = False
        clarification_question = None
        if len(top_candidates) >= 2:
            gap = top_candidates[0]["confidence_score"] - top_candidates[1]["confidence_score"]
            if gap < 1.2:
                is_ambiguous = True
                names = " or ".join(c["scheme_name"] for c in top_candidates[:3])
                clarification_question = (
                    f"Multiple official schemes match your description ({names}). "
                    "Could you share which state you live in or your specific goal so I can narrow this down?"
                )

        return {
            "nlu": nlu.model_dump(),
            "candidates": top_candidates,
            "is_ambiguous": is_ambiguous,
            "clarification_question": clarification_question,
        }
