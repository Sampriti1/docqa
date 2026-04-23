import asyncio
import traceback
from bson import ObjectId
from datetime import datetime

async def main():
    from app.core.database import connect_db, get_database
    from app.services.file_service import FileService
    from app.services.ai_service import ai_service
    await connect_db()
    db = get_database()
    docs = await db.documents.find({}).to_list(100)
    print("Found", len(docs), "docs")
    for doc in docs:
        doc_id = str(doc["_id"])
        name = doc["filename"]
        path = doc.get("file_path", "")
        print("Processing:", name)
        try:
            fs = FileService()
            text, pages = fs.extract_pdf(path)
            print("Extracted chars:", len(text))
            chunks = fs.chunk_text(text)
            count = await ai_service.embed_and_store(doc_id, chunks)
            print("Embedded:", count)
            try:
                s = await ai_service.summarize(text, name)
                upd = {"status": "ready", "chunk_count": count, "page_count": pages, "summary": s["summary"], "key_topics": s["key_topics"], "updated_at": datetime.utcnow()}
            except Exception as se:
                print("Summary failed:", se)
                upd = {"status": "ready", "chunk_count": count, "page_count": pages, "updated_at": datetime.utcnow()}
            await db.documents.update_one({"_id": ObjectId(doc_id)}, {"$set": upd})
            print("READY!")
        except Exception as e:
            print("ERROR:", e)
            traceback.print_exc()

asyncio.run(main())