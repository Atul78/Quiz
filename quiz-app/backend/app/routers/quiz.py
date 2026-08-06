import random
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from bson import ObjectId

from app.db.connection import quizzes_col, questions_col, events_col
from app.models.schemas import StartQuizRequest, AnswerSubmitRequest

router = APIRouter(tags=["quiz"])


def _now():
    return datetime.now(timezone.utc)


@router.post("/quiz/start")
async def start_quiz(payload: StartQuizRequest):
    pool = await questions_col.find({"chapter_id": payload.chapter_id}).to_list(length=1000)
    if not pool:
        raise HTTPException(status_code=404, detail="No questions found for this chapter")

    random.shuffle(pool)
    selected = pool[: payload.num_questions]
    question_ids = [str(q["_id"]) for q in selected]

    quiz_doc = {
        "user_id": payload.user_id,
        "exam_id": payload.exam_id,
        "subject_id": payload.subject_id,
        "chapter_id": payload.chapter_id,
        "question_ids": question_ids,
        "current_index": 0,
        "status": "in_progress",
        "created_at": _now(),
        "completed_at": None,
        "current_question_shown_at": _now(),
    }
    result = await quizzes_col.insert_one(quiz_doc)
    quiz_id = str(result.inserted_id)

    # mark shown time for first question
    await quizzes_col.update_one(
        {"_id": result.inserted_id}, {"$set": {"current_question_shown_at": _now()}}
    )

    return await _get_current_question(quiz_id)


async def _get_current_question(quiz_id: str):
    quiz = await quizzes_col.find_one({"_id": ObjectId(quiz_id)})
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    if quiz["status"] == "completed":
        raise HTTPException(status_code=400, detail="Quiz already completed")

    idx = quiz["current_index"]
    q_id = quiz["question_ids"][idx]
    question = await questions_col.find_one({"_id": ObjectId(q_id)})

    # refresh shown_at for this question if not already set for this index
    await quizzes_col.update_one(
        {"_id": ObjectId(quiz_id)}, {"$set": {"current_question_shown_at": _now()}}
    )

    return {
        "quiz_id": quiz_id,
        "question_index": idx,
        "total_questions": len(quiz["question_ids"]),
        "question": {
            "id": str(question["_id"]),
            "text": question["text"],
            "options": question["options"],
        },
        "question_shown_at": _now().isoformat(),
    }


@router.get("/quiz/{quiz_id}/current")
async def get_current_question(quiz_id: str):
    return await _get_current_question(quiz_id)


@router.post("/quiz/answer")
async def submit_answer(payload: AnswerSubmitRequest):
    quiz = await quizzes_col.find_one({"_id": ObjectId(payload.quiz_id)})
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    if quiz["status"] == "completed":
        raise HTTPException(status_code=400, detail="Quiz already completed")

    idx = quiz["current_index"]
    expected_q_id = quiz["question_ids"][idx]
    if expected_q_id != payload.question_id:
        raise HTTPException(status_code=400, detail="This is not the current question (no revisits allowed)")

    question = await questions_col.find_one({"_id": ObjectId(payload.question_id)})
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    submitted_at = _now()
    shown_at = payload.question_shown_at
    if shown_at.tzinfo is None:
        shown_at = shown_at.replace(tzinfo=timezone.utc)
    response_duration_ms = int((submitted_at - shown_at).total_seconds() * 1000)
    response_duration_ms = max(response_duration_ms, 0)

    is_correct = payload.selected_option == question["correct_option"]

    # Event tracking — every question attempt captured here
    await events_col.insert_one(
        {
            "user_id": quiz["user_id"],
            "quiz_id": payload.quiz_id,
            "question_id": payload.question_id,
            "exam_id": quiz["exam_id"],
            "subject_id": quiz["subject_id"],
            "chapter_id": quiz["chapter_id"],
            "question_index": idx,
            "question_shown_at": shown_at,
            "answer_submitted_at": submitted_at,
            "response_duration_ms": response_duration_ms,
            "selected_option": payload.selected_option,
            "correct_option": question["correct_option"],
            "is_correct": is_correct,
        }
    )

    next_index = idx + 1
    total = len(quiz["question_ids"])
    quiz_completed = next_index >= total

    update = {"current_index": next_index}
    if quiz_completed:
        update["status"] = "completed"
        update["completed_at"] = submitted_at
    else:
        update["current_question_shown_at"] = submitted_at

    await quizzes_col.update_one({"_id": ObjectId(payload.quiz_id)}, {"$set": update})

    return {
        "is_correct": is_correct,
        "correct_option": question["correct_option"],
        "quiz_completed": quiz_completed,
        "next_question_index": None if quiz_completed else next_index,
    }


@router.get("/quiz/{quiz_id}/result")
async def get_result(quiz_id: str):
    quiz = await quizzes_col.find_one({"_id": ObjectId(quiz_id)})
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    events = await events_col.find({"quiz_id": quiz_id}).to_list(length=1000)
    total = len(quiz["question_ids"])
    correct = sum(1 for e in events if e["is_correct"])
    total_time_ms = sum(e["response_duration_ms"] for e in events)

    return {
        "quiz_id": quiz_id,
        "total_questions": total,
        "correct_answers": correct,
        "score_percentage": round((correct / total) * 100, 2) if total else 0,
        "total_time_ms": total_time_ms,
        "status": quiz["status"],
    }
