# Project Status — Hallucination-Aware Bilingual Welfare Scheme Assistant (v2.2.0)

**Last Verified**: 2026-12-12  
**Test Suite**: `python3 -m pytest -v` — **31 passed, 0 failed** (`tests/test_end_to_end.py`: 15/15, `tests/test_acceptance_suite.py`: 9/9, `tests/test_unlimited_discovery.py`: 7/7 including live `.gov.in` integration)  
**Seed Knowledge Base**: **24 verified official schemes** (**19 Central**, **5 Tamil Nadu**), **120 indexed chunks**, **14/14 categories** — dynamically expandable via live official discovery.

## Implemented, Integrated & Tested Architecture
- **Unlimited Dynamic Scheme Discovery (`backend/retrieval/live_official_retriever.py`, `backend/ingestion/dynamic_extractor.py`, `backend/ingestion/dynamic_expander.py`)**:
  - Supports **all `.gov.in` and `.nic.in` domains** (Central, Tamil Nadu, and all Indian state portals) with `robots.txt` compliance, per-domain rate limiting, and TTL caching.
  - Fetches **actual HTML and PDF** official content (rejecting JS-only shells and non-official domains), extracts metadata (`organization`, `publication_date`, `retrieved_at`), preserves verbatim `evidence_passages`, and detects `Discontinued`/`Closed` schemes.
  - Multi-tier discovery: Google CSE (`GOOGLE_CSE_API_KEY` + `GOOGLE_CSE_CX`), Gemini `google_search` grounding (when quota permits), and zero-key official portal routing.
  - `DynamicSchemeExtractor` & `DynamicKBExpander`: converts live official content into validated `SchemeRecord`s (preserving `"UNKNOWN"` for missing fields), deduplicates, persists to `data/processed/schemes.json`, chunks via `StructureAwareChunker`, and rebuilds BM25 + FAISS indexes.
- **Gemini Multi-Key Rotation (`backend/utils/gemini_client.py`, `backend/generation/llm_client.py`)**:
  - Reads `GEMINI_API_KEYS` (comma-separated) / `GEMINI_API_KEY` strictly from environment variables (never hardcoded), rotates keys automatically on `429`/`403`/`5xx` using `gemini-3.1-flash-lite`, and falls back safely to `GroundedExtractiveLLM`.
- **NLU, Clue Identification & Multi-Turn Workflow (`backend/nlu/`, `backend/generation/langgraph_workflow.py`)**:
  - Supports English, Tamil, and Tanglish (including fisherman/boat subsidy & unemployment clues), multi-intent merging of local KB + live-discovered schemes, `source_origin` tagging (`knowledge_base` vs `live_official_discovered`), and safe abstention.
- **FastAPI Endpoints (`backend/api/main.py`)**:
  - Added `POST /api/v1/discover-live` and `GET /api/v1/sources/coverage` while preserving all existing `/api/v1/*` endpoints for the Flutter Android app (`flutter_app/`, 21 Dart files).

## Environment & Deployment Configuration
- Set on Render (never commit keys to GitHub):
  - `GEMINI_API_KEYS=<comma-separated-keys>`
  - `GEMINI_MODEL_NAME=gemini-3.1-flash-lite`
  - `LLM_PROVIDER=gemini`
  - Optional for Google CSE `site:gov.in` search: `GOOGLE_CSE_API_KEY`, `GOOGLE_CSE_CX`
  - Optional for Remote HF GPU models: `USE_REMOTE_GPU_INFERENCE=true`, `HF_API_TOKEN`
