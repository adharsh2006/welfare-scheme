from typing import Any, Dict, List

from backend.ingestion.knowledge_base import SchemeKnowledgeBase
from backend.ingestion.schema import UNKNOWN
from backend.ingestion.source_registry import OfficialSourceRegistry


def build_detailed_coverage_report(kb: SchemeKnowledgeBase) -> Dict[str, Any]:
    base = kb.coverage_report()
    registry = OfficialSourceRegistry()
    records = kb.list_schemes()

    beneficiary_counts: Dict[str, int] = {}
    incomplete_records: List[str] = []
    for rec in records:
        blob = f"{rec.target_beneficiaries} {rec.occupation_requirements} {rec.scheme_category}".lower()
        for group, kws in [
            ("Farmers", ["farmer", "agri", "crop", "irrigation"]),
            ("Students", ["student", "scholar", "college", "education"]),
            ("Women", ["women", "woman", "girl", "maternity"]),
            ("Senior Citizens", ["60 years", "pension", "old age", "senior"]),
            ("MSME / Entrepreneurs", ["msme", "vendor", "artisan", "micro"]),
            ("Rural Households", ["rural", "mgnrega", "gram"]),
            ("Persons with Disabilities", ["disab", "pwd", "differently abled"]),
        ]:
            if any(k in blob for k in kws):
                beneficiary_counts[group] = beneficiary_counts.get(group, 0) + 1
        if rec.income_requirements == UNKNOWN or rec.age_requirements == UNKNOWN:
            incomplete_records.append(rec.scheme_id)

    logs = kb.logs[-10:]
    failed_sources = [l for l in kb.logs if l.get("status") == "failed"]

    base["beneficiary_coverage"] = beneficiary_counts
    base["official_sources_registered"] = len(registry.list_registered_sources())
    base["incomplete_record_count"] = len(incomplete_records)
    base["failed_source_events"] = len(failed_sources)
    base["recent_logs"] = logs[::-1]
    return base
