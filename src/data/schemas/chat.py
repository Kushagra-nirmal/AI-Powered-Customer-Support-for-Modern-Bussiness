"""This file contains the chat schema for the application."""

import re
from typing import (
    List,
    Literal,
    Optional,
)

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)


class Message(BaseModel):
    """Message model for chat endpoint.

    Attributes:
        role: The role of the message sender (user or assistant).
        content: The content of the message.
    """

    model_config = {"extra": "ignore"}

    role: Literal["user", "assistant", "system"] = Field(..., description="The role of the message sender")
    content: str = Field(..., description="The content of the message", min_length=1, max_length=50000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        """Validate the message content.

        Args:
            v: The content to validate

        Returns:
            str: The validated content

        Raises:
            ValueError: If the content contains disallowed patterns
        """
        # Check for potentially harmful content
        if re.search(r"<script.*?>.*?</script>", v, re.IGNORECASE | re.DOTALL):
            raise ValueError("Content contains potentially harmful script tags")

        # Check for null bytes
        if "\0" in v:
            raise ValueError("Content contains null bytes")

        return v


class ChatRequest(BaseModel):
    """Request model for chat endpoint.

    Attributes:
        messages: List of messages in the conversation.
        model: Optional model identifier selected by user.
        language: Customer preferred language code (en, hi, es).
    """

    messages: List[Message] = Field(
        ...,
        description="List of messages in the conversation",
        min_length=1,
    )
    model: Optional[str] = Field(
        default=None,
        description="Optional model identifier selected by user",
    )
    language: Optional[str] = Field(
        default="en",
        description="Customer preferred language code (e.g. en, hi, es)",
    )


class ChatResponse(BaseModel):
    """Response model for chat endpoint.

    Attributes:
        messages: List of messages in the conversation.
        language: Active language of the conversation.
        translated: Whether server-side translation was applied.
        human_help_offered: Whether human escalation is recommended due to uncertainty or failure.
        human_help_reason: Reason human help was offered.
        human_help_prompt: Localized prompt offering human agent connection.
        action_label: Localized button label for human escalation.
    """

    messages: List[Message] = Field(..., description="List of messages in the conversation")
    language: Optional[str] = Field(default="en", description="Active language of the conversation")
    translated: bool = Field(default=False, description="Whether server-side translation was applied")
    human_help_offered: bool = Field(default=False, description="Whether human help was offered")
    human_help_reason: Optional[str] = Field(default=None, description="Reason human help was offered")
    human_help_prompt: Optional[str] = Field(default=None, description="Localized prompt offering human agent connection")
    action_label: Optional[str] = Field(default=None, description="Localized button label for human escalation")


class TranslationRequest(BaseModel):
    """Request model for server-side text translation."""

    text: str = Field(..., description="Text to translate", min_length=1, max_length=10000)
    target_language: str = Field(default="en", description="Target language code (en, hi, es)")
    source_language: Optional[str] = Field(default=None, description="Source language code or auto-detect")


class TranslationResponse(BaseModel):
    """Response model for server-side text translation."""

    original_text: str = Field(..., description="Original text submitted")
    translated_text: str = Field(..., description="Translated text result")
    source_language: str = Field(..., description="Detected or provided source language code")
    target_language: str = Field(..., description="Target language code")
    provider: str = Field(default="google-cloud-translate", description="Translation provider used")
    confidence: float = Field(default=1.0, description="Confidence score")
    success: bool = Field(default=True, description="Whether translation succeeded")
    error: Optional[str] = Field(default=None, description="Error message if any")


class StreamResponse(BaseModel):
    """Response model for streaming chat endpoint.

    Attributes:
        content: The content of the current chunk.
        done: Whether the stream is complete.
    """

    content: str = Field(default="", description="The content of the current chunk")
    done: bool = Field(default=False, description="Whether the stream is complete")


class TTSRequest(BaseModel):
    """Request model for authentic JARVIS Iron Man Neural Text-to-Speech."""

    text: str = Field(..., description="Text to synthesize with JARVIS voice", min_length=1, max_length=4000)
    voice: Optional[str] = Field(default="en-GB-RyanNeural", description="Voice model identifier")
    rate: Optional[str] = Field(default="+2%", description="Speed / pace adjustment")
    pitch: Optional[str] = Field(default="+0Hz", description="Pitch adjustment")
    volume: Optional[str] = Field(default="+0%", description="Volume adjustment")

