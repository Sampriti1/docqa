from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorGridFSBucket
from app.core.config import settings

_client: AsyncIOMotorClient = None


def get_client() -> AsyncIOMotorClient:
    return _client


async def connect_db():
    global _client
    _client = AsyncIOMotorClient(settings.MONGODB_URL)
    # Ping to confirm connection
    await _client.admin.command("ping")
    print(f"✅ Connected to MongoDB at {settings.MONGODB_URL}")


async def close_db():
    global _client
    if _client:
        _client.close()
        print("🔌 MongoDB connection closed")


def get_database():
    return _client[settings.MONGODB_DB]


def get_gridfs() -> AsyncIOMotorGridFSBucket:
    """GridFS for storing large files (PDFs, audio, video)"""
    return AsyncIOMotorGridFSBucket(get_database())
