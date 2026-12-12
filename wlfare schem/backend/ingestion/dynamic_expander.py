from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from backend.chunking.chunker import StructureAwareChunker, save_chunks_jsonl
from backend.ingestion.coverage_report import build_detailed_coverage_report
from backend.ingestion.knowledge_base import SchemeKnowledgeBase
from backend.ingestion.schema import SchemeRecord, UNKNOWN
from backend.retrieval.hybrid_retriever import HybridRetriever


class DynamicKBExpander:
    """
    Validates dynamically discovered SchemeRecords from official .gov.in/.nic.in sources,
    persists verified active records to SchemeKnowledgeBase, generates chunks, and
    updates BM25 + FAISS indexes and coverage reports.
    """

    def __init__(
        self,
        kb: Optional[SchemeKnowledgeBase] = None,
        retriever: Optional[HybridRetriever] = None,
        chunker: Optional[StructureAwareChunker] = None,
    ):
        self.kb = kb or SchemeKnowledgeBase()
        self.retriever = retriever or HybridRetriever()
        self.chunker = chunker or StructureAwareChunker()

    @staticmethod
    def _is_official_url(url: str) -> bool:
        try:
            host = urlparse(url).netloc.lower().split(":")[0]
            return host.endswith(".gov.in") or host.endswith(".nic.in") or host == "mudra.org.in"
        except Exception:
            return False

    def validate_and_expand(
        self,
        record: SchemeRecord,
        evidence_passages: Optional[List[str]] = None,
        persist: bool = True,
    ) -> Dict[str, Any]:
        # 1. Verify official source URL
        if not self._is_official_url(record.official_source_url):
            return {
                "status": "rejected_unverified_source",
                "persisted": False,
                "usable_temporarily": False,
                "reason": "Source URL is not a verified official government domain.",
            }

        # 2. Do not permanently index discontinued/closed schemes as active KB entries
        if record.scheme_status.lower() in ("discontinued", "closed", "inactive"):
            return {
                "status": "temporary_only_discontinued",
                "persisted": False,
                "usable_temporarily": True,
                "reason": "Discontinued or closed schemes are flagged and not added as active schemes.",
            }

        # 3. Require at least minimal substantive evidence
        is_generic_home = record.scheme_name.lower().strip() in ("home", "national portal of india", "home | national portal of india")
        has_substance = (not is_generic_home) and (
            (record.financial_benefits != UNKNOWN and len(record.financial_benefits) > 10)
            or (record.target_beneficiaries != UNKNOWN and len(record.target_beneficiaries) > 10)
        )
        if not has_substance:
            return {
                "status": "rejected_insufficient_evidence",
                "persisted": False,
                "usable_temporarily": False,
                "reason": "Extracted record lacked substantive official evidence.",
            }

        # 4. Check existing KB
        existing = self.kb.get_scheme(record.scheme_id)
        if existing is not None:
            return {
                "status": "already_exists",
                "persisted": False,
                "usable_temporarily": True,
                "scheme_id": existing.scheme_id,
            }

        if not persist:
            return {
                "status": "validated_temporary",
                "persisted": False,
                "usable_temporarily": True,
                "scheme_id": record.scheme_id,
            }

        # 5. Persist, chunk, rebuild BM25 + FAISS indexes, and refresh coverage report
        upsert_res = self.kb.upsert_records([record])
        all_records = self.kb.list_schemes()
        chunks = self.chunker.chunk_all(all_records)
        save_chunks_jsonl(chunks)
        self.retriever.build_and_persist(chunks)
        cov = build_detailed_coverage_report(self.kb)

        return {
            "status": "indexed_new",
            "persisted": True,
            "usable_temporarily": True,
            "scheme_id": record.scheme_id,
            "upsert": upsert_res,
            "total_schemes": cov["total_schemes"],
            "total_chunks": len(chunks),
        }
