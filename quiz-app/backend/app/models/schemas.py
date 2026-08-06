from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class LoginRequest(BaseModel):
    user_id: str


class StartQuizRequest(BaseModel):
    user_id: str
    exam_id: str
    subject_id: str
    chapter_id: str
    num_questions: int = Field(default=10, ge=1, le=50)


class AnswerSubmitRequest(BaseModel):
    quiz_id: str
    question_id: str
    selected_option: str
    question_shown_at: datetime


class OptionOut(BaseModel):
    key: str
    text: str


class QuestionOut(BaseModel):
    id: str
    text: str
    options: List[OptionOut]
    question_index: int
    total_questions: int


class AnswerResult(BaseModel):
    is_correct: bool
    correct_option: str
    quiz_completed: bool
    next_question_index: Optional[int] = None


class QuizResultOut(BaseModel):
    quiz_id: str
    total_questions: int
    correct_answers: int
    score_percentage: float
    total_time_ms: int
