import os
from datetime import datetime

from fastapi import UploadFile, BackgroundTasks
from bson import ObjectId

from app.core.config import settings
from app.core.database import get_database
from app.services.file_service import FileService
from app.services.ai_service import ai_service
from app.models.schemas import DocumentDetail


class DocumentService:
    def __init__(self):
        self.fs = FileService()

    async def upload_and_process(
        self,
        upload: UploadFile,
        user_id: str,
        background_tasks: BackgroundTasks = None,
    ) -> DocumentDetail:
        db = get_database()
        content = await upload.read()
        size_bytes = len(content)
        await upload.seek(0)

        file_type, ext = self.fs.validate_file(upload.filename, size_bytes)
        doc_id = str(ObjectId())

        save_path = os.path.join(settings.UPLOAD_DIR, doc_id, upload.filename)
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        import aiofiles
        async with aiofiles.open(save_path, "wb") as f:
            await f.write(content)

        now = datetime.utcnow()
        doc_record = {
            "_id": ObjectId(doc_id),
            "filename": upload.filename,
            "file_type": file_type,
            "file_path": save_path,
            "status": "processing",
            "size_bytes": size_bytes,
            "user_id": user_id,
            "created_at": now,
            "updated_at": now,
            "chunk_count": 0,
            "summary": None,
            "transcript": None,
            "annotated_transcript": None,
            "topics": None,
            "duration_seconds": None,
            "page_count": None,
        }
        await db.documents.insert_one(doc_record)
        await self._process_document(doc_id, save_path, file_type)

        return DocumentDetail(
            id=doc_id,
            filename=upload.filename,
            file_type=file_type,
            status="ready",
            created_at=now,
            size_bytes=size_bytes,
        )

    async def _process_document(self, doc_id: str, file_path: str, file_type: str):
        db = get_database()
        update = {}
        try:
            print(f"[{doc_id}] Starting processing...")
            update["updated_at"] = datetime.utcnow()

            if file_type == "pdf":
                text, page_count = self.fs.extract_pdf(file_path)
                update["page_count"] = page_count
                print(f"[{doc_id}] PDF extracted: {len(text)} chars")

            elif file_type in ("audio", "video"):
                result = await self.fs.transcribe(file_path, settings.OPENAI_API_KEY)
                text = result["annotated_text"]
                update["transcript"] = result["text"]
                update["annotated_transcript"] = result["annotated_text"]
                update["duration_seconds"] = result["duration"]
                try:
                    topics = await ai_service.extract_topics(text, "")
                    update["topics"] = topics
                except Exception as te:
                    print(f"[{doc_id}] Topics failed: {te}")
                    update["topics"] = []
            else:
                raise ValueError(f"Unknown file_type: {file_type}")

            chunks = self.fs.chunk_text(text)
            print(f"[{doc_id}] Chunks: {len(chunks)}")
            chunk_count = await ai_service.embed_and_store(doc_id, chunks)
            update["chunk_count"] = chunk_count
            print(f"[{doc_id}] Embedded: {chunk_count}")

            try:
                summary_data = await ai_service.summarize(text, file_path.split("/")[-1])
                update["summary"] = summary_data["summary"]
                update["key_topics"] = summary_data["key_topics"]
                print(f"[{doc_id}] Summary done")
            except Exception as se:
                print(f"[{doc_id}] Summary failed: {se}")
                update["summary"] = "Summary not available"
                update["key_topics"] = []

            update["status"] = "ready"
            print(f"[{doc_id}] READY!")

        except Exception as e:
            import traceback
            print(f"[{doc_id}] FATAL ERROR: {e}")
            traceback.print_exc()
            update["status"] = "error"
            update["error_message"] = str(e)
            update["updated_at"] = datetime.utcnow()

        await db.documents.update_one(
            {"_id": ObjectId(doc_id)},
            {"$set": update},
        )

    async def get_document(self, doc_id: str, user_id: str = None) -> DocumentDetail:
        db = get_database()
        query = {"_id": ObjectId(doc_id)}
        if user_id:
            query["user_id"] = user_id
        doc = await db.documents.find_one(query)
        if not doc:
            return None
        return self._to_schema(doc)

    async def list_documents(self, user_id: str, page: int = 1, limit: int = 20) -> dict:
        db = get_database()
        query = {"user_id": user_id}
        total = await db.documents.count_documents(query)
        cursor = db.documents.find(query).skip((page - 1) * limit).limit(limit).sort("created_at", -1)
        docs = [self._to_schema(d) async for d in cursor]
        return {"documents": docs, "total": total}

    async def delete_document(self, doc_id: str, user_id: str) -> bool:
        db = get_database()
        result = await db.documents.delete_one({"_id": ObjectId(doc_id), "user_id": user_id})
        if result.deleted_count:
            doc_dir = os.path.join(settings.UPLOAD_DIR, doc_id)
            import shutil
            shutil.rmtree(doc_dir, ignore_errors=True)
            for suffix in (".faiss", ".chunks"):
                p = os.path.join(settings.FAISS_INDEX_PATH, doc_id + suffix)
                if os.path.exists(p):
                    os.unlink(p)
            return True
        return False

    @staticmethod
    def _to_schema(doc: dict) -> DocumentDetail:
        return DocumentDetail(
            id=str(doc["_id"]),
            filename=doc["filename"],
            file_type=doc["file_type"],
            status=doc["status"],
            created_at=doc["created_at"],
            size_bytes=doc["size_bytes"],
            summary=doc.get("summary"),
            transcript=doc.get("transcript"),
            topics=doc.get("topics"),
            chunk_count=doc.get("chunk_count"),
            duration_seconds=doc.get("duration_seconds"),
            page_count=doc.get("page_count"),
            user_id=doc.get("user_id"),
        )


document_service = DocumentService()
