from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse

from app.core.security import get_current_user
from app.services.document_service import document_service
from app.services.ai_service import ai_service
from app.models.schemas import (
    DocumentDetail,
    DocumentList,
    SummaryResponse,
    TimestampsResponse,
    TimestampEntry,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentDetail, status_code=202)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    current_user=Depends(get_current_user),
):
    """
    Upload a PDF, audio, or video file.
    Returns immediately (status=processing); poll /documents/{id} to check readiness.
    """
    try:
        doc = await document_service.upload_and_process(
            upload=file,
            user_id=str(current_user["_id"]),
            background_tasks=background_tasks,
        )
        return doc
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/", response_model=DocumentList)
async def list_documents(
    page: int = 1,
    limit: int = 20,
    current_user=Depends(get_current_user),
):
    return await document_service.list_documents(
        user_id=str(current_user["_id"]),
        page=page,
        limit=limit,
    )


@router.get("/{doc_id}", response_model=DocumentDetail)
async def get_document(doc_id: str, current_user=Depends(get_current_user)):
    doc = await document_service.get_document(doc_id, str(current_user["_id"]))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/{doc_id}", status_code=204)
async def delete_document(doc_id: str, current_user=Depends(get_current_user)):
    deleted = await document_service.delete_document(doc_id, str(current_user["_id"]))
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")


@router.get("/{doc_id}/summary", response_model=SummaryResponse)
async def get_summary(doc_id: str, current_user=Depends(get_current_user)):
    """Return the pre-generated summary for a document."""
    doc = await document_service.get_document(doc_id, str(current_user["_id"]))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.status != "ready":
        raise HTTPException(status_code=425, detail="Document still processing")
    if not doc.summary:
        raise HTTPException(status_code=404, detail="No summary available")
    return SummaryResponse(
        document_id=doc_id,
        filename=doc.filename,
        summary=doc.summary,
        key_topics=[],
        word_count=len((doc.transcript or doc.summary or "").split()),
    )


@router.get("/{doc_id}/timestamps", response_model=TimestampsResponse)
async def get_timestamps(doc_id: str, current_user=Depends(get_current_user)):
    """Return topic timestamps extracted from an audio/video file."""
    doc = await document_service.get_document(doc_id, str(current_user["_id"]))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.file_type == "pdf":
        raise HTTPException(status_code=400, detail="Timestamps only available for audio/video")
    if doc.status != "ready":
        raise HTTPException(status_code=425, detail="Document still processing")

    entries = []
    for t in (doc.topics or []):
        entries.append(TimestampEntry(
            topic=t.get("topic", ""),
            timestamp_seconds=t.get("timestamp_seconds", 0),
            timestamp_formatted=t.get("timestamp_formatted", "00:00:00"),
            duration_seconds=t.get("duration_seconds"),
            excerpt=t.get("excerpt", ""),
        ))

    return TimestampsResponse(
        document_id=doc_id,
        filename=doc.filename,
        entries=entries,
    )


@router.get("/{doc_id}/file")
async def serve_file(doc_id: str, current_user=Depends(get_current_user)):
    """Stream the raw file so the frontend can play audio/video."""
    doc = await document_service.get_document(doc_id, str(current_user["_id"]))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    from app.core.database import get_database
    from bson import ObjectId
    db = get_database()
    raw = await db.documents.find_one(
        {"_id": ObjectId(doc_id)}, {"file_path": 1}
    )
    if not raw or not raw.get("file_path"):
        raise HTTPException(status_code=404, detail="File not found on disk")
    import os
    if not os.path.exists(raw["file_path"]):
        raise HTTPException(status_code=404, detail="File not found on disk")
    return FileResponse(raw["file_path"])
