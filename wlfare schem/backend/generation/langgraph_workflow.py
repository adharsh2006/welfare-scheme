import time
from typing import Any, Dict, List, Optional, TypedDict
from langgraph.graph import END, StateGraph

from backend.config.settings import load_settings
from backend.discovery.discovery_engine import ConversationalDiscoveryManager
from backend.generation.llm_client import BaseLLM, create_llm_client
from backend.chunking.chunker import StructureAwareChunker
from backend.ingestion.dynamic_expander import DynamicKBExpander
from backend.ingestion.dynamic_extractor import DynamicSchemeExtractor
from backend.ingestion.knowledge_base import SchemeKnowledgeBase
from backend.nlu.clue_based_scheme_identifier import ClueBasedSchemeIdentifier
from backend.nlu.query_understanding import understand_query
from backend.retrieval.hybrid_retriever import HybridRetriever
from backend.retrieval.live_official_retriever import LiveOfficialSourceRetriever
from backend.services.conversation_store import ConversationStore
from backend.translation.translator import BilingualTranslator, detect_language
from backend.verification.verifier_pipeline import ClaimVerificationPipeline


class RAGState(TypedDict, total=False):
    query: str
    session_id: Optional[str]
    target_language: str
    detected_language: str
    classification_filter: Optional[str]
    enable_live_retrieval: bool
    nlu_result: Dict[str, Any]
    identified_schemes: Dict[str, Any]
    retrieval_query: str
    session_context: Dict[str, Any]
    translation_info: Dict[str, Any]
    retrieved_evidence: List[Dict[str, Any]]
    live_retrieval_info: Dict[str, Any]
    conflict_resolution: Dict[str, Any]
    raw_answer: str
    verification_result: Dict[str, Any]
    final_answer: str
    tamil_answer: Optional[str]
    follow_up_questions: List[str]
    span_validation: Dict[str, Any]
    sources: List[Dict[str, Any]]
    start_time: float
    total_latency_ms: float


class WelfareRAGWorkflow:
    def __init__(
        self,
        kb: Optional[SchemeKnowledgeBase] = None,
        retriever: Optional[HybridRetriever] = None,
        live_retriever: Optional[LiveOfficialSourceRetriever] = None,
        llm: Optional[BaseLLM] = None,
        translator: Optional[BilingualTranslator] = None,
        verifier: Optional[ClaimVerificationPipeline] = None,
        conversation_store: Optional[ConversationStore] = None,
    ):
        self.kb = kb or SchemeKnowledgeBase()
        self.retriever = retriever or HybridRetriever()
        self.live_retriever = live_retriever or LiveOfficialSourceRetriever()
        self.llm = llm or create_llm_client(self.kb)
        self.translator = translator or BilingualTranslator()
        self.verifier = verifier or ClaimVerificationPipeline()
        self.conversation_store = conversation_store or ConversationStore()
        self.scheme_identifier = ClueBasedSchemeIdentifier(kb=self.kb)
        self.discovery_mgr = ConversationalDiscoveryManager()
        self.dynamic_extractor = DynamicSchemeExtractor()
        self.dynamic_expander = DynamicKBExpander(kb=self.kb, retriever=self.retriever)
        self.cfg = load_settings()
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(RAGState)
        builder.add_node("prepare_query", self._node_prepare_query)
        builder.add_node("retrieve", self._node_retrieve)
        builder.add_node("generate", self._node_generate)
        builder.add_node("verify", self._node_verify)
        builder.add_node("finalize_bilingual", self._node_finalize_bilingual)

        builder.set_entry_point("prepare_query")
        builder.add_edge("prepare_query", "retrieve")
        builder.add_edge("retrieve", "generate")
        builder.add_edge("generate", "verify")
        builder.add_edge("verify", "finalize_bilingual")
        builder.add_edge("finalize_bilingual", END)
        return builder.compile()

    def _node_prepare_query(self, state: RAGState) -> Dict[str, Any]:
        q = state["query"]
        det_lang = detect_language(q)
        target_lang = state.get("target_language") or det_lang
        ctx_query, sess_ctx = self.conversation_store.build_contextual_query(
            state.get("session_id"), q
        )
        nlu = understand_query(ctx_query)
        identified = self.scheme_identifier.identify(ctx_query, nlu=nlu, top_k=5)
        ret_q, t_info = self.translator.translate_ta_to_en_for_retrieval(nlu.expanded_search_query)
        return {
            "detected_language": det_lang,
            "target_language": target_lang,
            "nlu_result": nlu.model_dump(),
            "identified_schemes": identified,
            "retrieval_query": ret_q,
            "session_context": sess_ctx,
            "translation_info": t_info,
        }

    def _node_retrieve(self, state: RAGState) -> Dict[str, Any]:
        hits = self.retriever.retrieve(
            query=state["retrieval_query"],
            classification_filter=state.get("classification_filter"),
        )
        # Merge top clue-identified scheme chunks if multi-intent query missed a secondary scheme
        # and ensure Financial Benefits chunk is present for strong clue-identified schemes
        identified = (state.get("identified_schemes") or {}).get("candidates", [])
        hit_scheme_ids = {h["chunk"].scheme_id for h in hits}
        hit_chunk_keys = {(h["chunk"].scheme_id, h["chunk"].section) for h in hits}
        for cand in identified[:3]:
            if cand["scheme_id"] not in hit_scheme_ids and cand["confidence_score"] >= 2.5:
                extra = self.retriever.retrieve(
                    query=cand["scheme_name"],
                    classification_filter=state.get("classification_filter"),
                    reranker_top_n=2,
                )
                for eh in extra:
                    if eh["chunk"].scheme_id == cand["scheme_id"]:
                        hits.append(eh)
                        hit_scheme_ids.add(cand["scheme_id"])
                        hit_chunk_keys.add((eh["chunk"].scheme_id, eh["chunk"].section))
                        break

        if self.retriever.ensure_loaded():
            for cand in identified[:2]:
                if cand["confidence_score"] >= 3.0 and (cand["scheme_id"], "Financial Benefits") not in hit_chunk_keys:
                    for ch in self.retriever.chunks:
                        if ch.scheme_id == cand["scheme_id"] and ch.section == "Financial Benefits":
                            hits.append({
                                "idx": -1,
                                "chunk": ch,
                                "dense_score": 0.0,
                                "bm25_score": 0.0,
                                "rrf_score": 0.0,
                                "rerank_score": 0.9,
                            })
                            hit_chunk_keys.add((ch.scheme_id, ch.section))
                            break

        sources = []
        seen = set()
        candidate_urls = []
        for idx, h in enumerate(hits, start=1):
            ch = h["chunk"]
            if ch.official_source_url and ch.official_source_url.startswith("http"):
                candidate_urls.append(ch.official_source_url)
            if ch.scheme_id not in seen:
                seen.add(ch.scheme_id)
                sources.append(
                    {
                        "slot": f"S{idx}",
                        "scheme_id": ch.scheme_id,
                        "scheme_name": ch.scheme_name,
                        "classification": ch.classification,
                        "state_name": ch.state_name,
                        "ministry": ch.ministry,
                        "official_source_url": ch.official_source_url,
                        "last_verified_date": ch.last_verified_date,
                        "doc_version": ch.doc_version,
                        "rerank_score": h.get("rerank_score", h.get("rrf_score", 0.0)),
                        "source_origin": "knowledge_base",
                        "scheme_status": "Active",
                    }
                )

        nlu = state.get("nlu_result") or {}
        min_sim = float(self.cfg.get("retrieval", {}).get("min_similarity_threshold", 0.45))
        ben = nlu.get("beneficiary_category", "UNKNOWN")
        missing_domain_hit = False
        objs = nlu.get("user_objectives") or []
        if (ben == "FISHERMAN" or "BOAT_SUBSIDY" in objs) and not any(
            w in h["chunk"].text.lower() for h in hits for w in ("boat", "matsya", "pmmsy", "vessel")
        ):
            missing_domain_hit = True

        live_info: Dict[str, Any] = {
            "triggered": False,
            "reason": "not_needed",
            "used_live_source": False,
            "discovered_schemes": [],
            "discontinued_schemes": [],
            "kb_expansions": [],
        }
        conflict_info: Dict[str, Any] = {"has_conflict": False, "conflicts": []}

        if state.get("enable_live_retrieval", True):
            should_live, reason = self.live_retriever.should_trigger_live_retrieval(
                state["retrieval_query"], hits, min_similarity_threshold=min_sim
            )
            if missing_domain_hit:
                should_live = True
                reason = "missing_kb_domain_coverage"
            elif nlu.get("needs_live_retrieval"):
                should_live = True
                reason = "nlu_recency_or_missing_coverage"

            live_info["triggered"] = should_live
            live_info["reason"] = reason
            if should_live:
                max_res = int(self.cfg.get("live_retrieval", {}).get("max_results", 3))
                if missing_domain_hit or not hits or not candidate_urls:
                    live_res = self.live_retriever.search_official_sources(
                        state["retrieval_query"],
                        max_results=max_res,
                    )
                else:
                    live_res = self.live_retriever.retrieve_for_query(
                        state["retrieval_query"],
                        candidate_urls=list(dict.fromkeys(candidate_urls)),
                        max_results=max_res,
                    )
                live_info["used_live_source"] = live_res.get("used_live_source", False)
                live_info["search_provider"] = live_res.get("search_provider", "direct")
                live_info["errors"] = live_res.get("errors", [])
                live_info["live_urls"] = [r["url"] for r in live_res.get("live_results", [])]

                if live_res.get("live_results"):
                    conflict_info = self.live_retriever.resolve_offline_vs_live_conflicts(
                        hits, live_res["live_results"]
                    )
                    # Dynamic scheme extraction + validation + KB expansion
                    chunker = StructureAwareChunker()
                    for lr in live_res["live_results"]:
                        ext = self.dynamic_extractor.extract(lr, query=state["retrieval_query"])
                        if not ext:
                            continue
                        rec = ext["record"]
                        if ext.get("is_discontinued"):
                            live_info["discontinued_schemes"].append({
                                "scheme_name": rec.scheme_name,
                                "official_source_url": rec.official_source_url,
                                "scheme_status": rec.scheme_status,
                            })
                            continue

                        exp_res = self.dynamic_expander.validate_and_expand(
                            rec,
                            evidence_passages=ext.get("evidence_passages"),
                            persist=True,
                        )
                        live_info["kb_expansions"].append(exp_res)

                        if exp_res.get("usable_temporarily") and rec.scheme_id not in seen:
                            seen.add(rec.scheme_id)
                            live_info["discovered_schemes"].append(rec.scheme_id)
                            new_chunks = chunker.chunk_scheme(rec)
                            for ch in new_chunks[:2]:
                                hits.append({
                                    "idx": -1,
                                    "chunk": ch,
                                    "dense_score": 0.0,
                                    "bm25_score": 0.0,
                                    "rrf_score": 0.0,
                                    "rerank_score": 0.85,
                                })
                            sources.append({
                                "slot": f"S{len(hits)}",
                                "scheme_id": rec.scheme_id,
                                "scheme_name": rec.scheme_name,
                                "classification": rec.classification,
                                "state_name": rec.state_name,
                                "ministry": rec.ministry_or_department,
                                "official_source_url": rec.official_source_url,
                                "last_verified_date": rec.last_verified_date,
                                "doc_version": rec.doc_version,
                                "rerank_score": 0.85,
                                "source_origin": "live_official_discovered",
                                "scheme_status": rec.scheme_status,
                                "evidence_passages": ext.get("evidence_passages", []),
                            })

        return {
            "retrieved_evidence": hits,
            "sources": sources,
            "live_retrieval_info": live_info,
            "conflict_resolution": conflict_info,
        }

    def _node_generate(self, state: RAGState) -> Dict[str, Any]:
        raw = self.llm.generate(
            query=state["retrieval_query"],
            evidence=state.get("retrieved_evidence", []),
        )
        return {"raw_answer": raw}

    def _node_verify(self, state: RAGState) -> Dict[str, Any]:
        live_info = state.get("live_retrieval_info") or {}
        discontinued = live_info.get("discontinued_schemes") or []
        if discontinued and not state.get("retrieved_evidence"):
            names = ", ".join(d["scheme_name"] for d in discontinued)
            urls = ", ".join(d["official_source_url"] for d in discontinued)
            msg = (
                f"Official records indicate that {names} is currently Discontinued / Closed and is not available for new applications ({urls}). "
                "Please visit https://www.myscheme.gov.in/ or your nearest Common Service Centre (https://locator.csccloud.in/) to check active schemes."
            )
            return {
                "verification_result": {
                    "decision": "ABSTAIN",
                    "early_exit_triggered": True,
                    "citation_support_rate": 0.0,
                    "verification_latency_ms": 0.1,
                    "claims": [],
                    "discontinued_schemes": discontinued,
                    "csc_referral_url": "https://locator.csccloud.in/",
                    "myscheme_portal_url": "https://www.myscheme.gov.in/",
                },
                "final_answer": msg,
            }

        ver = self.verifier.verify_answer(
            answer_text=state.get("raw_answer", ""),
            retrieved_evidence=state.get("retrieved_evidence", []),
        )
        final_ans = ver["final_answer"]
        if discontinued:
            names = ", ".join(d["scheme_name"] for d in discontinued)
            final_ans += f"\n\nNote: {names} is marked as Discontinued/Closed in official records and is not presented as currently available."
        conflict = state.get("conflict_resolution", {})
        if conflict.get("has_conflict"):
            final_ans += (
                "\n\nNote: A discrepancy was detected between cached offline records and the live official portal; "
                "the fresher official portal value is prioritized."
            )
        return {
            "verification_result": ver,
            "final_answer": final_ans,
        }

    def _build_follow_up_questions(self, state: RAGState) -> List[str]:
        profile = dict((state.get("session_context") or {}).get("profile_context", {}))
        nlu = state.get("nlu_result") or {}
        if nlu.get("state") and nlu["state"] != "UNKNOWN":
            profile.setdefault("state", nlu["state"])
        if nlu.get("age_mentioned") is not None:
            profile.setdefault("age", nlu["age_mentioned"])
        if nlu.get("income_limit_mentioned") is not None:
            profile.setdefault("annual_family_income_inr", nlu["income_limit_mentioned"])

        followups: List[str] = []
        identified = state.get("identified_schemes") or {}
        if identified.get("is_ambiguous") and identified.get("clarification_question"):
            followups.append(identified["clarification_question"])

        nxt = self.discovery_mgr.next_question(nlu.get("beneficiary_category", ""), profile)
        if nxt:
            followups.append(nxt["question"])
        return followups[:2]

    def _node_finalize_bilingual(self, state: RAGState) -> Dict[str, Any]:
        en_answer = state["final_answer"]
        ta_answer = None
        span_val = {"is_consistent": True}

        if state.get("target_language") == "ta":
            tamil_summaries = []
            for src in state.get("sources", [])[:2]:
                rec = self.kb.get_scheme(src["scheme_id"])
                if rec and rec.tamil_summary:
                    tamil_summaries.append(rec.tamil_summary)
            translated, t_meta = self.translator.translate_en_to_ta(en_answer)
            span_val = t_meta["span_validation"]
            if tamil_summaries:
                ta_answer = "\n\n".join(tamil_summaries) + "\n\n" + translated
            else:
                ta_answer = translated

        if state.get("session_id"):
            scheme_names = [s["scheme_name"] for s in state.get("sources", [])[:3]]
            self.conversation_store.append_turn(
                state["session_id"],
                state["query"],
                en_answer,
                scheme_names=scheme_names,
            )

        total_ms = round((time.perf_counter() - state["start_time"]) * 1000, 2)
        return {
            "tamil_answer": ta_answer,
            "span_validation": span_val,
            "follow_up_questions": self._build_follow_up_questions(state),
            "total_latency_ms": total_ms,
        }

    def run(
        self,
        query: str,
        target_language: Optional[str] = None,
        classification_filter: Optional[str] = None,
        session_id: Optional[str] = None,
        enable_live_retrieval: bool = True,
    ) -> RAGState:
        init_state: RAGState = {
            "query": query,
            "session_id": session_id,
            "target_language": target_language or detect_language(query),
            "classification_filter": classification_filter,
            "enable_live_retrieval": enable_live_retrieval,
            "start_time": time.perf_counter(),
        }
        return self.graph.invoke(init_state)
