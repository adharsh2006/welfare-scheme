from typing import Dict, List
from urllib.parse import urlparse

from backend.config.settings import load_settings


OFFICIAL_PORTAL_REGISTRY: List[Dict[str, str]] = [
    {"name": "myScheme Portal", "domain": "www.myscheme.gov.in", "level": "Central/State", "url": "https://www.myscheme.gov.in/"},
    {"name": "India.gov.in", "domain": "www.india.gov.in", "level": "Central", "url": "https://www.india.gov.in/"},
    {"name": "PM-KISAN Portal", "domain": "pmkisan.gov.in", "level": "Central", "url": "https://pmkisan.gov.in/"},
    {"name": "PMFBY Crop Insurance", "domain": "pmfby.gov.in", "level": "Central", "url": "https://pmfby.gov.in/"},
    {"name": "National Scholarship Portal", "domain": "scholarships.gov.in", "level": "Central", "url": "https://scholarships.gov.in/"},
    {"name": "NFSA Portal", "domain": "nfsa.gov.in", "level": "Central", "url": "https://nfsa.gov.in/"},
    {"name": "MGNREGA Portal", "domain": "nrega.nic.in", "level": "Central", "url": "https://nrega.nic.in/"},
    {"name": "Tamil Nadu Govt Portal", "domain": "www.tn.gov.in", "level": "State (Tamil Nadu)", "url": "https://www.tn.gov.in/"},
    {"name": "TN Higher Education TILS", "domain": "tils.tn.gov.in", "level": "State (Tamil Nadu)", "url": "https://tils.tn.gov.in/schemes"},
]


class OfficialSourceRegistry:
    def __init__(self):
        cfg = load_settings().get("ingestion", {})
        self.allowed_domains = set(cfg.get("allowed_official_domains", []))
        self.allowed_domains.update({"pmfby.gov.in", "www.pmfby.gov.in", "cms.tn.gov.in"})

    def is_official_url(self, url: str) -> bool:
        try:
            host = urlparse(url).netloc.lower().split(":")[0]
            if not host:
                return False
            if host in self.allowed_domains:
                return True
            return any(host.endswith(f".{d}") for d in self.allowed_domains)
        except Exception:
            return False

    def list_registered_sources(self) -> List[Dict[str, str]]:
        return list(OFFICIAL_PORTAL_REGISTRY)
