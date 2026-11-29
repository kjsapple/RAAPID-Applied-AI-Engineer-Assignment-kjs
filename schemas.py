from typing import List
from pydantic import BaseModel, Field, field_validator

VALID_STATUSES = {"answered", "insufficient_evidence", "refused"}


class CodeSuggestion(BaseModel):
    icd10: str = Field(description="ICD-10-CM code verified via tool or policy")
    hcc_v28: str = Field(description="CMS-HCC v28 category, or 'Non-HCC' / 'Not Coded'")
    verified_by_tool: bool = Field(description="True only if confirmed by lookup_icd10_hcc")
    meat_supported: bool = Field(description="True only if active MEAT evidence exists in note")


class ClinicalQueryResponse(BaseModel):
    status: str = Field(
        description="Must be one of: 'answered', 'insufficient_evidence', 'refused'"
    )
    answer: str = Field(
        description="Grounded answer with inline [chunk_id] citations, or clear refusal reason"
    )
    citations: List[str] = Field(
        description="Exact chunk_ids used from retrieved context (e.g., ['NOTE_001:c0'])"
    )
    suggested_codes: List[CodeSuggestion] = Field(
        description="Any ICD-10/HCC codes discussed; empty list if none apply or refused"
    )
    confidence: float = Field(
        description="Confidence score between 0.0 and 1.0 based strictly on evidence strength"
    )
    missing_information: List[str] = Field(
        description="Specific facts or documentation missing from the retrieved context"
    )
    requires_human_review: bool = Field(
        description="True if confidence < 0.80, status != 'answered', or clinical judgment needed"
    )
    human_review_reason: str = Field(
        description="Short explanation for the certified coder / reviewer"
    )

    @field_validator("status")
    @classmethod
    def check_status(cls, v: str) -> str:
        if v not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{v}'. Must be one of {VALID_STATUSES}")
        return v

    @field_validator("confidence")
    @classmethod
    def check_confidence(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError(f"Confidence {v} must be between 0.0 and 1.0")
        return round(v, 3)