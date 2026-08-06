"""
Seed script for the WhatsApp-style Quiz App.

Populates:
  - 50 users
  - 3 exams
  - 10 subjects (spread across exams)
  - 30 chapters (spread across subjects)
  - 500 questions (spread across chapters, 4 options each)

It also generates SYNTHETIC HISTORICAL EVENTS (quizzes + question_events)
so the analytics endpoints (Learning Velocity, Fatigue, Question Difficulty)
have meaningful data immediately after seeding, without requiring you to
manually play through quizzes first. Each simulated user is given a
randomized "skill" and "fatigue tendency" so the analytics show realistic
variation instead of flat numbers.

Run with:  python scripts/seed.py
"""

import asyncio
import os
import random
import sys
from datetime import datetime, timedelta, timezone

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from faker import Faker
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

fake = Faker()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "quiz_app")

N_USERS = 50
N_EXAMS = 3
N_SUBJECTS = 10
N_CHAPTERS = 30
N_QUESTIONS = 500
QUIZZES_PER_USER = (2, 5)  # random range of historical quizzes per user
QUESTIONS_PER_QUIZ = (8, 15)

EXAM_NAMES = ["JEE Main", "NEET", "CAT"]
SUBJECT_POOL = {
    "JEE Main": ["Physics", "Chemistry", "Mathematics"],
    "NEET": ["Biology", "Physics", "Chemistry"],
    "CAT": ["Quantitative Ability", "Verbal Ability", "Data Interpretation", "Logical Reasoning"],
}


async def main():
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DB_NAME]

    print(f"Connecting to {MONGO_URI}, database '{DB_NAME}'")
    print("Dropping existing collections...")
    for col in ["users", "exams", "subjects", "chapters", "questions", "quizzes", "question_events"]:
        await db[col].delete_many({})

    # ---------------- Users ----------------
    users = [{"name": fake.name(), "email": fake.unique.email()} for _ in range(N_USERS)]
    res = await db["users"].insert_many(users)
    user_ids = [str(i) for i in res.inserted_ids]
    print(f"Inserted {len(user_ids)} users")

    # ---------------- Exams ----------------
    exams = [{"name": name, "description": f"{name} preparation track"} for name in EXAM_NAMES[:N_EXAMS]]
    res = await db["exams"].insert_many(exams)
    exam_ids = [str(i) for i in res.inserted_ids]
    exam_id_by_name = {exams[i]["name"]: exam_ids[i] for i in range(len(exams))}
    print(f"Inserted {len(exam_ids)} exams")

    # ---------------- Subjects ----------------
    subject_docs = []
    subject_names_cycle = []
    for exam_name in EXAM_NAMES[:N_EXAMS]:
        for subj_name in SUBJECT_POOL[exam_name]:
            subject_names_cycle.append((exam_name, subj_name))

    # trim/pad to exactly N_SUBJECTS
    while len(subject_names_cycle) < N_SUBJECTS:
        exam_name = random.choice(EXAM_NAMES[:N_EXAMS])
        subj_name = random.choice(SUBJECT_POOL[exam_name]) + " II"
        subject_names_cycle.append((exam_name, subj_name))
    subject_names_cycle = subject_names_cycle[:N_SUBJECTS]

    for exam_name, subj_name in subject_names_cycle:
        subject_docs.append({"name": subj_name, "exam_id": exam_id_by_name[exam_name]})
    res = await db["subjects"].insert_many(subject_docs)
    subject_ids = [str(i) for i in res.inserted_ids]
    for i, sid in enumerate(subject_ids):
        subject_docs[i]["_id"] = sid
    print(f"Inserted {len(subject_ids)} subjects")

    # ---------------- Chapters ----------------
    chapter_docs = []
    for i in range(N_CHAPTERS):
        subj = subject_docs[i % len(subject_docs)]
        chapter_docs.append(
            {
                "name": f"{subj['name']} - Chapter {i // len(subject_docs) + 1}: {fake.word().capitalize()}",
                "subject_id": subj["_id"],
                "exam_id": subj["exam_id"],
            }
        )
    res = await db["chapters"].insert_many(chapter_docs)
    chapter_ids = [str(i) for i in res.inserted_ids]
    for i, cid in enumerate(chapter_ids):
        chapter_docs[i]["_id"] = cid
    print(f"Inserted {len(chapter_ids)} chapters")

    # ---------------- Questions ----------------
    question_docs = []
    for i in range(N_QUESTIONS):
        chap = chapter_docs[i % len(chapter_docs)]
        options = [
            {"key": "A", "text": fake.sentence(nb_words=4)},
            {"key": "B", "text": fake.sentence(nb_words=4)},
            {"key": "C", "text": fake.sentence(nb_words=4)},
            {"key": "D", "text": fake.sentence(nb_words=4)},
        ]
        correct = random.choice(["A", "B", "C", "D"])
        question_docs.append(
            {
                "text": f"{fake.sentence(nb_words=10)}?",
                "options": options,
                "correct_option": correct,
                "chapter_id": chap["_id"],
                "subject_id": chap["subject_id"],
                "exam_id": chap["exam_id"],
                # implicit difficulty used only to bias synthetic simulation, not exposed via API
                "_sim_base_difficulty": random.uniform(0.15, 0.85),
            }
        )
    res = await db["questions"].insert_many(question_docs)
    question_ids = [str(i) for i in res.inserted_ids]
    for i, qid in enumerate(question_ids):
        question_docs[i]["_id"] = qid
    print(f"Inserted {len(question_ids)} questions")

    # strip the internal sim-only field from the persisted documents used by the app,
    # but keep an in-memory map for the simulator below
    difficulty_by_qid = {q["_id"]: q["_sim_base_difficulty"] for q in question_docs}
    await db["questions"].update_many({}, {"$unset": {"_sim_base_difficulty": ""}})

    # group questions by chapter for quiz simulation
    questions_by_chapter = {}
    for q in question_docs:
        questions_by_chapter.setdefault(q["chapter_id"], []).append(q)

    # ---------------- Synthetic quiz history + events ----------------
    print("Simulating historical quiz attempts for analytics...")
    quiz_docs = []
    event_docs = []
    now = datetime.now(timezone.utc)

    for uid in user_ids:
        skill = random.uniform(0.35, 0.95)  # higher = more accurate & faster
        fatigue_tendency = random.uniform(0.0, 1.0)  # higher = degrades more over a quiz
        n_quizzes = random.randint(*QUIZZES_PER_USER)

        for _ in range(n_quizzes):
            chap = random.choice(chapter_docs)
            pool = questions_by_chapter.get(chap["_id"], [])
            if not pool:
                continue
            n_q = min(random.randint(*QUESTIONS_PER_QUIZ), len(pool))
            quiz_questions = random.sample(pool, n_q)

            started_at = now - timedelta(days=random.randint(0, 45), hours=random.randint(0, 23))
            quiz_doc = {
                "user_id": uid,
                "exam_id": chap["exam_id"],
                "subject_id": chap["subject_id"],
                "chapter_id": chap["_id"],
                "question_ids": [q["_id"] for q in quiz_questions],
                "current_index": n_q,
                "status": "completed",
                "created_at": started_at,
                "completed_at": started_at + timedelta(minutes=n_q),
                "current_question_shown_at": started_at,
            }
            quiz_docs.append(quiz_doc)
            quiz_id_placeholder = quiz_doc  # will fix _id after insert

            t = started_at
            for idx, q in enumerate(quiz_questions):
                base_difficulty = difficulty_by_qid.get(q["_id"], 0.5)

                # fatigue increases as question_index grows, scaled by user's fatigue_tendency
                progress_ratio = idx / max(n_q - 1, 1)
                fatigue_penalty = fatigue_tendency * progress_ratio * 0.35

                correct_prob = max(0.05, min(0.97, skill - base_difficulty * 0.5 - fatigue_penalty))
                is_correct = random.random() < correct_prob

                base_time_ms = 4000 + base_difficulty * 9000
                skill_speed_factor = (1.2 - skill)  # lower skill -> slower
                fatigue_time_add = fatigue_tendency * progress_ratio * 4000
                response_time = max(
                    1200,
                    int(random.gauss(base_time_ms * skill_speed_factor + fatigue_time_add, 1500)),
                )

                shown_at = t
                submitted_at = shown_at + timedelta(milliseconds=response_time)
                t = submitted_at + timedelta(seconds=random.randint(1, 5))

                selected = q["correct_option"] if is_correct else random.choice(
                    [o["key"] for o in q["options"] if o["key"] != q["correct_option"]]
                )

                event_docs.append(
                    {
                        "user_id": uid,
                        "quiz_id": None,  # patched after quiz insert below
                        "question_id": q["_id"],
                        "exam_id": chap["exam_id"],
                        "subject_id": chap["subject_id"],
                        "chapter_id": chap["_id"],
                        "question_index": idx,
                        "question_shown_at": shown_at,
                        "answer_submitted_at": submitted_at,
                        "response_duration_ms": response_time,
                        "selected_option": selected,
                        "correct_option": q["correct_option"],
                        "is_correct": is_correct,
                        "_quiz_ref": id(quiz_doc),  # temp local ref to patch quiz_id
                    }
                )

    # Insert quizzes one by one to capture generated _ids, then patch matching events.
    # (Batched for reasonable performance while keeping correctness simple.)
    ref_to_quiz_id = {}
    if quiz_docs:
        quiz_refs = [id(qd) for qd in quiz_docs]
        res = await db["quizzes"].insert_many(quiz_docs)
        for ref, inserted_id in zip(quiz_refs, res.inserted_ids):
            ref_to_quiz_id[ref] = str(inserted_id)

    for ev in event_docs:
        ev["quiz_id"] = ref_to_quiz_id.get(ev.pop("_quiz_ref"))

    if event_docs:
        await db["question_events"].insert_many(event_docs)

    print(f"Inserted {len(quiz_docs)} historical quizzes and {len(event_docs)} question events")
    print("Seeding complete.")

    client.close()


if __name__ == "__main__":
    asyncio.run(main())
