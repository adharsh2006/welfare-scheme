import os
import shutil
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, List, Optional
from fastapi import APIRouter, Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.chunking.chunker import StructureAwareChunker, save_chunks_jsonl
from backend.config.settings import load_settings, resolve_path
from backend.discovery.discovery_engine import DiscoveryEngine, UserProfile
from backend.generation.langgraph_workflow import WelfareRAGWorkflow
from backend.ingestion.coverage_report import build_detailed_coverage_report
from backend.ingestion.knowledge_base import SchemeKnowledgeBase
from backend.nlu.clue_based_scheme_identifier import ClueBasedSchemeIdentifier
from backend.ingestion.seed_official_schemes import build_verified_official_schemes
from backend.retrieval.hybrid_retriever import HybridRetriever
from backend.retrieval.live_official_retriever import LiveOfficialSourceRetriever
from backend.speech.speech_engine import SpeechEngine


app = FastAPI(
    title="Hallucination-Aware Bilingual Welfare Scheme Assistant API",
    version="2.0.0",
    description="Central-first Indian Government Welfare Scheme Discovery & Claim-Verified Bilingual RAG API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

cfg = load_settings()
kb = SchemeKnowledgeBase()
retriever = HybridRetriever()
retriever.ensure_loaded()
live_retriever = LiveOfficialSourceRetriever()
workflow = WelfareRAGWorkflow(kb=kb, retriever=retriever, live_retriever=live_retriever)
discovery_engine = DiscoveryEngine(kb=kb)
speech_engine = SpeechEngine()

# In-memory sliding-window rate limiter
_RATE_WINDOW: Dict[str, Deque[float]] = defaultdict(deque)
_RATE_LIMIT_PER_MIN = int(cfg.get("security", {}).get("rate_limit_requests_per_minute", 120))


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path in ("/health", "/api/v1/health"):
        return await call_next(request)
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    q = _RATE_WINDOW[client_ip]
    while q and now - q[0] > 60.0:
        q.popleft()
    if len(q) >= _RATE_LIMIT_PER_MIN:
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Please wait before sending more requests."},
        )
    q.append(now)
    return await call_next(request)


def verify_admin_key(x_admin_key: Optional[str] = Header(default=None)):
    expected = os.getenv(cfg.get("security", {}).get("admin_api_key_env", "ADMIN_API_KEY"), "").strip()
    if expected and x_admin_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Key.")


class AskRequest(BaseModel):
    query: str
    target_language: Optional[str] = "en"  # "en" or "ta"
    classification_filter: Optional[str] = None  # "Central", "State", or None
    session_id: Optional[str] = None
    enable_live_retrieval: bool = True


class IdentifySchemeRequest(BaseModel):
    query: str
    top_k: int = 5


class RetrieveRequest(BaseModel):
    query: str
    classification_filter: Optional[str] = None
    top_n: int = 5


class LiveRetrieveRequest(BaseModel):
    query: str
    candidate_urls: List[str] = []
    max_results: int = 3


class ClearConversationRequest(BaseModel):
    session_id: str


class AdminIngestRequest(BaseModel):
    mode: str = "seed"  # "seed" or "reindex"
    state_filter: Optional[str] = None
    category_filter: Optional[str] = None


class TTSRequest(BaseModel):
    text: str
    language: str = "ta"


# ---------------- Core Handler Functions ----------------

def _health_payload():
    remote_cfg = cfg.get("remote_gpu", {})
    hf_token_set = bool(os.getenv(remote_cfg.get("hf_api_token_env", "HF_API_TOKEN"), "").strip())
    admin_key_set = bool(os.getenv(cfg.get("security", {}).get("admin_api_key_env", "ADMIN_API_KEY"), "").strip())
    return {
        "status": "ok",
        "version": cfg["project"]["version"],
        "index_loaded": retriever.ensure_loaded(),
        "total_schemes": len(kb.records),
        "total_chunks": len(retriever.chunks),
        "remote_gpu_enabled": bool(remote_cfg.get("use_remote_gpu_inference", False) and hf_token_set),
        "live_retrieval_enabled": bool(cfg.get("live_retrieval", {}).get("enabled", True)),
        "admin_auth_enabled": admin_key_set,
    }


def _stats_payload():
    cov = kb.coverage_report()
    cov["total_indexed_chunks"] = len(retriever.chunks)
    cov["speech"] = speech_engine.status()
    cov["remote_gpu"] = {
        "enabled": _health_payload()["remote_gpu_enabled"],
        "embedder_backend": cfg["retrieval"]["embedder_backend"],
        "reranker_backend": cfg["retrieval"]["reranker_backend"],
        "nli_backend": cfg["verification"]["nli_backend"],
    }
    return cov


def _ask_payload(req: AskRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    state = workflow.run(
        query=req.query.strip(),
        target_language=req.target_language,
        classification_filter=req.classification_filter,
        session_id=req.session_id,
        enable_live_retrieval=req.enable_live_retrieval,
    )
    ver = state.get("verification_result", {})
    return {
        "query": req.query,
        "session_id": req.session_id,
        "detected_language": state.get("detected_language"),
        "target_language": state.get("target_language"),
        "answer_en": state.get("final_answer"),
        "answer_ta": state.get("tamil_answer"),
        "verification": {
            "decision": ver.get("decision"),
            "early_exit_triggered": ver.get("early_exit_triggered"),
            "citation_support_rate": ver.get("citation_support_rate"),
            "verification_latency_ms": ver.get("verification_latency_ms"),
            "claims": ver.get("claims", []),
            "csc_referral_url": ver.get("csc_referral_url"),
            "myscheme_portal_url": ver.get("myscheme_portal_url"),
        },
        "live_retrieval": state.get("live_retrieval_info", {}),
        "conflict_resolution": state.get("conflict_resolution", {}),
        "nlu": state.get("nlu_result", {}),
        "identified_schemes": state.get("identified_schemes", {}),
        "follow_up_questions": state.get("follow_up_questions", []),
        "span_validation": state.get("span_validation"),
        "sources": state.get("sources", []),
        "total_latency_ms": state.get("total_latency_ms"),
    }


def _discover_payload(profile: UserProfile, include_ineligible: bool = False):
    results = discovery_engine.discover(profile, include_ineligible=include_ineligible)
    return {
        "profile": profile.model_dump(),
        "central_count": len(results["central_schemes"]),
        "state_count": len(results["state_schemes"]),
        "central_schemes": [r.model_dump() for r in results["central_schemes"]],
        "state_schemes": [r.model_dump() for r in results["state_schemes"]],
    }


def _list_schemes_payload(
    classification: Optional[str] = None,
    state_name: Optional[str] = None,
    category: Optional[str] = None,
    ministry: Optional[str] = None,
    search: Optional[str] = None,
):
    items = kb.list_schemes(
        classification=classification,
        state_name=state_name,
        category=category,
        ministry=ministry,
    )
    if search:
        q = search.lower()
        items = [
            r
            for r in items
            if q in r.scheme_name.lower()
            or q in r.scheme_category.lower()
            or q in r.target_beneficiaries.lower()
            or q in (r.scheme_short_name or "").lower()
            or any(q in alt.lower() for alt in r.alternative_names)
        ]
    return {
        "count": len(items),
        "schemes": [r.to_display_dict() for r in items],
    }


def _reindex_kb():
    kb.load()
    records = kb.list_schemes()
    chunker = StructureAwareChunker(
        max_chunk_chars=cfg["chunking"]["max_chunk_chars"],
        overlap_chars=cfg["chunking"]["overlap_chars"],
        preserve_fields=cfg["chunking"]["preserve_fields"],
    )
    chunks = chunker.chunk_all(records)
    save_chunks_jsonl(chunks)
    retriever.build_and_persist(chunks)
    kb.add_log("reindex", "success", f"Rebuilt FAISS & BM25 for {len(chunks)} chunks across {len(records)} schemes.")
    return {"status": "reindexed", "schemes": len(records), "chunks": len(chunks)}


async def _handle_pdf_upload(
    file: UploadFile,
    scheme_name: str,
    classification: str,
    state_name: Optional[str],
    ministry: str,
    category: str,
    source_url: str,
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    uploads_dir = resolve_path(cfg["paths"]["uploads_dir"])
    uploads_dir.mkdir(parents=True, exist_ok=True)
    dest = uploads_dir / Path(file.filename).name
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        rec, upsert_res = kb.ingest_uploaded_pdf(
            pdf_path=dest,
            scheme_name=scheme_name,
            classification=classification,
            state_name=state_name,
            ministry=ministry,
            category=category,
            source_url=source_url,
        )
        _reindex_kb()
        return {
            "status": "ingested",
            "scheme_id": rec.scheme_id,
            "upsert": upsert_res,
        }
    except Exception as e:
        kb.add_log("pdf_upload", "failed", f"{file.filename}: {e}")
        raise HTTPException(status_code=422, detail=str(e))


# ---------------- Legacy Root Routes (Backward Compatible) ----------------

@app.get("/health")
def health():
    return _health_payload()


@app.get("/stats")
def get_stats():
    return _stats_payload()


@app.post("/ask")
def ask_scheme_question(req: AskRequest):
    return _ask_payload(req)


@app.post("/discover")
def discover_schemes(profile: UserProfile, include_ineligible: bool = False):
    return _discover_payload(profile, include_ineligible=include_ineligible)


@app.get("/schemes")
def list_schemes(
    classification: Optional[str] = None,
    state_name: Optional[str] = None,
    category: Optional[str] = None,
    ministry: Optional[str] = None,
    search: Optional[str] = None,
):
    return _list_schemes_payload(classification, state_name, category, ministry, search)


@app.get("/schemes/{scheme_id}")
def get_scheme_detail(scheme_id: str):
    rec = kb.get_scheme(scheme_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Scheme '{scheme_id}' not found.")
    return rec.to_display_dict()


@app.post("/admin/upload-pdf")
async def upload_scheme_pdf(
    file: UploadFile = File(...),
    scheme_name: str = Form(...),
    classification: str = Form("Central"),
    state_name: Optional[str] = Form(None),
    ministry: str = Form("UNKNOWN"),
    category: str = Form("UNKNOWN"),
    source_url: str = Form("UNKNOWN"),
):
    return await _handle_pdf_upload(file, scheme_name, classification, state_name, ministry, category, source_url)


@app.post("/admin/reindex")
def reindex_knowledge_base():
    return _reindex_kb()


@app.get("/admin/logs")
def get_admin_logs():
    return {"logs": kb.logs[::-1]}


@app.post("/speech/stt")
async def speech_to_text(file: UploadFile = File(...), language: Optional[str] = Form(None)):
    uploads_dir = resolve_path(cfg["paths"]["uploads_dir"])
    uploads_dir.mkdir(parents=True, exist_ok=True)
    dest = uploads_dir / Path(file.filename or "audio.wav").name
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return speech_engine.transcribe_audio(dest, language=language)


@app.post("/speech/tts")
def text_to_speech(req: TTSRequest):
    return speech_engine.synthesize_speech(req.text, language=req.language)


# ---------------- Versioned /api/v1 Router ----------------

v1 = APIRouter(prefix="/api/v1", tags=["v1"])


@v1.get("/health")
def v1_health():
    return _health_payload()


@v1.get("/stats")
def v1_stats():
    return _stats_payload()


@v1.post("/ask")
def v1_ask(req: AskRequest):
    return _ask_payload(req)


@v1.post("/discover")
def v1_discover(profile: UserProfile, include_ineligible: bool = False):
    return _discover_payload(profile, include_ineligible=include_ineligible)


@v1.get("/schemes")
def v1_list_schemes(
    classification: Optional[str] = None,
    state_name: Optional[str] = None,
    category: Optional[str] = None,
    ministry: Optional[str] = None,
    search: Optional[str] = None,
):
    return _list_schemes_payload(classification, state_name, category, ministry, search)


@v1.get("/schemes/{scheme_id}")
def v1_get_scheme_detail(scheme_id: str):
    return get_scheme_detail(scheme_id)


@v1.post("/identify-scheme")
def v1_identify_scheme(req: IdentifySchemeRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    identifier = ClueBasedSchemeIdentifier(kb=kb)
    return identifier.identify(req.query.strip(), top_k=req.top_k)


@v1.post("/retrieve")
def v1_retrieve(req: RetrieveRequest):
    hits = retriever.retrieve(req.query, classification_filter=req.classification_filter)[: req.top_n]
    return {
        "query": req.query,
        "count": len(hits),
        "results": [
            {
                "chunk_id": h["chunk"].chunk_id,
                "scheme_id": h["chunk"].scheme_id,
                "scheme_name": h["chunk"].scheme_name,
                "classification": h["chunk"].classification,
                "section": h["chunk"].section,
                "text": h["chunk"].text,
                "official_source_url": h["chunk"].official_source_url,
                "rerank_score": h.get("rerank_score", 0.0),
                "rrf_score": h.get("rrf_score", 0.0),
            }
            for h in hits
        ],
    }


@v1.post("/retrieve/live")
def v1_retrieve_live(req: LiveRetrieveRequest):
    return live_retriever.retrieve_for_query(
        req.query, candidate_urls=req.candidate_urls, max_results=req.max_results
    )


@v1.post("/conversation/clear")
def v1_clear_conversation(req: ClearConversationRequest):
    cleared = workflow.conversation_store.clear_session(req.session_id)
    return {"session_id": req.session_id, "cleared": cleared}


@v1.post("/upload", dependencies=[Depends(verify_admin_key)])
async def v1_upload(
    file: UploadFile = File(...),
    scheme_name: str = Form(...),
    classification: str = Form("Central"),
    state_name: Optional[str] = Form(None),
    ministry: str = Form("UNKNOWN"),
    category: str = Form("UNKNOWN"),
    source_url: str = Form("UNKNOWN"),
):
    return await _handle_pdf_upload(file, scheme_name, classification, state_name, ministry, category, source_url)


@v1.post("/admin/upload-pdf", dependencies=[Depends(verify_admin_key)])
async def v1_admin_upload_pdf(
    file: UploadFile = File(...),
    scheme_name: str = Form(...),
    classification: str = Form("Central"),
    state_name: Optional[str] = Form(None),
    ministry: str = Form("UNKNOWN"),
    category: str = Form("UNKNOWN"),
    source_url: str = Form("UNKNOWN"),
):
    return await _handle_pdf_upload(file, scheme_name, classification, state_name, ministry, category, source_url)


@v1.post("/admin/ingest", dependencies=[Depends(verify_admin_key)])
def v1_admin_ingest(req: AdminIngestRequest):
    if req.mode == "seed":
        recs = build_verified_official_schemes()
        if req.state_filter:
            s_low = req.state_filter.lower()
            recs = [
                r for r in recs
                if (s_low == "central" and r.classification == "Central")
                or (r.state_name and r.state_name.lower() == s_low)
            ]
        if req.category_filter:
            c_low = req.category_filter.lower()
            recs = [r for r in recs if c_low in r.scheme_category.lower()]
        stats = kb.upsert_records(recs)
        reindex_res = _reindex_kb()
        return {"status": "ingested", "upsert": stats, "reindex": reindex_res}
    return _reindex_kb()


@v1.post("/admin/reindex", dependencies=[Depends(verify_admin_key)])
def v1_admin_reindex():
    return _reindex_kb()


@v1.get("/admin/coverage", dependencies=[Depends(verify_admin_key)])
def v1_admin_coverage():
    return build_detailed_coverage_report(kb)


@v1.get("/admin/logs", dependencies=[Depends(verify_admin_key)])
def v1_admin_logs():
    return {"logs": kb.logs[::-1]}


@v1.post("/speech/transcribe")
async def v1_speech_transcribe(file: UploadFile = File(...), language: Optional[str] = Form(None)):
    return await speech_to_text(file, language)


@v1.post("/speech/synthesize")
def v1_speech_synthesize(req: TTSRequest):
    return text_to_speech(req)



@v1.post("/discover-live")
def v1_discover_live(req: IdentifySchemeRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    live_res = workflow.live_retriever.search_official_sources(req.query.strip(), max_results=req.top_k)
    discovered = []
    for lr in live_res.get("live_results", []):
        ext = workflow.dynamic_extractor.extract(lr, query=req.query.strip())
        if not ext:
            continue
        rec = ext["record"]
        exp = workflow.dynamic_expander.validate_and_expand(
            rec,
            evidence_passages=ext.get("evidence_passages"),
            persist=not ext.get("is_discontinued", False),
        )
        discovered.append({
            "scheme_id": rec.scheme_id,
            "scheme_name": rec.scheme_name,
            "classification": rec.classification,
            "ministry_or_department": rec.ministry_or_department,
            "financial_benefits": rec.financial_benefits,
            "target_beneficiaries": rec.target_beneficiaries,
            "application_procedure": rec.application_procedure,
            "official_source_url": rec.official_source_url,
            "last_verified_date": rec.last_verified_date,
            "scheme_status": rec.scheme_status,
            "evidence_passages": ext.get("evidence_passages", []),
            "expansion_result": exp,
            "source_origin": "live_official_discovered",
        })
    return {
        "query": req.query.strip(),
        "search_provider": live_res.get("search_provider"),
        "used_live_source": live_res.get("used_live_source", False),
        "discovered_count": len(discovered),
        "discovered_schemes": discovered,
        "errors": live_res.get("errors", []),
    }


@v1.get("/sources/coverage")
def v1_sources_coverage():
    return build_detailed_coverage_report(kb)


app.include_router(v1)
