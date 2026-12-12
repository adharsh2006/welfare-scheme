import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


TANGLISH_NORMALIZATION: Dict[str, str] = {
    "vivasayi": "farmer",
    "vivasayigal": "farmers",
    "vivasayigalukku": "for farmers",
    "vivasayam": "agriculture farming",
    "roobai": "rupees",
    "roopa": "rupees",
    "rupay": "rupees",
    "kudukura": "provides",
    "kodukkum": "provides",
    "tharanga": "provides",
    "tharura": "provides",
    "venum": "need",
    "irukka": "available",
    "kidaikkuma": "available",
    "udhavithogai": "financial assistance scholarship",
    "udavi": "assistance",
    "magalir": "women",
    "pengal": "women",
    "maanavar": "student",
    "maanavigal": "girl students",
    "padippu": "education",
    "veedu": "housing",
    "oyvoodhiyam": "pension",
    "mudhiyor": "senior citizen",
    "maruthuvam": "medical healthcare",
    "kaappidu": "insurance",
    "velai": "employment",
    "meenavar": "fisherman",
    "meenavargal": "fishermen",
    "padagu": "boat",
    "maniyam": "subsidy",
    "velai illa": "unemployed",
    "payir": "crop",
    "aana": "if",
    "enna": "what",
    "eppadi": "how",
    "ku": "for",
}

TAMIL_SCRIPT_MAP: Dict[str, str] = {
    "விவசாயி": "farmer",
    "விவசாயிகளுக்கு": "for farmers",
    "விவசாய": "agriculture",
    "மாணவர்": "student",
    "மாணவிகளுக்கு": "for girl students",
    "கல்வி": "education",
    "உதவித்தொகை": "scholarship financial assistance",
    "மருத்துவம்": "healthcare",
    "காப்பீடு": "insurance",
    "வீடு": "housing",
    "கடன்": "loan",
    "ஓய்வூதியம்": "pension",
    "பெண்கள்": "women",
    "மகளிர்": "women",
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
    "கலைஞர்": "Kalaignar",
    "முத்ரா": "Mudra PMMY",
    "கிசான்": "PM-KISAN",
    "ஆவாஸ்": "PMAY housing",
    "உஜ்வாலா": "PMUY Ujjwala",
    "வேலை": "employment",
    "உணவு": "food",
    "ரேஷன்": "ration",
    "பயிர்": "crop",
    "பாசனம்": "irrigation",
    "மீனவர்": "fisherman",
    "படகு": "boat",
    "மானியம்": "subsidy",
    "வேலைவாய்ப்பு": "employment",
    "வேலையில்லா": "unemployed",
}

CONTROLLED_EXPANSIONS: Dict[str, List[str]] = {
    "crop damage": ["crop insurance", "crop loss compensation", "PMFBY", "natural calamity"],
    "heavy rain": ["crop insurance", "localised calamities", "PMFBY", "inundation"],
    "drip irrigation": ["micro irrigation", "sprinkler irrigation", "PMKSY", "Per Drop More Crop"],
    "irrigation": ["PMKSY", "micro irrigation", "drip irrigation", "sprinkler"],
    "tractor": ["farm machinery", "agricultural equipment", "agriculture subsidy"],
    "dairy": ["livestock", "animal husbandry", "Mudra loan", "micro enterprise"],
    "college fees": ["scholarship", "higher education", "CSSS", "Pudhumai Penn", "Tamil Pudhalvan"],
    "engineering": ["scholarship", "higher education", "PM-USP CSSS", "Pudhumai Penn", "Tamil Pudhalvan"],
    "medical": ["health insurance", "hospitalization", "CMCHIS"],
    "house": ["housing", "PMAY", "PMAY-U", "PMAY-G"],
    "old age": ["senior citizen", "pension", "IGNOAPS", "APY"],
    "unemployed": ["employment", "MGNREGA", "skill development", "Mudra", "PMMY"],
    "small business": ["MSME", "Mudra", "PMMY", "PM SVANidhi", "PM Vishwakarma"],
    "boat": ["fisherman", "fisheries", "boat subsidy", "PMMSY", "Matsya Sampada"],
    "fisherman": ["fisheries", "boat subsidy", "PMMSY", "Matsya Sampada", "aquaculture"],
}


class QueryUnderstanding(BaseModel):
    original_query: str
    normalized_query: str
    expanded_search_query: str
    expansion_terms: List[str] = Field(default_factory=list)
    intent: str = "GENERAL_SCHEME_QUERY"
    beneficiary_category: str = "UNKNOWN"
    occupation: str = "UNKNOWN"
    user_objectives: List[str] = Field(default_factory=list)
    benefit_type: str = "UNKNOWN"
    monetary_amounts: List[float] = Field(default_factory=list)
    currency: str = "INR"
    payment_frequency: str = "UNKNOWN"
    instalment_count: Optional[int] = None
    subsidy_percentage: Optional[float] = None
    age_mentioned: Optional[int] = None
    income_limit_mentioned: Optional[float] = None
    state: str = "UNKNOWN"
    district: str = "UNKNOWN"
    farming_or_occupation_type: str = "UNKNOWN"
    scheme_category: str = "UNKNOWN"
    eligibility_clues: List[str] = Field(default_factory=list)
    partial_scheme_name: str = "UNKNOWN"
    alternative_names: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    language: str = "en"
    is_ambiguous: bool = False
    needs_live_retrieval: bool = False
    required_next_action: str = "IDENTIFY_POSSIBLE_SCHEMES"


def _detect_lang_mode(text: str) -> str:
    has_ta = bool(re.search(r"[\u0B80-\u0BFF]", text or ""))
    has_en = bool(re.search(r"[A-Za-z]{2,}", text or ""))
    q_low = (text or "").lower()
    has_tanglish = any(re.search(rf"\b{re.escape(k)}\b", q_low) for k in TANGLISH_NORMALIZATION)
    if has_ta and has_en:
        return "mixed"
    if has_ta:
        return "ta"
    if has_tanglish:
        return "mixed"
    return "en"


def _normalize_multilingual(text: str) -> str:
    out = text or ""
    for ta_term, en_term in TAMIL_SCRIPT_MAP.items():
        if ta_term in out:
            out = out.replace(ta_term, f" {en_term} ")
    tokens = re.split(r"(\s+)", out)
    norm_tokens = []
    for tok in tokens:
        clean = re.sub(r"[^a-z]", "", tok.lower())
        if clean in TANGLISH_NORMALIZATION:
            norm_tokens.append(TANGLISH_NORMALIZATION[clean])
        else:
            norm_tokens.append(tok)
    return re.sub(r"\s+", " ", "".join(norm_tokens)).strip()


def _extract_amounts(text: str) -> List[float]:
    amounts: List[float] = []
    # Explicit currency prefix OR numeric amount near scheme/rupee context
    pat1 = re.compile(
        r"(?:₹|rs\.?|inr)\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|crore|crores|cr|k)?",
        re.IGNORECASE,
    )
    for m in pat1.finditer(text):
        val = float(m.group(1).replace(",", ""))
        u = (m.group(2) or "").lower()
        if u in ("lakh", "lakhs", "lac", "lacs"):
            val *= 100_000.0
        elif u in ("crore", "crores", "cr"):
            val *= 10_000_000.0
        elif u == "k":
            val *= 1000.0
        if val not in amounts:
            amounts.append(val)

    pat2 = re.compile(
        r"\b(\d+(?:,\d+)*)\s*(?:rupees|rs|inr|per\s+month|per\s+year|monthly|annually)\b",
        re.IGNORECASE,
    )
    for m in pat2.finditer(text):
        val = float(m.group(1).replace(",", ""))
        if val not in amounts:
            amounts.append(val)
    return amounts


def understand_query(query: str) -> QueryUnderstanding:
    lang = _detect_lang_mode(query)
    norm = _normalize_multilingual(query)
    q_low = norm.lower()

    amounts = _extract_amounts(norm)

    # Frequency
    freq = "UNKNOWN"
    if any(w in q_low for w in ["annual", "annually", "per year", "every year", "yearly", "per annum"]):
        freq = "ANNUAL"
    elif any(w in q_low for w in ["monthly", "per month", "every month", "month"]):
        freq = "MONTHLY"
    elif any(w in q_low for w in ["quarterly", "every 4 months", "instalment", "installment"]):
        freq = "INSTALMENT"

    inst_m = re.search(r"\b(three|3|two|2|four|4)\s+instal+ments?\b", q_low)
    instalments = None
    if inst_m:
        w = inst_m.group(1)
        instalments = {"two": 2, "2": 2, "three": 3, "3": 3, "four": 4, "4": 4}.get(w)

    pct_m = re.search(r"(\d+(?:\.\d+)?)\s*%", q_low)
    subsidy_pct = float(pct_m.group(1)) if pct_m else None

    age_m = re.search(r"\b(?:age|aged|i am|father is|mother is)\s*(\d{1,2})\b", q_low)
    age_val = int(age_m.group(1)) if age_m and 1 <= int(age_m.group(1)) <= 110 else None

    inc_val = None
    inc_m = re.search(r"(?:income|earn|salary)[^\d]{0,18}(\d+(?:,\d+)*)\s*(lakh|lakhs)?", q_low)
    if inc_m:
        inc_val = float(inc_m.group(1).replace(",", ""))
        if inc_m.group(2):
            inc_val *= 100_000.0

    # Beneficiary & occupation
    beneficiary = "UNKNOWN"
    occupation = "UNKNOWN"
    if any(w in q_low for w in ["farmer", "farmers", "crop", "paddy", "irrigation", "tractor", "landholding", "acres"]):
        beneficiary = "FARMER"
        occupation = "AGRICULTURE"
    elif any(w in q_low for w in ["student", "scholarship", "college", "engineering", "daughter is studying"]):
        beneficiary = "STUDENT"
        occupation = "STUDENT"
    elif any(w in q_low for w in ["women", "woman", "girl", "mother", "pregnant", "magalir"]):
        beneficiary = "WOMEN"
    elif any(w in q_low for w in ["old age", "old people", "senior citizen", "60 years", "65", "pension"]):
        beneficiary = "SENIOR_CITIZEN"
    elif any(w in q_low for w in ["disabled", "disability", "disabilities", "handicapped"]):
        beneficiary = "PERSONS_WITH_DISABILITY"
    elif any(w in q_low for w in ["street vendor", "hawker", "artisan", "small business", "entrepreneur", "msme", "dairy"]):
        beneficiary = "ENTREPRENEUR_MSME"
        occupation = "SELF_EMPLOYED"
    elif any(w in q_low for w in ["fisherman", "fishermen", "fisher", "fisheries", "boat", "aquaculture", "matsya"]):
        beneficiary = "FISHERMAN"
        occupation = "FISHERIES"
    elif any(w in q_low for w in ["unemployed", "job", "employment", "manual work"]):
        beneficiary = "WORKER_UNEMPLOYED"

    # Objectives & benefit type (supports multi-intent!)
    objectives: List[str] = []
    if amounts or any(w in q_low for w in ["financial", "money", "assistance", "grant", "cash", "support"]):
        objectives.append("FINANCIAL_ASSISTANCE")
    if any(w in q_low for w in ["irrigation", "drip", "sprinkler", "water"]):
        objectives.append("IRRIGATION_SUPPORT")
    if any(w in q_low for w in ["crop damage", "crop loss", "heavy rain", "insurance", "compensation"]):
        objectives.append("CROP_INSURANCE_COMPENSATION")
    if any(w in q_low for w in ["scholarship", "college fees", "tuition"]):
        objectives.append("EDUCATION_SCHOLARSHIP")
    if any(w in q_low for w in ["house", "housing", "construct"]):
        objectives.append("HOUSING_ASSISTANCE")
    if any(w in q_low for w in ["medical", "treatment", "hospital", "health"]):
        objectives.append("HEALTHCARE_INSURANCE")
    if any(w in q_low for w in ["boat", "fisheries", "fisherman", "aquaculture"]):
        objectives.append("BOAT_SUBSIDY")
    if any(w in q_low for w in ["loan", "credit", "tractor", "business", "dairy"]):
        objectives.append("CREDIT_OR_SUBSIDY")
    if any(w in q_low for w in ["apply", "procedure", "how do i", "how to", "documents"]):
        objectives.append("APPLICATION_GUIDANCE")

    benefit_type = objectives[0] if objectives else "GENERAL_WELFARE"

    # Intent
    if "how to apply" in q_low or "how do i apply" in q_low:
        intent = "SCHEME_IDENTIFICATION_AND_APPLICATION" if amounts or beneficiary != "UNKNOWN" else "APPLICATION_PROCEDURE"
    elif amounts or "which scheme" in q_low or "what is that scheme" in q_low or "don't know the scheme" in q_low:
        intent = "CLUE_BASED_SCHEME_IDENTIFICATION"
    elif any(w in q_low for w in ["what schemes can i apply", "i am a ", "eligible", "benefits are available"]):
        intent = "PERSONALIZED_ELIGIBILITY_DISCOVERY"
    else:
        intent = "SCHEME_INFORMATION_QUERY"

    # State & rural/urban clues
    state = "Tamil Nadu" if any(w in q_low for w in ["tamil nadu", "tamilnadu", "chennai", "madurai", "pudhumai", "kalaignar"]) else "UNKNOWN"
    elig_clues: List[str] = []
    if "rural" in q_low or "village" in q_low:
        elig_clues.append("Rural")
    if "urban" in q_low or "city" in q_low:
        elig_clues.append("Urban")
    if age_val is not None:
        elig_clues.append(f"Age {age_val}")
    if inc_val is not None:
        elig_clues.append(f"Income <= {int(inc_val)}")
    if "two acres" in q_low or "2 acres" in q_low:
        elig_clues.append("2 acres landholding")

    # Partial scheme name detection
    partial = "UNKNOWN"
    for alias in ["pm-kisan", "pm kisan", "pmfby", "pmksy", "pmmvy", "pmmy", "mudra", "apy", "pmsby", "pmuy", "pmay", "mgnrega", "nfsa", "cmchis", "pudhumai penn", "tamil pudhalvan", "ignoaps", "kmut", "kalaignar"]:
        if alias in q_low:
            partial = alias.upper()
            break

    # Controlled query expansion
    expansion_terms: List[str] = []
    for phrase, exp_list in CONTROLLED_EXPANSIONS.items():
        if phrase in q_low:
            for term in exp_list:
                if term.lower() not in q_low and term not in expansion_terms:
                    expansion_terms.append(term)
    expanded_q = f"{norm} {' '.join(expansion_terms[:6])}".strip()

    # Missing info & ambiguity
    missing: List[str] = []
    if state == "UNKNOWN" and beneficiary in ("FARMER", "STUDENT", "WOMEN", "SENIOR_CITIZEN"):
        missing.append("State")
    if age_val is None and beneficiary in ("SENIOR_CITIZEN", "STUDENT"):
        missing.append("Age")
    if inc_val is None and intent == "PERSONALIZED_ELIGIBILITY_DISCOVERY":
        missing.append("Annual family income")

    is_ambiguous = partial == "UNKNOWN" and (len(q_low.split()) <= 6 or (bool(amounts) and beneficiary == "UNKNOWN"))
    needs_live = any(w in q_low for w in ["latest", "2026", "2025", "deadline", "last date", "new scheme", "updated", "tractor", "dairy"])

    return QueryUnderstanding(
        original_query=query,
        normalized_query=norm,
        expanded_search_query=expanded_q,
        expansion_terms=expansion_terms,
        intent=intent,
        beneficiary_category=beneficiary,
        occupation=occupation,
        user_objectives=objectives,
        benefit_type=benefit_type,
        monetary_amounts=amounts,
        payment_frequency=freq,
        instalment_count=instalments,
        subsidy_percentage=subsidy_pct,
        age_mentioned=age_val,
        income_limit_mentioned=inc_val,
        state=state,
        farming_or_occupation_type="Paddy" if "paddy" in q_low else ("Dairy" if "dairy" in q_low else "UNKNOWN"),
        scheme_category="Agriculture and farmers" if beneficiary == "FARMER" else "UNKNOWN",
        eligibility_clues=elig_clues,
        partial_scheme_name=partial,
        missing_information=missing,
        language=lang,
        is_ambiguous=is_ambiguous,
        needs_live_retrieval=needs_live,
        required_next_action="CLARIFY_OR_DISCOVER" if intent == "PERSONALIZED_ELIGIBILITY_DISCOVERY" else "IDENTIFY_POSSIBLE_SCHEMES",
    )
