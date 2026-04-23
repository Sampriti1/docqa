import asyncio
import traceback
from bson import ObjectId
from app.core.database import connect_db, get_database
from app.services.file_service import FileService
from app.services.ai_service import ai_service
from datetime import datetime

async def fix():
    await connect_db()
    db = get_database()
    docs = await db.documents.find({'status': 'processing'}).to_list(100)
    print(f'Found {len(docs)} documents to process')

    for doc in docs:
        doc_id = str(doc['_id'])
        file_path = doc.get('file_path', '')
        filename = doc.get('filename', '')
        print(f'\nProcessing: {filename}')

        try:
            fs = FileService()
            text, page_count = fs.extract_pdf(file_path)
            print(f'  Extracted: {len(text)} chars, {page_count} pages')

            chunks = fs.chunk_text(text)
            print(f'  Chunks: {len(chunks)}')

            chunk_count = await ai_service.embed_and_store(doc_id, chunks)
            print(f'  Embedded: {chunk_count} chunks')

            summary_data = await ai_service.summarize(text, filename)
            print(f'  Summary generated')

            await db.documents.update_one(
                {'_id': ObjectId(doc_id)},
                {'$set': {
                    'status': 'ready',
                    'chunk_count': chunk_count,
                    'page_count': page_count,
                    'summary': summary_data['summary'],
                    'key_topics': summary_data['key_topics'],
                    'updated_at': datetime.utcnow(),
                }}
            )
            print(f'  Status: ready')

        except Exception as e:
            print(f'  ERROR: {e}')
            traceback.print_exc()
            await db.documents.update_one(
                {'_id': ObjectId(doc_id)},
                {'$set': {
                    'status': 'error',
                    'error_message': str(e),
                    'updated_at': datetime.utcnow(),
                }}
            )

    print('\nAll done!')

asyncio.run(fix())