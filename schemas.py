"""Pydantic request schemas for the V-ACT FastAPI backend."""
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from services.pdf_normalizer import MAX_QUESTIONS_PER_EXAM


class GateCheckRequest(BaseModel):
    password: str


class AuthRequest(BaseModel):
    username: str
    password: str
    full_name: Optional[str] = ""


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class SubmitExamRequest(BaseModel):
    mode: str = "countdown"
    time_spent_seconds: int = 0
    answers: Dict[str, str] = Field(default_factory=dict)
    bookmarked_numbers: List[int] = Field(default_factory=list)
    question_numbers: Optional[List[int]] = None
    highlights: Optional[Dict[str, Any]] = None
    whiteboard: Optional[Dict[str, Any]] = None
    attempt_uuid: Optional[str] = Field(default=None, max_length=64)


class ExamDraftUpsertRequest(BaseModel):
    scope_name: str = Field(default="full", max_length=80)
    mode: str = Field(default="countdown", max_length=20)
    timer_seconds: int = Field(default=0, ge=0, le=604_800)
    answers: Dict[str, str] = Field(default_factory=dict)
    bookmarks: List[int] = Field(default_factory=list)
    highlights: Dict[str, Any] = Field(default_factory=dict)
    whiteboard_strokes: List[Any] = Field(default_factory=list)


class MistakeUpdateRequest(BaseModel):
    user_note: Optional[str] = None
    is_mastered: Optional[bool] = None


class BatchDeleteIdsRequest(BaseModel):
    ids: List[int] = Field(..., min_length=1, max_length=500)


class AIStudyNoteGenerateRequest(BaseModel):
    selected_text: str = Field(min_length=1, max_length=800)
    section: str = Field(default="", max_length=80)
    exam_title: str = Field(default="", max_length=255)
    question_number: Optional[int] = Field(default=None, ge=1, le=MAX_QUESTIONS_PER_EXAM)
    question_context: str = Field(default="", max_length=4000)


class AIStudyNoteUpdateRequest(BaseModel):
    expression: Optional[str] = Field(default=None, max_length=300)
    meaning_vi: Optional[str] = Field(default=None, max_length=3000)
    usage: Optional[str] = Field(default=None, max_length=4000)
    example: Optional[str] = Field(default=None, max_length=3000)


class AIStudyNoteCreateRequest(BaseModel):
    expression: str = Field(min_length=1, max_length=300)
    meaning_vi: Optional[str] = Field(default="", max_length=3000)
    usage: Optional[str] = Field(default="", max_length=4000)
    example: Optional[str] = Field(default="", max_length=3000)
    section: Optional[str] = Field(default="Khác", max_length=80)
    selected_text: Optional[str] = Field(default=None, max_length=800)
    exam_title: Optional[str] = Field(default="", max_length=255)
    question_number: Optional[int] = Field(default=None, ge=1, le=MAX_QUESTIONS_PER_EXAM)


class AIStudyNotePreviewRequest(BaseModel):
    term: str = Field(min_length=1, max_length=800)
    section: Optional[str] = Field(default="Khác", max_length=80)
    context: Optional[str] = Field(default="", max_length=1500)


class ChatTutorRequest(BaseModel):
    section: str = "Toán học"
    question_context: str = ""
    exam_id: Optional[int] = None
    question_number: Optional[int] = None
    user_message: str
    images_b64: Optional[List[str]] = Field(default_factory=list)
    include_images: bool = False


class CreateFeedbackRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    category: str = Field(min_length=1, max_length=50)
    content: str = Field(min_length=1, max_length=5000)
    exam_id: Optional[int] = None
    exam_title: Optional[str] = Field(default=None, max_length=255)
    question_number: Optional[int] = Field(default=None, ge=1, le=MAX_QUESTIONS_PER_EXAM)


class UpdateFeedbackStatusRequest(BaseModel):
    status: str = Field(min_length=1, max_length=30)
    admin_response: Optional[str] = Field(default=None, max_length=5000)


class ParseChunkRequest(BaseModel):
    raw_text: str = ""
    page_images_b64: List[str] = Field(default_factory=list)
    page_numbers: List[int] = Field(default_factory=list)
    source_mode: Literal["combined", "question", "solution"] = "combined"


class ExamSourceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class ExamSourceUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class PracticeBookCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=5000)
    cover_image: Optional[str] = None


class PracticeBookUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=5000)
    cover_image: Optional[str] = None


class PracticeTocCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    parent_id: Optional[int] = None


class PracticeTocUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)


class SaveExamRequest(BaseModel):
    id: Optional[int] = None
    title: str
    description: str = ""
    duration_minutes: int = 150
    source_id: Optional[int] = None
    # Sách/mục lục của đề luyện riêng; trống = đề chuẩn ở Thư viện đề.
    book_id: Optional[int] = None
    toc_id: Optional[int] = None
    counts_for_ranking: Optional[bool] = None
    subject: Optional[str] = None
    questions: List[Dict[str, Any]]


class CoopCreateRoomRequest(BaseModel):
    exam_id: int
    max_members: int = Field(default=4, ge=2, le=10)
    scope_name: str = Field(default="full", max_length=80)
    duration_minutes: Optional[int] = Field(default=None, ge=1, le=300)
    timer_mode: str = Field(default="countdown", max_length=20)


class CoopFlagRequest(BaseModel):
    question_number: int = Field(ge=1, le=MAX_QUESTIONS_PER_EXAM)
    flagged: Optional[bool] = None


class CoopJoinRoomRequest(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class CoopAnswerRequest(BaseModel):
    question_number: int = Field(ge=1, le=MAX_QUESTIONS_PER_EXAM)
    answer: str = Field(pattern=r"^[ABCD]$")


class CoopChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1500)


class AdminSettingsRequest(BaseModel):
    site_password: Optional[str] = None
    gemini_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    xkiro_api_key: Optional[str] = None
    xkiro_base_url: Optional[str] = None
    xkiro_model: Optional[str] = None
