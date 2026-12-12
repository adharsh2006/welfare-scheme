import re
from typing import Any, Dict, List, Set, Tuple


def _normalize_inr(num_str: str, unit: str) -> float:
    val = float(num_str.replace(",", ""))
    u = (unit or "").lower()
    if u in ("lakh", "lakhs", "lac", "lacs"):
        return val * 100_000.0
    if u in ("crore", "crores", "cr"):
        return val * 10_000_000.0
    return val


def extract_currency_values(text: str) -> Set[float]:
    pattern = re.compile(
        r"(?:₹|rs\.?|inr)\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|crore|crores|cr)?",
        re.IGNORECASE,
    )
    vals: Set[float] = set()
    for m in pattern.finditer(text or ""):
        vals.add(_normalize_inr(m.group(1), m.group(2) or ""))
    return vals


def extract_percentages(text: str) -> Set[float]:
    vals: Set[float] = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", text or ""):
        vals.add(float(m.group(1)))
    return vals


def extract_dates(text: str) -> Set[str]:
    dates: Set[str] = set()
    for p in [
        r"\b\d{1,2}\.\d{1,2}\.\d{4}\b",
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+\d{4})?\b",
        r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b",
    ]:
        for m in re.finditer(p, text or "", re.IGNORECASE):
            dates.add(m.group(0).lower())
    return dates


def extract_age_bounds(text: str) -> Set[Tuple[str, int]]:
    bounds: Set[Tuple[str, int]] = set()
    t = (text or "").lower()
    for m in re.finditer(r"\b(\d{1,2})\s*(?:to|-)\s*(\d{1,2})\s*(?:years|yrs)\b", t):
        bounds.add(("min", int(m.group(1))))
        bounds.add(("max", int(m.group(2))))
    for m in re.finditer(r"(?:minimum|at least|>=?)\s*(\d{1,2})\s*(?:years|yrs)", t):
        bounds.add(("min", int(m.group(1))))
    for m in re.finditer(r"(?:maximum|up to|under|below|<=?)\s*(\d{1,2})\s*(?:years|yrs)", t):
        bounds.add(("max", int(m.group(1))))
    return bounds


def extract_comparators(text: str) -> Set[str]:
    t = (text or "").lower()
    comps: Set[str] = set()
    if any(k in t for k in ["below", "less than", "up to", "not exceed", "under", "<="]):
        comps.add("UPPER_BOUND")
    if any(k in t for k in ["minimum", "at least", "above", "more than", ">="]):
        comps.add("LOWER_BOUND")
    return comps


def extract_negation_phrases(text: str) -> Set[str]:
    """Detect explicit exclusion/negation markers such as 'non-taxpayer', 'not an income tax payer', 'excluding'."""
    t = (text or "").lower()
    markers: Set[str] = set()
    patterns = [
        (r"\bnon[-\s]?tax[-\s]?payer|\bnot\s+(?:an?\s+)?(?:income\s+)?tax[-\s]*payer", "NON_TAXPAYER"),
        (r"\bcollateral[-\s]?free|\bwithout\s+collateral", "COLLATERAL_FREE"),
        (r"\bexclud(?:e|es|ing)\s+([a-z0-9\s-]{3,25})", "EXCLUSION"),
        (r"\b(?:only\s+for|exclusively\s+for)\s+women|\badult\s+women", "WOMEN_ONLY"),
        (r"\brural\s+only|\bonly\s+rural", "RURAL_ONLY"),
    ]
    for pat, label in patterns:
        if re.search(pat, t):
            markers.add(label)
    return markers


def check_compound_logical_consistency(claim_text: str, evidence_text: str) -> List[str]:
    """Check AND/OR condition weakening (e.g., evidence requires 'and', claim weakens to 'or') and negation flips."""
    issues: List[str] = []
    c_low = (claim_text or "").lower()
    e_low = (evidence_text or "").lower()

    c_norm = re.sub(r"\bor\s+(?:above|more|older|below|less|younger|equivalent)\b", "", c_low)
    e_norm = re.sub(r"\bor\s+(?:above|more|older|below|less|younger|equivalent)\b", "", e_low)
    if " and " in e_norm and " or " in c_norm and " and " not in c_norm and c_norm not in e_norm:
        c_toks = set(re.findall(r"[a-z]{4,}", c_norm))
        e_toks = set(re.findall(r"[a-z]{4,}", e_norm))
        if len(c_toks & e_toks) >= 3:
            issues.append("Compound condition mismatch: evidence uses conjunctive 'and' while claim uses 'or'")

    c_neg = extract_negation_phrases(claim_text)
    e_neg = extract_negation_phrases(evidence_text)
    if "NON_TAXPAYER" in e_neg and re.search(r"\bincome\s+tax[-\s]*payer", c_low) and "NON_TAXPAYER" not in c_neg:
        issues.append("Negation flip: evidence requires non-taxpayer status, claim implies taxpayer eligibility")

    return issues


def validate_claim_numerics(claim_text: str, evidence_text: str) -> Dict[str, Any]:
    """
    Deterministic check ensuring every Rupee value, percentage, date, age bound,
    comparator, and compound/negation condition in the claim is grounded in official evidence.
    """
    issues: List[str] = []

    c_inr = extract_currency_values(claim_text)
    e_inr = extract_currency_values(evidence_text)
    if c_inr:
        unmatched_inr = c_inr - e_inr
        if unmatched_inr:
            issues.append(
                f"Currency mismatch: claim has {sorted(unmatched_inr)}, evidence has {sorted(e_inr)}"
            )

    c_pct = extract_percentages(claim_text)
    e_pct = extract_percentages(evidence_text)
    if c_pct and (c_pct - e_pct):
        issues.append(
            f"Percentage mismatch: claim has {sorted(c_pct - e_pct)}, evidence has {sorted(e_pct)}"
        )

    c_dates = extract_dates(claim_text)
    e_dates = extract_dates(evidence_text)
    if c_dates and (c_dates - e_dates):
        issues.append(
            f"Date mismatch: claim has {sorted(c_dates - e_dates)}, evidence has {sorted(e_dates)}"
        )

    c_ages = extract_age_bounds(claim_text)
    e_ages = extract_age_bounds(evidence_text)
    if c_ages and (c_ages - e_ages):
        issues.append(
            f"Age bound mismatch: claim has {sorted(c_ages - e_ages)}, evidence has {sorted(e_ages)}"
        )

    c_comp = extract_comparators(claim_text)
    e_comp = extract_comparators(evidence_text)
    if "UPPER_BOUND" in c_comp and "LOWER_BOUND" in e_comp and "UPPER_BOUND" not in e_comp:
        issues.append("Comparator direction mismatch: claim says upper bound, evidence says lower bound")
    if "LOWER_BOUND" in c_comp and "UPPER_BOUND" in e_comp and "LOWER_BOUND" not in e_comp:
        issues.append("Comparator direction mismatch: claim says lower bound, evidence says upper bound")

    issues.extend(check_compound_logical_consistency(claim_text, evidence_text))

    return {
        "passed": len(issues) == 0,
        "issues": issues,
        "checked_currency": list(c_inr),
        "checked_percentages": list(c_pct),
        "checked_dates": list(c_dates),
    }
