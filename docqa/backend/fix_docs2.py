import asyncio
import traceback
from app.core.database import connect_db, get_database
from app.services.file_service import FileService

async def fix():
    await connect_db()
    db = get_database()
    docs = await db.documents.find({'status': 'processing'}).to_list(100)
    print(f'Found {len(docs)} documents')
    for doc in docs:
        print(f'File path: {doc.get("file_path")}')
        try:
            fs = FileService()
            text, pages = fs.extract_pdf(doc.get('file_path', ''))
            print(f'Extracted {len(text)} chars, {pages} pages')
        except Exception as e:
            print(f'ERROR: {e}')
            traceback.print_exc()

asyncio.run(fix())