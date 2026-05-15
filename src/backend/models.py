"""Pydantic models for request/response in the compliance review system."""
from typing import Optional
from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    """Request model for compliance review."""
    text: Optional[str] = Field(None, description="Marketing content text to review")
    image_base64: Optional[str] = Field(None, description="Base64-encoded image of marketing content")
    debug: bool = Field(False, description="Whether to include debug info in response")


class ViolationItem(BaseModel):
    """A single compliance violation found in the content."""
    violation_type: str = Field(..., description="Type/category of the violation")
    severity: str = Field(default="violation", description="violation (hard) or warning (soft)")
    rule_id: str = Field(..., description="Identifier of the violated rule")
    rule_document: str = Field(..., description="Source document of the rule")
    rule_article: str = Field(..., description="Article number or reference")
    rule_content: str = Field(..., description="Content of the violated rule")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Final confidence score")
    confidence_detail: dict = Field(default_factory=dict, description="Breakdown of confidence scoring")
    explanation: str = Field(..., description="Explanation of how the content violates the rule")


class ReviewResponse(BaseModel):
    """Response model for compliance review."""
    compliant: bool = Field(..., description="Whether the content is compliant")
    violations: list[ViolationItem] = Field(default_factory=list, description="List of violations found")
    summary: str = Field(..., description="Summary of the review")
    raw_content: str = Field(default="", description="The text that was actually reviewed")
    debug_info: Optional[dict] = Field(None, description="Debug information when debug=true")
