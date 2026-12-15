"""HTTP request models."""

from typing import Optional

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    start_typed: bool = False
    test_run: Optional[str] = None
    test_case: Optional[str] = None
    phone: str = Field(
        default="0988888888", description="Customer phone number (Caller ID)"
    )
    name: str = Field(default="Quý khách", description="Customer name")


class TurnRequest(BaseModel):
    message: str = Field(..., description="Customer utterance / input message")
    heard_response_id: Optional[str] = None
    question_delivered: Optional[bool] = None


class TTSRequest(BaseModel):
    text: str = Field(..., description="Text to synthesize to Vietnamese speech")
    speech_rate: float = Field(default=1.0, ge=0.5, le=2.0)
    voice: Optional[str] = Field(
        default="vi-VN-HoaiMyNeural", description="Azure voice name"
    )
