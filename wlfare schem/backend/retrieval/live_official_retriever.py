import io
import os
import re
import time
import urllib.robotparser
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

from backend.config.settings import load_settings
from backend.utils.gemini_client import GeminiMultiKeyClient


RECENCY_KEYWORDS = {
    "latest",
    "new",
    "2025",
    "2026",
    "updated",
    "update",
    "current",
    "recent",
    "deadline",
    "last date",
    "notification",
    "revised",
}

DISCONTINUED_PATTERNS = [
    r"\bscheme\s+(?:has\s+been|is|was)\s+discontinued\b",
    r"\bno\s+longer\s+(?:active|operational|available)\b",
    r"\bscheme\s+(?:is|was)\s+closed\b",
    r"\bwithdrawn\s+by\s+the\s+government\b",
    r"\bsuperseded\s+by\b",
]

# Curated official government portal URLs mapped to domain keywords for zero-key live discovery
OFFICIAL_PORTAL_ROUTING: List[Tuple[List[str], List[str]]] = [
    (["scholarship", "student", "nsp", "education", "tuition", "fellowship", "hostel"], [
        "https://scholarships.gov.in/",
        "https://www.india.gov.in/my-government/schemes",
    ]),
    (["fisherman", "fisher", "fisheries", "boat", "matsya", "pmmsy", "aquaculture", "meenavar", "padagu"], [
        "https://dof.gov.in/",
        "https://www.india.gov.in/my-government/schemes",
    ]),
    (["unemployed", "unemployment", "job", "employment", "skill", "career", "velai"], [
        "https://www.ncs.gov.in/",
        "https://www.india.gov.in/my-government/schemes",
    ]),
    (["msme", "enterprise", "business", "artisan", "startup", "mudra"], [
        "https://msme.gov.in/",
        "https://www.india.gov.in/my-government/schemes",
    ]),
    (["pension", "senior citizen", "old age", "widow", "disability"], [
        "https://nsap.nic.in/",
        "https://www.india.gov.in/my-government/schemes",
    ]),
    (["tamil nadu", "chennai", "madurai", "coimbatore", "tn"], [
        "https://www.tn.gov.in/",
        "https://www.india.gov.in/my-government/schemes",
    ]),
]


class LiveOfficialSourceRetriever:
    """
    Live Official-Source Retrieval from verified .gov.in / .nic.in and allowlisted portals.
    Respects robots.txt, enforces per-domain rate limits & TTL caching, extracts HTML/PDF
    content and metadata, preserves evidence passages, and detects discontinued schemes.
    """

    def __init__(
        self,
        allowed_domains: Optional[List[str]] = None,
        cache_ttl_seconds: Optional[int] = None,
        timeout_seconds: Optional[float] = None,
        respect_robots: bool = True,
        user_agent: Optional[str] = None,
        rate_limit_delay_seconds: Optional[float] = None,
    ):
        cfg = load_settings()
        ing = cfg.get("ingestion", {})
        live_cfg = cfg.get("live_retrieval", {})
        self.enabled = bool(live_cfg.get("enabled", True))
        self.allowed_domains = set(allowed_domains or ing.get("allowed_official_domains", []))
        self.cache_ttl_seconds = int(cache_ttl_seconds or live_cfg.get("cache_ttl_seconds", 3600))
        self.timeout_seconds = float(timeout_seconds or live_cfg.get("timeout_seconds", 8))
        self.respect_robots = respect_robots
        self.rate_limit_delay = float(
            rate_limit_delay_seconds
            if rate_limit_delay_seconds is not None
            else ing.get("rate_limit_delay_seconds", 0.3)
        )
        self.user_agent = user_agent or ing.get(
            "user_agent",
            "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)",
        )
        self._cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        self._robots_cache: Dict[str, urllib.robotparser.RobotFileParser] = {}
        self._last_host_ts: Dict[str, float] = {}

    def is_allowed_domain(self, url: str) -> bool:
        try:
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https"):
                return False
            host = parsed.netloc.lower().split(":")[0]
            if not host:
                return False
            # Accept all official Indian government domains (.gov.in / .nic.in) plus explicit allowlist
            if host.endswith(".gov.in") or host.endswith(".nic.in"):
                return True
            if host in self.allowed_domains:
                return True
            return any(host.endswith(f".{d}") for d in self.allowed_domains)
        except Exception:
            return False

    def _can_fetch_robots(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parsed = urlparse(url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        rp = self._robots_cache.get(base)
        if rp is None:
            rp = urllib.robotparser.RobotFileParser()
            try:
                with httpx.Client(timeout=4.0, headers={"User-Agent": self.user_agent}) as client:
                    r = client.get(f"{base}/robots.txt")
                    if r.status_code == 200:
                        rp.parse(r.text.splitlines())
                    else:
                        rp.allow_all = True
            except Exception:
                rp.allow_all = True
            self._robots_cache[base] = rp
        try:
            return rp.can_fetch(self.user_agent, url)
        except Exception:
            return True

    def _respect_rate_limit(self, url: str) -> None:
        if self.rate_limit_delay <= 0:
            return
        host = urlparse(url).netloc.lower()
        last = self._last_host_ts.get(host)
        if last is not None:
            elapsed = time.time() - last
            if elapsed < self.rate_limit_delay:
                time.sleep(min(self.rate_limit_delay - elapsed, 1.0))
        self._last_host_ts[host] = time.time()

    def should_trigger_live_retrieval(
        self,
        query: str,
        offline_results: List[Dict[str, Any]],
        min_similarity_threshold: float = 0.45,
    ) -> Tuple[bool, str]:
        if not self.enabled:
            return False, "live_retrieval_disabled"
        q_low = (query or "").lower()
        if any(kw in q_low for kw in RECENCY_KEYWORDS):
            return True, "recency_or_deadline_query"
        if not offline_results:
            return True, "no_offline_results"
        top_score = float(offline_results[0].get("rerank_score", 0.0))
        if top_score < min_similarity_threshold:
            return True, "low_offline_confidence"
        return False, "offline_evidence_sufficient"

    @staticmethod
    def _extract_passages(text: str, max_passages: int = 8) -> List[str]:
        sents = re.split(r"(?<=[.!?])\s+", text)
        passages = [s.strip() for s in sents if len(s.strip()) >= 35]
        return passages[:max_passages]

    @staticmethod
    def _extract_pub_date(soup: Optional[BeautifulSoup], headers: Any, text: str) -> Optional[str]:
        if soup is not None:
            for attr, val in [
                ("name", "date"),
                ("name", "DC.date.issued"),
                ("property", "article:modified_time"),
                ("property", "article:published_time"),
            ]:
                tag = soup.find("meta", attrs={attr: val})
                if tag and tag.get("content"):
                    return str(tag["content"]).strip()[:32]
        if headers and headers.get("last-modified"):
            return str(headers.get("last-modified"))[:40]
        m = re.search(
            r"(?:Last Updated|Updated on|Published on)\s*:?\s*([0-9]{1,2}[-/ ][A-Za-z0-9]{2,9}[-/ ][0-9]{2,4})",
            text,
            re.IGNORECASE,
        )
        return m.group(1) if m else None

    @staticmethod
    def _extract_organization(soup: Optional[BeautifulSoup], url: str, text: str) -> str:
        if soup is not None:
            tag = soup.find("meta", attrs={"name": "author"})
            if tag and tag.get("content"):
                return str(tag["content"]).strip()[:120]
        m = re.search(
            r"(Ministry of [A-Za-z,& ]{3,60}|Department of [A-Za-z,& ]{3,60}|Government of [A-Za-z ]{3,35})",
            text,
        )
        if m:
            return m.group(1).strip()
        return urlparse(url).netloc.lower()

    @staticmethod
    def _detect_discontinued(text: str) -> bool:
        return any(re.search(pat, text, re.IGNORECASE) for pat in DISCONTINUED_PATTERNS)

    def fetch_official_url(self, url: str) -> Dict[str, Any]:
        if not self.is_allowed_domain(url):
            return {
                "success": False,
                "url": url,
                "error": "Domain is not in the verified official government allowlist.",
            }

        now = time.time()
        cached = self._cache.get(url)
        if cached and (now - cached[0]) < self.cache_ttl_seconds:
            out = dict(cached[1])
            out["cached"] = True
            return out

        if not self._can_fetch_robots(url):
            return {
                "success": False,
                "url": url,
                "error": "Blocked by official site robots.txt.",
            }

        self._respect_rate_limit(url)

        try:
            with httpx.Client(
                timeout=self.timeout_seconds,
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
            ) as client:
                resp = client.get(url)
                if resp.status_code != 200:
                    return {
                        "success": False,
                        "url": url,
                        "status_code": resp.status_code,
                        "error": f"Official source returned HTTP {resp.status_code}.",
                    }

                ctype = (resp.headers.get("content-type") or "").lower()
                is_pdf = "application/pdf" in ctype or str(resp.url).lower().endswith(".pdf")

                if is_pdf:
                    reader = PdfReader(io.BytesIO(resp.content))
                    pages_txt = []
                    for page in reader.pages[:15]:
                        pages_txt.append(page.extract_text() or "")
                    text = re.sub(r"\s+", " ", " ".join(pages_txt)).strip()
                    title = str(resp.url).rsplit("/", 1)[-1]
                    soup = None
                    content_kind = "pdf"
                else:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    for tag in soup(["script", "style", "noscript"]):
                        tag.decompose()
                    title = (soup.title.string or "").strip() if soup.title and soup.title.string else url
                    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
                    content_kind = "html"

                if len(text) < 120 or "you need to enable javascript" in text.lower():
                    return {
                        "success": False,
                        "url": str(resp.url),
                        "error": "Official page returned insufficient or JS-only shell content.",
                    }

                pub_date = self._extract_pub_date(soup, resp.headers, text)
                org = self._extract_organization(soup, str(resp.url), text)
                passages = self._extract_passages(text)
                is_discontinued = self._detect_discontinued(text)

                record = {
                    "success": True,
                    "url": str(resp.url),
                    "title": title,
                    "organization": org,
                    "publication_date": pub_date,
                    "content_type": content_kind,
                    "text": text[:8000],
                    "passages": passages,
                    "is_discontinued": is_discontinued,
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    "source_type": "live_official",
                    "cached": False,
                }
                self._cache[url] = (now, record)
                return record
        except Exception as e:
            return {
                "success": False,
                "url": url,
                "error": f"Live official retrieval error: {e}",
            }

    def retrieve_for_query(
        self,
        query: str,
        candidate_urls: Optional[List[str]] = None,
        max_results: int = 3,
    ) -> Dict[str, Any]:
        urls = [u for u in (candidate_urls or []) if self.is_allowed_domain(u)][:max_results]
        results: List[Dict[str, Any]] = []
        errors: List[Dict[str, str]] = []
        for u in urls:
            res = self.fetch_official_url(u)
            if res.get("success"):
                results.append(res)
            else:
                errors.append({"url": u, "error": res.get("error", "fetch failed")})
        return {
            "query": query,
            "live_results": results,
            "errors": errors,
            "used_live_source": len(results) > 0,
        }

    def resolve_offline_vs_live_conflicts(
        self,
        offline_results: List[Dict[str, Any]],
        live_results: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        if not live_results or not offline_results:
            return {"has_conflict": False, "conflicts": [], "preferred_source": "offline" if offline_results else "live"}

        num_pattern = re.compile(r"(?:rs\.?|₹)\s*[0-9,]+(?:\s*(?:lakh|crore|per\s+month|per\s+year))?", re.IGNORECASE)
        offline_nums = set()
        for item in offline_results[:3]:
            txt = item["chunk"].text if "chunk" in item else str(item.get("text", ""))
            offline_nums.update(m.lower().strip() for m in num_pattern.findall(txt))

        live_nums = set()
        for lr in live_results:
            live_nums.update(m.lower().strip() for m in num_pattern.findall(lr.get("text", "")))

        conflicts = []
        if offline_nums and live_nums and offline_nums != live_nums:
            diff_live = sorted(live_nums - offline_nums)
            diff_off = sorted(offline_nums - live_nums)
            if diff_live and diff_off:
                conflicts.append({
                    "type": "numeric_discrepancy",
                    "offline_values": diff_off,
                    "live_values": diff_live,
                    "resolution": "Prefer fresher verified live official source and flag discrepancy.",
                })

        return {
            "has_conflict": len(conflicts) > 0,
            "conflicts": conflicts,
            "preferred_source": "live_official" if conflicts else "aligned",
        }

    def _discover_candidate_urls(self, query: str, max_results: int = 3) -> Tuple[List[str], str]:
        candidate_urls: List[str] = []
        provider = "portal_router"

        # Tier 1: Google Custom Search API
        api_key = os.getenv("GOOGLE_CSE_API_KEY", "").strip()
        cx = os.getenv("GOOGLE_CSE_CX", "").strip()
        if api_key and cx:
            try:
                with httpx.Client(timeout=self.timeout_seconds, headers={"User-Agent": self.user_agent}) as client:
                    r = client.get(
                        "https://www.googleapis.com/customsearch/v1",
                        params={
                            "key": api_key,
                            "cx": cx,
                            "q": f"{query} site:myscheme.gov.in OR site:gov.in OR site:nic.in",
                            "num": min(max_results * 2, 10),
                        },
                    )
                    if r.status_code == 200:
                        for item in r.json().get("items", []):
                            link = item.get("link", "")
                            if link and self.is_allowed_domain(link) and link not in candidate_urls:
                                candidate_urls.append(link)
                        if candidate_urls:
                            provider = "google_cse"
            except Exception:
                pass

        # Tier 2: Gemini Grounding with Google Search (when keys have grounding quota)
        if not candidate_urls:
            gclient = GeminiMultiKeyClient(timeout_seconds=self.timeout_seconds)
            if gclient.is_available():
                gres = gclient.generate_content(
                    prompt=(
                        f"Find official Indian government portal URLs (.gov.in or .nic.in) for: {query}. "
                        "List the official URLs."
                    ),
                    use_google_search=True,
                )
                if gres:
                    for gurl in gres.get("grounding_urls", []):
                        u = gurl.get("url", "")
                        if u and self.is_allowed_domain(u) and u not in candidate_urls:
                            candidate_urls.append(u)
                    if candidate_urls:
                        provider = "gemini_google_search"

        # Tier 3: Zero-key Official Portal Routing (when search APIs are unavailable or unconfigured)
        if not candidate_urls:
            q_low = (query or "").lower()
            for keywords, portal_urls in OFFICIAL_PORTAL_ROUTING:
                if any(kw in q_low for kw in keywords):
                    for u in portal_urls:
                        if u not in candidate_urls:
                            candidate_urls.append(u)


        return candidate_urls[:max_results], provider

    def search_official_sources(self, query: str, max_results: int = 3) -> Dict[str, Any]:
        """
        Discovers candidate official URLs and ALWAYS fetches actual webpage/PDF content.
        Never treats search snippets alone as sufficient evidence.
        """
        urls, provider = self._discover_candidate_urls(query, max_results=max_results)
        if not urls:
            return {
                "query": query,
                "live_results": [],
                "errors": [],
                "used_live_source": False,
                "search_provider": provider,
                "note": "No matching official portal URLs discovered.",
            }

        fetched = self.retrieve_for_query(query, candidate_urls=urls, max_results=max_results)
        fetched["search_provider"] = provider
        return fetched
