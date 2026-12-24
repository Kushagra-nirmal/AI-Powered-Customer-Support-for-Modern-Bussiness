"""Chatbot API endpoints for handling chat interactions.

This module provides endpoints for chat interactions, including regular chat,
streaming chat, message history management, and chat history clearing.
"""

import datetime
import json
import random
import re
from typing import Any, Dict, List, Optional

import edge_tts
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from fastapi.responses import StreamingResponse

from src.interface.auth import get_current_session
from src.config.settings import settings
from src.agent.workflow import LangGraphAgent
from src.services.translation_service import translation_service
from src.data.db_manager import db_manager
from src.data.models.ticket import Ticket
from sqlmodel import Session as DBSession
from src.system.rate_limit import limiter
from src.system.logs import logger
from src.system.telemetry import llm_stream_duration_seconds
from src.data.models.session import Session
from src.data.schemas.chat import (
    ChatRequest,
    ChatResponse,
    Message,
    StreamResponse,
    TTSRequest,
    TranslationRequest,
    TranslationResponse,
)

router = APIRouter()
agent = LangGraphAgent()


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["chat"][0])
async def chat(
    request: Request,
    chat_request: ChatRequest,
    session: Session = Depends(get_current_session),
):
    """Process a chat request with server-side multilingual translation & human escalation.

    Credentials stay strictly on the server.
    """
    try:
        pref_lang = (chat_request.language or "en").lower().strip()
        last_user_msg = ""
        for m in reversed(chat_request.messages):
            if m.role == "user":
                last_user_msg = m.content
                break

        # Auto-detect language if not explicitly specified as hi/es
        detected_lang = translation_service.detect_language_simple(last_user_msg)
        target_lang = pref_lang if pref_lang in ["hi", "es"] else (detected_lang if detected_lang in ["hi", "es"] else "en")

        # Translate incoming customer message to English for backend reasoning if needed
        agent_input_messages = []
        user_msg_in_english = last_user_msg
        translation_failed = False

        if target_lang != "en" and last_user_msg:
            trans_to_en = await translation_service.translate(
                text=last_user_msg,
                target_language="en",
                source_language=target_lang,
            )
            if trans_to_en.success:
                user_msg_in_english = trans_to_en.translated_text
            else:
                translation_failed = True

        for m in chat_request.messages:
            if m.role == "user" and m.content == last_user_msg:
                agent_input_messages.append(Message(role=m.role, content=user_msg_in_english))
            else:
                agent_input_messages.append(Message(role=m.role, content=m.content))

        logger.info(
            "chat_request_received",
            session_id=session.id,
            message_count=len(chat_request.messages),
            target_lang=target_lang,
            model=chat_request.model or settings.DEFAULT_LLM_MODEL,
        )

        result = await agent.get_response(agent_input_messages, session.id, user_id=session.user_id)

        if result is None:
            raise HTTPException(
                status_code=503,
                detail="The configured AI provider did not return a reply. Check its API key, model name, and available quota.",
            )

        # Find latest assistant reply
        translated = False
        latest_reply_text = ""
        assistant_idx = None
        for idx in range(len(result) - 1, -1, -1):
            msg = result[idx]
            role = getattr(msg, "role", None) or (msg.get("role") if isinstance(msg, dict) else None)
            if role == "assistant":
                latest_reply_text = getattr(msg, "content", None) or (msg.get("content") if isinstance(msg, dict) else "")
                assistant_idx = idx
                break

        # Translate reply back to customer's chosen language if not English
        if target_lang != "en" and latest_reply_text and assistant_idx is not None:
            reply_trans = await translation_service.translate(
                text=latest_reply_text,
                target_language=target_lang,
                source_language="en",
            )
            if reply_trans.success:
                translated = True
                if isinstance(result[assistant_idx], dict):
                    result[assistant_idx]["content"] = reply_trans.translated_text
                else:
                    result[assistant_idx].content = reply_trans.translated_text
            else:
                translation_failed = True

        # Evaluate uncertainty and whether human agent escalation is offered
        (
            human_help_offered,
            human_help_reason,
            human_help_prompt,
            action_label,
        ) = translation_service.evaluate_human_escalation(
            user_message=last_user_msg,
            agent_reply=latest_reply_text,
            target_language=target_lang,
            translation_failed=translation_failed,
        )

        logger.info(
            "chat_request_processed",
            session_id=session.id,
            target_lang=target_lang,
            translated=translated,
            human_help_offered=human_help_offered,
        )

        return ChatResponse(
            messages=result,
            language=target_lang,
            translated=translated,
            human_help_offered=human_help_offered,
            human_help_reason=human_help_reason,
            human_help_prompt=human_help_prompt,
            action_label=action_label,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("chat_request_failed", session_id=session.id, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/translate", response_model=TranslationResponse)
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["chat"][0])
async def translate_text_endpoint(
    request: Request,
    trans_req: TranslationRequest,
    session: Session = Depends(get_current_session),
):
    """Translate text server-side without exposing credentials to the browser."""
    try:
        res = await translation_service.translate(
            text=trans_req.text,
            target_language=trans_req.target_language,
            source_language=trans_req.source_language,
        )
        return TranslationResponse(**res.to_dict())
    except Exception as e:
        logger.error("translate_endpoint_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Translation failed: {str(e)}")


@router.post("/escalate-human")
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["chat"][0])
async def escalate_to_human(
    request: Request,
    body: Dict[str, Any],
    session: Session = Depends(get_current_session),
):
    """Create an immediate human agent ticket when customer accepts human help or answer is uncertain."""
    try:
        user_message = body.get("message", "Customer requested human assistance.")
        language = body.get("language", "en")
        reason = body.get("reason", "Customer Requested / AI Uncertain")

        ts_part = int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000) % 10000000
        ticket_id = f"#ESC-{ts_part}-{random.randint(100, 999)}"
        now = datetime.datetime.now(datetime.timezone.utc)

        engine = db_manager.engine
        with DBSession(engine) as db:
            ticket = Ticket(
                ticket_id=ticket_id,
                customer_email="customer@supportai.com",
                category="Multilingual Escalation",
                subject=f"[{language.upper()}] Live Human Assistance Requested: {user_message[:40]}...",
                description=f"Escalation Reason: {reason}\nCustomer Preferred Language: {language}\nContext:\n{user_message}",
                status="Open",
                priority="High",
                assigned_agent="Tier-2 Human Escalations",
                internal_notes=f"Auto-escalated from customer chat at {now.isoformat()}",
                created_at=now,
                updated_at=now,
            )
            db.add(ticket)
            db.commit()
            db.refresh(ticket)

        # Localized confirmation messages
        confirmations = {
            "en": f"You're connected! Ticket {ticket_id} has been prioritized for our live human support team.",
            "hi": f"आप जुड़ चुके हैं! टिकट {ticket_id} हमारी लाइव मानव सहायता टीम के लिए प्राथमिकता पर दर्ज कर दिया गया है।",
            "es": f"¡Estás conectado! El ticket {ticket_id} ha sido priorizado para nuestro equipo de soporte humano en vivo.",
        }

        return {
            "status": "escalated",
            "ticket_id": ticket_id,
            "message": confirmations.get(language, confirmations["en"]),
            "assigned_agent": "Tier-2 Human Specialist",
        }
    except Exception as e:
        logger.error("escalate_to_human_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to create human escalation: {str(e)}")


@router.post("/chat/stream")
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["chat_stream"][0])
async def chat_stream(
    request: Request,
    chat_request: ChatRequest,
    session: Session = Depends(get_current_session),
):
    """Process a chat request using LangGraph with streaming response.

    Args:
        request: The FastAPI request object for rate limiting.
        chat_request: The chat request containing messages.
        session: The current session from the auth token.

    Returns:
        StreamingResponse: A streaming response of the chat completion.

    Raises:
        HTTPException: If there's an error processing the request.
    """
    try:
        logger.info(
            "stream_chat_request_received",
            session_id=session.id,
            message_count=len(chat_request.messages),
        )

        async def event_generator():
            """Generate streaming events.

            Yields:
                str: Server-sent events in JSON format.

            Raises:
                Exception: If there's an error during streaming.
            """
            try:
                full_response = ""
                with llm_stream_duration_seconds.labels(model=agent.llm_service.get_llm().get_name()).time():
                    async for chunk in agent.get_stream_response(
                        chat_request.messages, session.id, user_id=session.user_id
                    ):
                        full_response += chunk
                        response = StreamResponse(content=chunk, done=False)
                        yield f"data: {json.dumps(response.model_dump())}\n\n"

                # Send final message indicating completion
                final_response = StreamResponse(content="", done=True)
                yield f"data: {json.dumps(final_response.model_dump())}\n\n"

            except Exception as e:
                logger.error(
                    "stream_chat_request_failed",
                    session_id=session.id,
                    error=str(e),
                    exc_info=True,
                )
                error_response = StreamResponse(content=str(e), done=True)
                yield f"data: {json.dumps(error_response.model_dump())}\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    except Exception as e:
        logger.error(
            "stream_chat_request_failed",
            session_id=session.id,
            error=str(e),
            exc_info=True,
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/messages", response_model=ChatResponse)
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["messages"][0])
async def get_session_messages(
    request: Request,
    session: Session = Depends(get_current_session),
):
    """Get all messages for a session.

    Args:
        request: The FastAPI request object for rate limiting.
        session: The current session from the auth token.

    Returns:
        ChatResponse: All messages in the session.

    Raises:
        HTTPException: If there's an error retrieving the messages.
    """
    try:
        messages = await agent.get_chat_history(session.id)
        return ChatResponse(messages=messages)
    except Exception as e:
        logger.error("get_messages_failed", session_id=session.id, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/messages")
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["messages"][0])
async def clear_chat_history(
    request: Request,
    session: Session = Depends(get_current_session),
):
    """Clear all messages for a session.

    Args:
        request: The FastAPI request object for rate limiting.
        session: The current session from the auth token.

    Returns:
        dict: A message indicating the chat history was cleared.
    """
    try:
        await agent.clear_chat_history(session.id)
        return {"message": "Chat history cleared successfully"}
    except Exception as e:
        logger.error("clear_chat_history_failed", session_id=session.id, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/tts")
async def generate_jarvis_speech(
    request: Request,
    tts_req: TTSRequest,
):
    """Generate authentic Iron Man JARVIS neural voice audio stream.
    Powered by Microsoft Neural en-GB-RyanNeural (Paul Bettany acoustic model).
    """
    clean_text = tts_req.text.strip()
    clean_text = re.sub(r"!\[.*?\]\(.*?\)", "", clean_text)
    clean_text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", clean_text)
    clean_text = re.sub(r"[#*`_~>]", "", clean_text)
    clean_text = re.sub(r"https?://\S+", "", clean_text).strip()

    if not clean_text:
        raise HTTPException(status_code=400, detail="Empty text content for speech synthesis")

    if len(clean_text) > 3000:
        clean_text = clean_text[:3000]

    try:
        communicate = edge_tts.Communicate(
            clean_text,
            voice=tts_req.voice or "en-GB-RyanNeural",
            rate=tts_req.rate or "+2%",
            pitch=tts_req.pitch or "+0Hz",
        )

        # Buffer first so an upstream TTS outage returns a clean 503
        # instead of a broken half-stream.
        audio = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio.extend(chunk["data"])
        if not audio:
            raise HTTPException(status_code=503, detail="TTS provider returned no audio")

        return StreamingResponse(
            iter([bytes(audio)]),
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": "inline; filename=jarvis_speech.mp3",
                "Cache-Control": "no-cache",
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("jarvis_tts_failed", error=str(e), exc_info=True)
        raise HTTPException(status_code=503, detail="TTS provider unavailable; try again later")

