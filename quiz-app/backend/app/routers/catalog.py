from fastapi import APIRouter
from app.db.connection import exams_col, subjects_col, chapters_col

router = APIRouter(tags=["catalog"])


@router.get("/exams")
async def list_exams():
    exams = await exams_col.find().to_list(length=100)
    return [{"id": str(e["_id"]), "name": e["name"], "description": e.get("description", "")} for e in exams]


@router.get("/subjects")
async def list_subjects(exam_id: str):
    subjects = await subjects_col.find({"exam_id": exam_id}).to_list(length=100)
    return [{"id": str(s["_id"]), "name": s["name"], "exam_id": s["exam_id"]} for s in subjects]


@router.get("/chapters")
async def list_chapters(subject_id: str):
    chapters = await chapters_col.find({"subject_id": subject_id}).to_list(length=100)
    return [
        {"id": str(c["_id"]), "name": c["name"], "subject_id": c["subject_id"], "exam_id": c["exam_id"]}
        for c in chapters
    ]
