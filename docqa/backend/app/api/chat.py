"""
Chat router — the heart of the user-facing feature.

Two endpoints:
  POST /chat         — standard JSON response (non-streaming)
  POST /chat/stream  — Server-Sent Events (SSE) for real-time streaming tokens

Session management: each chat session stores conversation history in MongoDB
so the LLM has memory of the current conversation.
"""
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from bson import ObjectId

from app.core.security import get_current_user
from app.core.database import get_database
from app.services.ai_service import ai_service
from app.services.cache_service import CacheService, get_redis
from app.services.document_service import document_service
from app.models.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


async def _get_session_history(db, session_id: str, user_id: str) -> list[dict]:
    """Retrieve existing conversation turns for this session."""
    session = await db.sessions.find_one({"_id": session_id, "user_id": user_id})
    if session:
        return session.get("history", [])
    return []


async def _save_turn(db, session_id: str, user_id: str, question: str, answer: str, sources: list):
    """Upsert the session document with the new Q&A turn."""
    now = datetime.utcnow()
    await db.sessions.update_one(
        {"_id": session_id},
        {
            "$setOnInsert": {"user_id": user_id, "created_at": now},
            "$set": {"updated_at": now},
            "$push": {
                "history": {
                    "$each": [
                        {"role": "user", "content": question, "ts": now},
                        {"role": "assistant", "content": answer, "sources": sources, "ts": now},
                    ]
                }
            },
        },
        upsert=True,
    )


def _format_sources(chunks: list[dict]) -> list[dict]:
    return [
        {
            "doc_id": c.get("doc_id", ""),
            "chunk_text": c.get("text", "")[:300],
            "score": round(c.get("score", 0), 4),
            "timestamp_seconds": c.get("timestamp_seconds"),
            "timestamp_formatted": c.get("timestamp_formatted"),
        }
        for c in chunks
    ]


@router.post("/", response_model=ChatResponse)
async def chat(payload: ChatRequest, current_user=Depends(get_current_user)):
    """Standard (non-streaming) Q&A endpoint."""
    db = get_database()
    user_id = str(current_user["_id"])
    session_id = payload.session_id or str(uuid.uuid4())

    redis = await get_redis()
    cache = CacheService(redis)

    # Rate limiting
    allowed, remaining = await cache.check_rate_limit(user_id)
    if not allowed:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # Check cache
    cache_key = CacheService.make_key("chat", user_id, payload.question, str(payload.document_ids))
    cached = await cache.get(cache_key)
    if cached:
        return ChatResponse(**cached)

    # Validate doc_ids belong to user
    doc_ids = payload.document_ids
    if doc_ids:
        for did in doc_ids:
            doc = await document_service.get_document(did, user_id)
            if not doc:
                raise HTTPException(status_code=404, detail=f"Document {did} not found")
            if doc.status != "ready":
                raise HTTPException(status_code=425, detail=f"Document {did} still processing")

    # Semantic search
    chunks = await ai_service.search(payload.question, doc_ids)
    if not chunks:
        raise HTTPException(status_code=404, detail="No relevant content found. Try uploading documents first.")

    # Get session history for context
    history = await _get_session_history(db, session_id, user_id)

    # LLM answer
    answer = await ai_service.answer(payload.question, chunks, history)
    sources = _format_sources(chunks)

    # Persist conversation
    await _save_turn(db, session_id, user_id, payload.question, answer, sources)

    result = ChatResponse(
        answer=answer,
        sources=sources,
        session_id=session_id,
    )
    await cache.set(cache_key, result.model_dump())
    return result


@router.post("/stream")
async def chat_stream(payload: ChatRequest, current_user=Depends(get_current_user)):
    """
    Server-Sent Events streaming endpoint.
    Frontend receives tokens in real time as the LLM generates them.
    """
    db = get_database()
    user_id = str(current_user["_id"])
    session_id = payload.session_id or str(uuid.uuid4())

    # Validate & search
    doc_ids = payload.document_ids
    chunks = await ai_service.search(payload.question, doc_ids)
    if not chunks:
        async def error_gen():
            yield "data: {\"error\": \"No relevant content found\"}\n\n"
        return StreamingResponse(error_gen(), media_type="text/event-stream")

    history = await _get_session_history(db, session_id, user_id)

    async def event_stream():
        full_answer = ""
        sources = _format_sources(chunks)

        # Send sources first so the client can display citations immediately
        import json
        yield f"data: {json.dumps({'type': 'sources', 'sources': sources, 'session_id': session_id})}\n\n"

        # Stream LLM tokens
        async for token in ai_service.answer_stream(payload.question, chunks, history):
            full_answer += token
            yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

        # Signal end of stream
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

        # Persist in background (fire and forget)
        await _save_turn(db, session_id, user_id, payload.question, full_answer, sources)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Disables nginx buffering for SSE
        },
    )


@router.get("/sessions")
async def list_sessions(current_user=Depends(get_current_user)):
    db = get_database()
    user_id = str(current_user["_id"])
    cursor = db.sessions.find({"user_id": user_id}).sort("updated_at", -1).limit(20)
    sessions = []
    async for s in cursor:
        sessions.append({
            "session_id": s["_id"],
            "created_at": s.get("created_at"),
            "updated_at": s.get("updated_at"),
            "message_count": len(s.get("history", [])),
        })
    return {"sessions": sessions}


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: str, current_user=Depends(get_current_user)):
    db = get_database()
    user_id = str(current_user["_id"])
    result = await db.sessions.delete_one({"_id": session_id, "user_id": user_id})
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="Session not found")
