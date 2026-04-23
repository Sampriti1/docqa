import asyncio
import traceback
from bson import ObjectId
from datetime import datetime

async def main():
    from app.core.database import connect_db, get_database
    await connect_db()
    print("Connected!")
    
    db = get_database()
    count = await db.documents.count_documents({})
    print(f"Total documents: {count}")
    
    docs = await db.documents.find({}).to_list(100)
    for d in docs:
        print(f"  - {d['filename']} | {d['status']}")

if __name__ == "__main__":
    asyncio.run(main())