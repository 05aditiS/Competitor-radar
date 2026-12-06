from datetime import datetime
import re
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.change import ChangeCategory, LLMStatus


class ChangeAssessment(BaseModel):
    summary: str = Field(
        min_length=1,
        max_length=1000,
        description="A specific summary written as exactly one or two sentences.",
    )
    impact_score: int = Field(ge=1, le=10)
    impact_justification: str = Field(min_length=1, max_length=4000)
    recommended_action: str = Field(min_length=1, max_length=2000)
    category: ChangeCategory

    @field_validator("summary")
    @classmethod
    def summary_must_be_one_or_two_sentences(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Summary cannot be blank")
        sentences = re.split(r"(?<=[.!?])\s+", value)
        if not 1 <= len(sentences) <= 2:
            raise ValueError("Summary must be one or two sentences")
        return value


class ThesisAssessment(BaseModel):
    headline: str = Field(
        min_length=1,
        max_length=255,
        description="A strategy headline containing 3 to 7 words.",
    )
    narrative: str = Field(
        min_length=1,
        max_length=4000,
        description="A connected strategic narrative written as 2 or 3 sentences.",
    )
    recommended_focus: str = Field(min_length=1, max_length=2000)

    @field_validator("narrative")
    @classmethod
    def narrative_must_be_two_or_three_sentences(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Thesis narrative cannot be blank")
        sentences = re.split(r"(?<=[.!?])\s+", value)
        if not 2 <= len(sentences) <= 3:
            raise ValueError("Thesis narrative must be two or three sentences")
        return value

    @field_validator("headline")
    @classmethod
    def headline_cannot_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Thesis headline cannot be blank")
        return value


class CompetitorThesisRead(ThesisAssessment):
    model_config = ConfigDict(from_attributes=True)

    competitor_id: UUID
    change_count: int
    generated_at: datetime
    llm_model: str


class LLMStatusRead(BaseModel):
    enabled: bool
    host: str
    model: str
    reachable: bool
    model_available: bool


class ChangeEnrichmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    impact_score: int | None
    summary: str | None
    recommended_action: str | None
    llm_status: LLMStatus
