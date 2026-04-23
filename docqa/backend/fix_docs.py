import asyncio
from app.core.database import connect_db, get_database
from app.services.document_service import document_service

async def fix():
    await connect_db()
    db = get_database()
    docs = await db.documents.find({'status': 'processing'}).to_list(100)
    print(f'Found {len(docs)} stuck documents')
    for doc in docs:
        doc_id = str(doc['_id'])
        file_path = doc.get('file_path', '')
        file_type = doc.get('file_type', 'pdf')
        name = doc.get('filename', '')
        print(f'Processing: {name}')
        await document_service._process_document(doc_id, file_path, file_type)
        print(f'Done: {name}')
    print('All done!')

asyncio.run(fix())