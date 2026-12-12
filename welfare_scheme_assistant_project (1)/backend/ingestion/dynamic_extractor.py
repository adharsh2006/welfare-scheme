import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from backend.ingestion.schema import SchemeRecord, UNKNOWN
from backend.utils.gemini_client import GeminiMultiKeyClient


EXTRACTION_SYSTEM_PROMPT = """You are a strict Indian Government Welfare Scheme structured extractor.
Extract ONLY facts explicitly present in the provided official webpage/PDF text.
If a field is NOT explicitly stated in the text, return "UNKNOWN" (or [] for lists).
NEVER invent eligibility conditions, monetary amounts, deadlines, or URLs.
Return valid JSON with keys:
scheme_name, scheme_short_name, alternative_names, scheme_category, classification ("Central" or "State"),
state_name, ministry_or_department, objectives, target_beneficiaries, financial_benefits, subsidy_details,
age_requirements, income_requirements, occupation_requirements, required_documents, application_procedure,
application_mode, application_url, scheme_status ("Active", "Discontinued", "Closed", or "UNKNOWN"),
evidence_passages (list of up to 4 verbatim supporting sentences from the text)."""


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "scheme").lower()).strip("-")
    return s[:48] or "scheme"


class DynamicSchemeExtractor:
    """
    Converts fetched official webpage/PDF content into a structured SchemeRecord
    while preserving UNKNOWN for missing fields and retaining verbatim evidence passages.
    """

    def __init__(self, gemini_client: Optional[GeminiMultiKeyClient] = None):
        self.gemini = gemini_client or GeminiMultiKeyClient()

    def _rule_based_extract(self, live_result: Dict[str, Any], query: str = "") -> Dict[str, Any]:
        text = live_result.get("text", "")
        title = live_result.get("title", "") or "Official Government Scheme"
        url = live_result.get("url", UNKNOWN)
        org = live_result.get("organization", UNKNOWN)
        passages = list(live_result.get("passages") or [])
        is_disc = bool(live_result.get("is_discontinued", False))

        # Infer classification & state
        t_low = f"{title} {text}".lower()
        classification = "Central"
        state_name = None
        if "tamil nadu" in t_low or ".tn.gov.in" in url.lower():
            classification = "State"
            state_name = "Tamil Nadu"

        # Extract benefit sentence if present
        benefit_sents = [
            p for p in passages
            if any(w in p.lower() for w in ["rs.", "₹", "subsidy", "grant", "scholarship", "assistance", "pension", "benefit", "lakh"])
        ]
        financial_benefits = " ".join(benefit_sents[:2]) if benefit_sents else UNKNOWN

        # Extract eligibility sentence if present
        elig_sents = [
            p for p in passages
            if any(w in p.lower() for w in ["eligib", "applicant", "beneficiar", "citizen", "student", "farmer", "fisherman", "fisher", "age", "income"])
        ]
        target_beneficiaries = " ".join(elig_sents[:2]) if elig_sents else UNKNOWN

        # Extract application sentence if present
        app_sents = [
            p for p in passages
            if any(w in p.lower() for w in ["apply", "portal", "registration", "otr", "csc", "online"])
        ]
        application_procedure = " ".join(app_sents[:2]) if app_sents else UNKNOWN

        # Infer category
        cat = UNKNOWN
        if any(w in t_low for w in ["scholarship", "student", "education"]):
            cat = "Education and scholarships"
        elif any(w in t_low for w in ["fisherman", "fisher", "farmer", "agriculture", "crop", "irrigation"]):
            cat = "Agriculture and farmers"
        elif any(w in t_low for w in ["pension", "senior citizen", "old age"]):
            cat = "Pension and social security"
        elif any(w in t_low for w in ["unemploy", "job", "skill", "employment"]):
            cat = "Employment and skill development"
        elif any(w in t_low for w in ["msme", "enterprise", "artisan", "vendor"]):
            cat = "Entrepreneurship and MSMEs"

        clean_title = re.sub(r"\s*\|.*$", "", title).strip() or title
        return {
            "scheme_name": clean_title[:140],
            "scheme_short_name": None,
            "alternative_names": [],
            "scheme_category": cat,
            "classification": classification,
            "state_name": state_name,
            "ministry_or_department": org or UNKNOWN,
            "objectives": passages[0] if passages else UNKNOWN,
            "target_beneficiaries": target_beneficiaries,
            "financial_benefits": financial_benefits,
            "subsidy_details": financial_benefits if "subsidy" in (financial_benefits or "").lower() else UNKNOWN,
            "age_requirements": UNKNOWN,
            "income_requirements": UNKNOWN,
            "occupation_requirements": UNKNOWN,
            "required_documents": [],
            "application_procedure": application_procedure,
            "application_mode": "Online" if "online" in t_low or "portal" in t_low else UNKNOWN,
            "application_url": url,
            "scheme_status": "Discontinued" if is_disc else "Active",
            "evidence_passages": passages[:4],
        }

    def extract(self, live_result: Dict[str, Any], query: str = "") -> Optional[Dict[str, Any]]:
        if not live_result or not live_result.get("success"):
            return None
        text = (live_result.get("text") or "").strip()
        if len(text) < 40:
            return None

        extracted: Optional[Dict[str, Any]] = None
        if self.gemini.is_available():
            prompt = (
                f"Query context: {query}\n"
                f"Official URL: {live_result.get('url')}\n"
                f"Title: {live_result.get('title')}\n\n"
                f"Official Text:\n{text[:5000]}"
            )
            extracted = self.gemini.generate_json(prompt=prompt, system_instruction=EXTRACTION_SYSTEM_PROMPT)

        if not isinstance(extracted, dict) or not extracted.get("scheme_name"):
            extracted = self._rule_based_extract(live_result, query=query)

        scheme_name = str(extracted.get("scheme_name") or live_result.get("title") or "").strip()
        if not scheme_name or scheme_name.upper() == UNKNOWN:
            return None

        classification = extracted.get("classification", "Central")
        if classification not in ("Central", "State"):
            classification = "Central"

        prefix = "tn" if (extracted.get("state_name") or "").lower() == "tamil nadu" else "live"
        scheme_id = f"{prefix}-{_slugify(scheme_name)}"

        # Respect explicit discontinued detection from either extractor or HTML detector
        status = str(extracted.get("scheme_status") or "Active")
        if live_result.get("is_discontinued"):
            status = "Discontinued"

        missing = []
        for fld in ["financial_benefits", "target_beneficiaries", "application_procedure", "ministry_or_department"]:
            val = extracted.get(fld, UNKNOWN)
            if not val or str(val).strip().upper() == UNKNOWN:
                missing.append(fld)

        evidence_passages = extracted.get("evidence_passages") or live_result.get("passages") or []
        if isinstance(evidence_passages, str):
            evidence_passages = [evidence_passages]

        pub_date = live_result.get("publication_date") or UNKNOWN
        ret_ts = live_result.get("retrieved_at") or datetime.now(timezone.utc).isoformat()

        record = SchemeRecord(
            scheme_id=scheme_id,
            scheme_name=scheme_name,
            scheme_short_name=extracted.get("scheme_short_name"),
            alternative_names=list(extracted.get("alternative_names") or []),
            scheme_category=str(extracted.get("scheme_category") or UNKNOWN),
            classification=classification,
            state_name=extracted.get("state_name"),
            ministry_or_department=str(extracted.get("ministry_or_department") or live_result.get("organization") or UNKNOWN),
            objectives=str(extracted.get("objectives") or UNKNOWN),
            target_beneficiaries=str(extracted.get("target_beneficiaries") or UNKNOWN),
            age_requirements=str(extracted.get("age_requirements") or UNKNOWN),
            income_requirements=str(extracted.get("income_requirements") or UNKNOWN),
            occupation_requirements=str(extracted.get("occupation_requirements") or UNKNOWN),
            financial_benefits=str(extracted.get("financial_benefits") or UNKNOWN),
            subsidy_details=str(extracted.get("subsidy_details") or UNKNOWN),
            required_documents=list(extracted.get("required_documents") or []),
            application_mode=str(extracted.get("application_mode") or UNKNOWN),
            application_procedure=str(extracted.get("application_procedure") or UNKNOWN),
            application_url=str(extracted.get("application_url") or live_result.get("url") or UNKNOWN),
            scheme_status=status,
            official_source_url=str(live_result.get("url") or UNKNOWN),
            publication_date=str(pub_date),
            retrieval_timestamp=ret_ts,
            last_verified_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            source_update_date=str(pub_date),
            data_confidence="medium" if missing else "high",
            missing_indicators=missing,
            is_verified_official=True,
            is_demo_record=False,
            raw_sections={
                "Overview": f"{scheme_name} ({classification}) by {extracted.get('ministry_or_department', UNKNOWN)}. {extracted.get('objectives', UNKNOWN)}",
                "Eligibility": f"Target Beneficiaries: {extracted.get('target_beneficiaries', UNKNOWN)}.",
                "Financial Benefits": str(extracted.get("financial_benefits") or UNKNOWN),
                "Application Procedure": str(extracted.get("application_procedure") or UNKNOWN),
            },
        )
        return {
            "record": record,
            "evidence_passages": evidence_passages[:4],
            "source_url": live_result.get("url"),
            "is_discontinued": status.lower() in ("discontinued", "closed", "inactive"),
        }
