from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


UNKNOWN = "UNKNOWN"


class SchemeRecord(BaseModel):
    scheme_id: str
    scheme_name: str
    scheme_short_name: Optional[str] = None
    alternative_names: List[str] = Field(default_factory=list)
    scheme_category: str = UNKNOWN
    classification: Literal["Central", "State"] = "Central"
    state_name: Optional[str] = None  # e.g., "Tamil Nadu" when classification == "State"
    ministry_or_department: str = UNKNOWN
    objectives: str = UNKNOWN
    target_beneficiaries: str = UNKNOWN
    gender_eligibility: str = UNKNOWN
    age_requirements: str = UNKNOWN
    income_requirements: str = UNKNOWN
    caste_category_requirements: str = UNKNOWN
    education_requirements: str = UNKNOWN
    occupation_requirements: str = UNKNOWN
    rural_urban_requirements: str = UNKNOWN
    financial_benefits: str = UNKNOWN
    subsidy_details: str = UNKNOWN
    required_documents: List[str] = Field(default_factory=list)
    application_mode: str = UNKNOWN
    application_procedure: str = UNKNOWN
    application_url: str = UNKNOWN
    application_deadline: str = UNKNOWN
    helpline_details: str = UNKNOWN
    launch_or_validity_info: str = UNKNOWN
    scheme_status: str = "Active"
    official_source_url: str = UNKNOWN
    publication_date: str = UNKNOWN
    retrieval_timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    last_verified_date: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d")
    )
    source_update_date: str = UNKNOWN
    data_confidence: str = "high"
    missing_indicators: List[str] = Field(default_factory=list)
    doc_version: str = "1.0"
    content_hash: str = ""
    is_verified_official: bool = True
    is_demo_record: bool = False
    raw_sections: Dict[str, str] = Field(default_factory=dict)
    structured_rules: Dict[str, Any] = Field(default_factory=dict)
    tamil_summary: Optional[str] = None

    def to_display_dict(self) -> Dict[str, Any]:
        return self.model_dump()
