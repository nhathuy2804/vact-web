"""SQLAlchemy models (16 tables), moved verbatim from app.py (Slice 1).

Importing this module runs ``Base.metadata.create_all`` + ``migrate_schema()``
at the bottom, exactly as app.py did at import time before this split.
"""
from datetime import datetime

from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Integer, String, Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Session, relationship

from db import PRACTICE_EXAM_SOURCE_NAME, Base, engine, migrate_schema  # noqa: F401


class SystemSetting(Base):
    __tablename__ = "system_settings"
    key = Column(String(100), primary_key=True, index=True)
    value = Column(Text, nullable=False, default="")


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(20), default="user")  # "admin" hoặc "user"
    created_at = Column(DateTime, default=datetime.utcnow)


class ExamSource(Base):
    __tablename__ = "exam_sources"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(80), nullable=False)
    normalized_name = Column(String(80), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)


def _ensure_practice_exam_source(db: Session) -> ExamSource:
    """Lấy hoặc tạo thẻ nguồn 'Đề luyện tập' trong phiên hiện tại (caller tự commit)."""
    normalized = PRACTICE_EXAM_SOURCE_NAME.casefold()
    source = db.query(ExamSource).filter(ExamSource.normalized_name == normalized).first()
    if source is None:
        source = ExamSource(name=PRACTICE_EXAM_SOURCE_NAME, normalized_name=normalized)
        db.add(source)
        db.flush()
    return source


class PracticeBook(Base):
    """Sách luyện tập (tab Luyện tập): admin tải ảnh bìa thủ công, không có -> hiện bìa mặc định."""
    __tablename__ = "practice_books"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=False, default="")
    cover_image = Column(Text, nullable=True)  # data URI WebP/PNG/JPEG do admin tải lên
    created_at = Column(DateTime, default=datetime.utcnow)


class PracticeTocEntry(Base):
    """Mục lục trong sách: cấp 1 số La mã, cấp 2 số, cấp 3 chữ cái thường (suy từ mục cha)."""
    __tablename__ = "practice_toc_entries"
    id = Column(Integer, primary_key=True, index=True)
    book_id = Column(Integer, ForeignKey("practice_books.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("practice_toc_entries.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    level = Column(Integer, nullable=False, default=1)  # 1..3
    position = Column(Integer, nullable=False, default=0)  # thứ tự trong cùng một cha
    created_at = Column(DateTime, default=datetime.utcnow)


class Exam(Base):
    __tablename__ = "exams"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, default="Đề chuẩn cấu trúc V-ACT ĐHQG TP.HCM (120 câu - 150 phút)")
    duration_minutes = Column(Integer, default=150)
    total_questions = Column(Integer, default=120)
    questions_json = Column(Text, nullable=False)  # Lưu mảng JSON câu hỏi + ảnh WebP Base64
    source_id = Column(Integer, ForeignKey("exam_sources.id", ondelete="SET NULL"), nullable=True, index=True)
    # Đề luyện riêng nằm trong sách/mục lục -> chỉ hiện ở tab Luyện tập, không nằm ở Thư viện đề.
    book_id = Column(Integer, ForeignKey("practice_books.id", ondelete="SET NULL"), nullable=True, index=True)
    toc_id = Column(Integer, ForeignKey("practice_toc_entries.id", ondelete="SET NULL"), nullable=True, index=True)
    counts_for_ranking = Column(Boolean, nullable=False, default=False)
    subject = Column(String(50), nullable=True)  # NULL = đề thường; "Khác" = đề ngoài V-ACT trong sách luyện tập
    created_at = Column(DateTime, default=datetime.utcnow)


class Submission(Base):
    __tablename__ = "submissions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    exam_id = Column(Integer, ForeignKey("exams.id", ondelete="CASCADE"), index=True)
    mode = Column(String(20), default="countdown")  # "countdown" hoặc "countup"
    time_spent_seconds = Column(Integer, default=0)
    total_score = Column(Integer, default=0)        # Thang điểm 1200
    correct_count = Column(Integer, default=0)
    total_questions = Column(Integer, default=120)
    section_scores_json = Column(Text, default="{}")
    answers_json = Column(Text, default="{}")       # {"1": "C", "2": "B", ...}
    scope_name = Column(String(80), nullable=False, default="full", index=True)
    scope_question_numbers_json = Column(Text, default="[]")  # Tập câu của bài nộp này, để chấm lại đúng phạm vi sau khi sửa đề
    attempt_uuid = Column(String(64), nullable=True, unique=True, index=True)
    highlights_json = Column(Text, default="{}")
    whiteboard_data_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow)


class ExamDraft(Base):
    __tablename__ = "exam_drafts"
    __table_args__ = (
        UniqueConstraint("user_id", "exam_id", "scope_name", name="uq_exam_draft_user_exam_scope"),
    )
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    scope_name = Column(String(80), nullable=False, default="full")
    mode = Column(String(20), nullable=False, default="countdown")
    timer_seconds = Column(Integer, nullable=False, default=0)
    answers_json = Column(Text, nullable=False, default="{}")
    bookmarks_json = Column(Text, nullable=False, default="[]")
    highlights_json = Column(Text, nullable=False, default="{}")
    whiteboard_data_json = Column(Text, nullable=False, default="[]")
    answered_count = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class Mistake(Base):
    __tablename__ = "mistakes"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    exam_id = Column(Integer, ForeignKey("exams.id", ondelete="CASCADE"), index=True)
    exam_title = Column(String(255), default="")
    question_number = Column(Integer, default=1)
    section = Column(String(50), default="Toán học")
    question_data_json = Column(Text, nullable=False)  # Full question object
    user_answer = Column(String(10), default="")
    correct_answer = Column(String(10), default="")
    user_note = Column(Text, default="")
    is_mastered = Column(Boolean, default=False)
    is_bookmarked = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class AIStudyNote(Base):
    __tablename__ = "ai_study_notes"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    selected_text = Column(Text, nullable=False)
    expression = Column(String(300), nullable=False, default="")
    meaning_vi = Column(Text, nullable=False, default="")
    usage = Column(Text, nullable=False, default="")
    example = Column(Text, nullable=False, default="")
    section = Column(String(80), nullable=False, default="")
    exam_title = Column(String(255), nullable=False, default="")
    question_number = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class CoopRoom(Base):
    __tablename__ = "coop_rooms"
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(12), nullable=False, unique=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    host_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    max_members = Column(Integer, nullable=False, default=4)
    status = Column(String(20), nullable=False, default="waiting", index=True)  # waiting/active/finished
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    ai_busy_until = Column(DateTime, nullable=True)
    scope_name = Column(String(80), nullable=False, default="full")
    duration_minutes = Column(Integer, nullable=True)
    timer_mode = Column(String(20), nullable=False, default="countdown")  # countdown or countup
    flagged_questions = Column(Text, nullable=False, default="[]")
    outcome = Column(String(20), nullable=True)  # submitted (graded) or drafted (ended without submitting)


class CoopRoomMember(Base):
    __tablename__ = "coop_room_members"
    __table_args__ = (UniqueConstraint("room_id", "user_id", name="uq_coop_room_member"),)
    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, ForeignKey("coop_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    display_name = Column(String(100), nullable=False)
    joined_at = Column(DateTime, default=datetime.utcnow)
    last_seen_at = Column(DateTime, default=datetime.utcnow, index=True)
    left_at = Column(DateTime, nullable=True)


class CoopRoomAnswer(Base):
    __tablename__ = "coop_room_answers"
    __table_args__ = (UniqueConstraint("room_id", "question_number", name="uq_coop_room_answer"),)
    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, ForeignKey("coop_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    question_number = Column(Integer, nullable=False)
    answer = Column(String(1), nullable=False)
    updated_by = Column(String(100), nullable=False, default="")
    updated_at = Column(DateTime, default=datetime.utcnow)


class CoopRoomMessage(Base):
    __tablename__ = "coop_room_messages"
    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, ForeignKey("coop_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    display_name = Column(String(100), nullable=False, default="V-ACT")
    role = Column(String(20), nullable=False, default="user")  # user/assistant/system
    content = Column(Text, nullable=False)
    provider = Column(String(120), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class Feedback(Base):
    __tablename__ = "feedbacks"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = Column(Integer, nullable=False)  # 1 to 5
    category = Column(String(50), nullable=False)  # exam_error, experience_error, general, feature_request
    exam_id = Column(Integer, nullable=True, index=True)
    exam_title = Column(String(255), nullable=True)
    question_number = Column(Integer, nullable=True)
    content = Column(Text, nullable=False)
    status = Column(String(30), default="pending", nullable=False)  # pending, reviewed, resolved, dismissed
    admin_response = Column(Text, nullable=True)
    responded_at = Column(DateTime, nullable=True)
    student_seen_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", backref="feedbacks")


class AICachedResponse(Base):
    __tablename__ = "ai_cached_responses"
    id = Column(Integer, primary_key=True, index=True)
    cache_key = Column(String(64), unique=True, index=True, nullable=False)
    section = Column(String(80), nullable=False, default="")
    provider = Column(String(100), nullable=False, default="")
    reply = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


Base.metadata.create_all(bind=engine)
migrate_schema()
