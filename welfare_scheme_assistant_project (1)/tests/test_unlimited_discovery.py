from pathlib import Path
import pytest

from backend.chunking.chunker import StructureAwareChunker
from backend.generation.langgraph_workflow import WelfareRAGWorkflow
from backend.ingestion.dynamic_expander import DynamicKBExpander
from backend.ingestion.dynamic_extractor import DynamicSchemeExtractor
from backend.ingestion.knowledge_base import SchemeKnowledgeBase
from backend.ingestion.seed_official_schemes import build_verified_official_schemes
from backend.nlu.query_understanding import understand_query
from backend.retrieval.hybrid_retriever import HybridRetriever
from backend.retrieval.live_official_retriever import LiveOfficialSourceRetriever
from backend.utils.gemini_client import GeminiMultiKeyClient


def _build_isolated_workflow(tmp_path: Path, live_retriever=None):
    kb = SchemeKnowledgeBase(db_path=tmp_path / "schemes.json")
    kb.upsert_records(build_verified_official_schemes())
    retriever = HybridRetriever(index_dir=tmp_path / "indexes")
    chunks = StructureAwareChunker().chunk_all(kb.list_schemes())
    retriever.build_and_persist(chunks)
    wf = WelfareRAGWorkflow(
        kb=kb,
        retriever=retriever,
        live_retriever=live_retriever or LiveOfficialSourceRetriever(),
    )
    return wf, kb, retriever


def test_01_live_integration_actual_official_gov_in_retrieval():
    """
    Genuine live integration test against an accessible official .gov.in portal
    (National Scholarship Portal - scholarships.gov.in) proving real HTTP retrieval,
    robots.txt check, metadata extraction, and DynamicSchemeExtractor parsing.
    """
    live = LiveOfficialSourceRetriever(respect_robots=True, timeout_seconds=10.0)
    res = live.fetch_official_url("https://scholarships.gov.in/")
    assert res["success"] is True
    assert "scholarships.gov.in" in res["url"]
    assert len(res["text"]) >= 200
    assert len(res["passages"]) >= 1

    extractor = DynamicSchemeExtractor(gemini_client=GeminiMultiKeyClient(api_keys=[]))
    ext = extractor.extract(res, query="national scholarship portal student")
    assert ext is not None
    rec = ext["record"]
    assert rec.official_source_url.startswith("https://scholarships.gov.in")
    assert rec.is_verified_official is True
    assert rec.scheme_status == "Active"


def test_02_to_06_absent_scheme_extract_verify_cite_and_expand_kb(tmp_path, monkeypatch):
    """
    Tests 1-6: Query about a scheme absent from the 24-scheme KB (fisherman boat subsidy),
    live official retrieval, extraction, claim verification, official link in answer,
    and dynamic KB expansion making it searchable in subsequent local queries.
    """
    wf, kb, retriever = _build_isolated_workflow(tmp_path)

    def fake_search(query: str, max_results: int = 3):
        return {
            "query": query,
            "search_provider": "official_gov_portal",
            "used_live_source": True,
            "live_results": [
                {
                    "success": True,
                    "url": "https://dof.gov.in/pmmsy",
                    "title": "Pradhan Mantri Matsya Sampada Yojana (PMMSY)",
                    "organization": "Department of Fisheries, Ministry of Fisheries, Animal Husbandry and Dairying",
                    "publication_date": "2026-01-15",
                    "content_type": "html",
                    "text": (
                        "Pradhan Mantri Matsya Sampada Yojana (PMMSY) is a Central Government scheme "
                        "implemented by the Department of Fisheries. It provides financial assistance and "
                        "40% to 60% subsidy for fishermen for deep-sea fishing vessels, boat replacement, "
                        "and aquaculture infrastructure. Eligible beneficiaries include active fishermen, "
                        "fish farmers, and fisheries cooperatives. Citizens can apply through state fisheries "
                        "departments and the official portal https://dof.gov.in/pmmsy."
                    ),
                    "passages": [
                        "Pradhan Mantri Matsya Sampada Yojana (PMMSY) provides 40% to 60% subsidy for fishermen for fishing boats and vessels.",
                        "Eligible beneficiaries include active fishermen, fish farmers, and fisheries cooperatives.",
                    ],
                    "is_discontinued": False,
                    "retrieved_at": "2026-12-12T08:00:00Z",
                }
            ],
            "errors": [],
        }

    monkeypatch.setattr(wf.live_retriever, "search_official_sources", fake_search)

    res = wf.run(
        query="I am a fisherman. Can I get a boat subsidy?",
        target_language="en",
        enable_live_retrieval=True,
    )
    assert res["live_retrieval_info"]["used_live_source"] is True
    assert any(s["source_origin"] == "live_official_discovered" for s in res["sources"])
    assert "dof.gov.in" in res["final_answer"]
    assert res["verification_result"]["decision"] in ("ACCEPT", "REPAIR")

    # Test 6: Newly discovered scheme is now persisted & searchable locally WITHOUT live retrieval
    assert len(kb.list_schemes()) == 25
    local_hits = retriever.retrieve("fisherman boat subsidy PMMSY")
    assert any("matsya" in h["chunk"].scheme_name.lower() or "pmmsy" in h["chunk"].scheme_id for h in local_hits)


def test_07_inaccessible_source_causes_safe_abstention(tmp_path, monkeypatch):
    wf, _, _ = _build_isolated_workflow(tmp_path)

    monkeypatch.setattr(
        wf.live_retriever,
        "search_official_sources",
        lambda query, max_results=3: {
            "query": query,
            "live_results": [],
            "errors": [{"url": "https://example.gov.in/unavailable", "error": "HTTP 404"}],
            "used_live_source": False,
            "search_provider": "official_gov_portal",
        },
    )

    res = wf.run(
        query="What is the ₹99,000 SpaceX Mars Citizen Grant 2026?",
        target_language="en",
        enable_live_retrieval=True,
    )
    assert res["verification_result"]["decision"] == "ABSTAIN"
    assert "myscheme.gov.in" in res["final_answer"]


def test_08_tanglish_discovers_scheme_outside_original_kb(tmp_path, monkeypatch):
    wf, _, _ = _build_isolated_workflow(tmp_path)
    nlu = understand_query("Meenavarukku padagu maniyam kidaikkuma?")
    assert nlu.beneficiary_category == "FISHERMAN"
    assert "BOAT_SUBSIDY" in nlu.user_objectives

    monkeypatch.setattr(
        wf.live_retriever,
        "search_official_sources",
        lambda query, max_results=3: {
            "query": query,
            "used_live_source": True,
            "search_provider": "official_gov_portal",
            "live_results": [
                {
                    "success": True,
                    "url": "https://fisheries.tn.gov.in/boat-subsidy",
                    "title": "Tamil Nadu Fisherfolk Boat Modernization Subsidy",
                    "organization": "Department of Fisheries, Government of Tamil Nadu",
                    "text": (
                        "Government of Tamil Nadu Fisheries Department provides 50% boat subsidy "
                        "to registered marine fishermen for FRP boats and outboard motors."
                    ),
                    "passages": [
                        "Government of Tamil Nadu Fisheries Department provides 50% boat subsidy to registered marine fishermen."
                    ],
                    "is_discontinued": False,
                    "retrieved_at": "2026-12-12T08:00:00Z",
                }
            ],
            "errors": [],
        },
    )
    res = wf.run(
        query="Meenavarukku padagu maniyam kidaikkuma?",
        target_language="ta",
        enable_live_retrieval=True,
    )
    assert any("fisheries.tn.gov.in" in s["official_source_url"] for s in res["sources"])
    assert res["tamil_answer"] is not None


def test_09_multi_intent_combines_local_kb_and_live_sources(tmp_path, monkeypatch):
    wf, _, _ = _build_isolated_workflow(tmp_path)
    monkeypatch.setattr(
        wf.live_retriever,
        "search_official_sources",
        lambda query, max_results=3: {
            "query": query,
            "used_live_source": True,
            "search_provider": "official_gov_portal",
            "live_results": [
                {
                    "success": True,
                    "url": "https://dof.gov.in/pmmsy",
                    "title": "Pradhan Mantri Matsya Sampada Yojana (PMMSY)",
                    "organization": "Department of Fisheries",
                    "text": (
                        "Pradhan Mantri Matsya Sampada Yojana provides subsidy for fishing boats "
                        "and aquaculture equipment for fishermen across India."
                    ),
                    "passages": [
                        "Pradhan Mantri Matsya Sampada Yojana provides subsidy for fishing boats and aquaculture equipment."
                    ],
                    "is_discontinued": False,
                    "retrieved_at": "2026-12-12T08:00:00Z",
                }
            ],
            "errors": [],
        },
    )

    res = wf.run(
        query="I am a fisherman and also need ₹6,000 farmer annual support and a boat subsidy.",
        target_language="en",
        enable_live_retrieval=True,
    )
    origins = {s["source_origin"] for s in res["sources"]}
    assert "knowledge_base" in origins
    assert "live_official_discovered" in origins


def test_10_discontinued_scheme_not_presented_as_active(tmp_path, monkeypatch):
    wf, kb, _ = _build_isolated_workflow(tmp_path)
    before_count = len(kb.list_schemes())

    monkeypatch.setattr(
        wf.live_retriever,
        "search_official_sources",
        lambda query, max_results=3: {
            "query": query,
            "used_live_source": True,
            "search_provider": "official_gov_portal",
            "live_results": [
                {
                    "success": True,
                    "url": "https://www.india.gov.in/old-welfare-grant-2019",
                    "title": "Old Citizen Grant 2019",
                    "organization": "Government of India",
                    "text": "The Old Citizen Grant 2019 scheme has been discontinued and is no longer active.",
                    "passages": ["The Old Citizen Grant 2019 scheme has been discontinued and is no longer active."],
                    "is_discontinued": True,
                    "retrieved_at": "2026-12-12T08:00:00Z",
                }
            ],
            "errors": [],
        },
    )

    res = wf.run(
        query="Tell me about the Old Citizen Grant 2019",
        target_language="en",
        enable_live_retrieval=True,
    )
    assert res["verification_result"]["decision"] == "ABSTAIN"
    assert "discontinued" in res["final_answer"].lower()
    # Must NOT permanently add discontinued scheme to KB
    assert len(kb.list_schemes()) == before_count


def test_gemini_multikey_rotation_unit(monkeypatch):
    client = GeminiMultiKeyClient(api_keys=["k1", "k2"])
    assert client.is_available() is True
    calls = []

    class FakeResp:
        def __init__(self, code, payload):
            self.status_code = code
            self._payload = payload
            self.text = str(payload)

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, timeout=20.0):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def post(self, url, headers=None, json=None):
            calls.append(headers["x-goog-api-key"])
            if headers["x-goog-api-key"] == "k1":
                return FakeResp(429, {"error": "quota"})
            return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": "OK"}]}}]})

    monkeypatch.setattr("backend.utils.gemini_client.httpx.Client", FakeClient)
    out = client.generate_content("Hello")
    assert out is not None and out["text"] == "OK"
    assert calls == ["k1", "k2"]
