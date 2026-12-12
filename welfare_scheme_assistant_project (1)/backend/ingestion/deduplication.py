import hashlib
from typing import Dict, List, Tuple

from backend.ingestion.schema import SchemeRecord


def compute_record_signature(rec: SchemeRecord) -> str:
    payload = "|".join([
        rec.scheme_name.strip().lower(),
        rec.classification,
        rec.state_name or "",
        rec.financial_benefits.strip(),
        rec.official_source_url.strip(),
    ])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def deduplicate_records(records: List[SchemeRecord]) -> Tuple[List[SchemeRecord], int]:
    """Deduplicate scheme records idempotently by scheme_id and content signature."""
    seen_ids: Dict[str, SchemeRecord] = {}
    seen_sigs: set = set()
    duplicates_removed = 0

    for rec in records:
        sig = compute_record_signature(rec)
        if rec.scheme_id in seen_ids or sig in seen_sigs:
            duplicates_removed += 1
            continue
        seen_ids[rec.scheme_id] = rec
        seen_sigs.add(sig)

    return list(seen_ids.values()), duplicates_removed
