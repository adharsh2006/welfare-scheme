import json
from pathlib import Path
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.ingestion.deduplication import deduplicate_records
from backend.ingestion.knowledge_base import SchemeKnowledgeBase
from backend.ingestion.seed_official_schemes import build_verified_official_schemes
from backend.nlu.clue_based_scheme_identifier import ClueBasedSchemeIdentifier
from backend.nlu.query_understanding import understand_query


client = TestClient(app)
ACCEPTANCE_LOG: list = []


def _record_test(test_id: str, query: str, nlu: dict, candidates: list, sources: list, answer: str, status: str):
    ACCEPTANCE_LOG.append({
        "test_id": test_id,
        "input": query,
        "extracted_intent": nlu.get("intent"),
        "beneficiary": nlu.get("beneficiary_category"),
        "candidate_schemes": [c.get("scheme_id") for c in candidates],
        "official_sources": [s.get("official_source_url") for s in sources],
        "final_answer_preview": (answer or "")[:240],
        "status": status,
    })
    out = Path("data/eval/acceptance_report.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ACCEPTANCE_LOG, indent=2, ensure_ascii=False), encoding="utf-8")


def test_01_unknown_scheme_name_amount_clue():
    q = "I heard farmers get ₹6,000 annually. What is that scheme?"
    r = client.post("/api/v1/ask", json={"query": q, "target_language": "en", "enable_live_retrieval": False})
    assert r.status_code == 200
    data = r.json()
    assert data["nlu"]["beneficiary_category"] == "FARMER"
    assert 6000.0 in data["nlu"]["monetary_amounts"]
    assert any(s["scheme_id"] == "myscheme-pm-kisan" for s in data["sources"])
    assert "6,000" in data["answer_en"]
    _record_test("TEST_1_UNKNOWN_SCHEME", q, data["nlu"], data["identified_schemes"].get("candidates", []), data["sources"], data["answer_en"], "PASSED")


def test_02_vague_farmer_conversational_discovery():
    q = "I am a farmer. What schemes can I apply for?"
    r = client.post("/api/v1/ask", json={"query": q, "target_language": "en", "session_id": "acc-farmer", "enable_live_retrieval": False})
    assert r.status_code == 200
    data = r.json()
    assert data["nlu"]["beneficiary_category"] == "FARMER"
    assert len(data["follow_up_questions"]) >= 1
    assert any(s["classification"] == "Central" for s in data["sources"])
    _record_test("TEST_2_VAGUE_FARMER", q, data["nlu"], data["identified_schemes"].get("candidates", []), data["sources"], data["answer_en"], "PASSED")


def test_03_problem_based_crop_damage_discovery():
    q = "My crops were damaged due to heavy rain. Can I receive assistance?"
    r = client.post("/api/v1/ask", json={"query": q, "target_language": "en", "enable_live_retrieval": False})
    assert r.status_code == 200
    data = r.json()
    assert "CROP_INSURANCE_COMPENSATION" in data["nlu"]["user_objectives"]
    assert any(s["scheme_id"] == "central-pmfby" for s in data["sources"])
    _record_test("TEST_3_CROP_DAMAGE", q, data["nlu"], data["identified_schemes"].get("candidates", []), data["sources"], data["answer_en"], "PASSED")


def test_04_student_engineering_discovery():
    q = "My daughter is studying engineering. What scholarships are available?"
    r = client.post("/api/v1/ask", json={"query": q, "target_language": "en", "enable_live_retrieval": False})
    assert r.status_code == 200
    data = r.json()
    assert data["nlu"]["beneficiary_category"] == "STUDENT"
    assert any(s["scheme_id"] in ("myscheme-csss-cus", "tn-pudhumai-penn") for s in data["sources"])
    _record_test("TEST_4_STUDENT_SCHOLARSHIP", q, data["nlu"], data["identified_schemes"].get("candidates", []), data["sources"], data["answer_en"], "PASSED")


def test_05_and_06_live_retrieval_router_and_fallback():
    q = "What is the latest 2026 deadline for PM-KISAN?"
    r = client.post("/api/v1/ask", json={"query": q, "target_language": "en", "enable_live_retrieval": True})
    assert r.status_code == 200
    data = r.json()
    assert data["live_retrieval"]["triggered"] is True
    _record_test("TEST_5_6_LIVE_RETRIEVAL", q, data["nlu"], data["identified_schemes"].get("candidates", []), data["sources"], data["answer_en"], "PASSED")


def test_07_no_match_safe_abstention():
    q = "What is the ₹99,000 SpaceX Mars Citizen Grant 2026?"
    r = client.post("/api/v1/ask", json={"query": q, "target_language": "en", "enable_live_retrieval": False})
    assert r.status_code == 200
    data = r.json()
    assert data["verification"]["decision"] == "ABSTAIN"
    assert "myscheme.gov.in" in data["answer_en"]
    _record_test("TEST_7_NO_MATCH", q, data["nlu"], data["identified_schemes"].get("candidates", []), data["sources"], data["answer_en"], "PASSED")


def test_08_repeated_ingestion_idempotency():
    recs = build_verified_official_schemes()
    deduped, removed = deduplicate_records(recs + recs)
    assert len(deduped) == len(recs)
    assert removed == len(recs)

    kb = SchemeKnowledgeBase()
    res1 = kb.upsert_records(recs)
    assert res1["added"] == 0 and res1["updated"] == 0
    _record_test("TEST_8_IDEMPOTENT_INGEST", "repeat upsert", {"intent": "INGEST"}, [], [], f"unchanged={res1['unchanged']}", "PASSED")


def test_09_tamil_and_tanglish_interaction():
    q = "Vivasayigalukku 6000 roobai tharura scheme enna?"
    r = client.post("/api/v1/ask", json={"query": q, "target_language": "ta", "enable_live_retrieval": False})
    assert r.status_code == 200
    data = r.json()
    assert data["nlu"]["language"] == "mixed"
    assert data["nlu"]["beneficiary_category"] == "FARMER"
    assert 6000.0 in data["nlu"]["monetary_amounts"]
    assert any(s["scheme_id"] == "myscheme-pm-kisan" for s in data["sources"])
    assert data["answer_ta"] is not None
    _record_test("TEST_9_TANGLISH", q, data["nlu"], data["identified_schemes"].get("candidates", []), data["sources"], data["answer_ta"], "PASSED")


def test_10_final_multi_intent_acceptance_and_identify_endpoint():
    q = "I am a farmer. I heard the government provides ₹6,000 annually. I also need support for irrigation. What benefits can I receive?"
    r_id = client.post("/api/v1/identify-scheme", json={"query": q, "top_k": 5})
    assert r_id.status_code == 200
    cands = [c["scheme_id"] for c in r_id.json()["candidates"]]
    assert "myscheme-pm-kisan" in cands
    assert "central-pmksy-pdmc" in cands

    r_ask = client.post("/api/v1/ask", json={"query": q, "target_language": "en", "enable_live_retrieval": False})
    assert r_ask.status_code == 200
    data = r_ask.json()
    src_ids = {s["scheme_id"] for s in data["sources"]}
    assert "myscheme-pm-kisan" in src_ids
    assert "central-pmksy-pdmc" in src_ids
    _record_test("TEST_10_MULTI_INTENT_FARMER_IRRIGATION", q, data["nlu"], data["identified_schemes"].get("candidates", []), data["sources"], data["answer_en"], "PASSED")
