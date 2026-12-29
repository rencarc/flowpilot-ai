from typing import Literal

from pydantic import BaseModel, Field

Action = Literal["answer", "request_clarification", "human_review", "insufficient_evidence"]


class AnalyzeRequest(BaseModel):
    workspace_id: str
    title: str = Field(min_length=1, max_length=240)
    raw_request: str = Field(min_length=1, max_length=12000)
    department: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, max_length=120)


class PolicyCitation(BaseModel):
    source_id: str
    policy_id: str
    chunk_id: str
    title: str
    source_url: str | None
    excerpt: str
    metadata: dict[str, object] = Field(default_factory=dict)
    semantic_rank: int | None
    keyword_rank: int | None
    rrf_score: float
    similarity: float | None = None


class AnalyzeResponse(BaseModel):
    summary: str
    risk_level: Literal["low", "medium", "high"]
    missing_information: list[str]
    recommendation: str
    action: Action
    clarification_field: str | None = None
    conflict_detected: bool = False
    citations: list[PolicyCitation]
    retrieval: dict[str, object]
