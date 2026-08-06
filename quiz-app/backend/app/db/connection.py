import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "quiz_app")

client: AsyncIOMotorClient = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]

# Collections
users_col = db["users"]
exams_col = db["exams"]
subjects_col = db["subjects"]
chapters_col = db["chapters"]
questions_col = db["questions"]
quizzes_col = db["quizzes"]
events_col = db["question_events"]


async def create_indexes():
    """Create indexes required for query performance and analytics aggregations."""
    await subjects_col.create_index("exam_id")
    await chapters_col.create_index("subject_id")
    await chapters_col.create_index("exam_id")
    await questions_col.create_index("chapter_id")
    await questions_col.create_index("subject_id")
    await questions_col.create_index("exam_id")

    await quizzes_col.create_index("user_id")
    await quizzes_col.create_index("chapter_id")
    await quizzes_col.create_index([("user_id", 1), ("created_at", -1)])

    # Event tracking indexes — these back every analytics aggregation
    await events_col.create_index("user_id")
    await events_col.create_index("question_id")
    await events_col.create_index("quiz_id")
    await events_col.create_index([("quiz_id", 1), ("question_index", 1)])
    await events_col.create_index([("user_id", 1), ("submitted_at", -1)])
    await events_col.create_index("chapter_id")
    await events_col.create_index("subject_id")
    await events_col.create_index("exam_id")
