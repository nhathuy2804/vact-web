"""Database engine, session and schema bootstrap.

Moved verbatim from app.py (Slice 1). Importing this module creates the
SQLAlchemy engine; table creation/migration runs when ``models`` is imported
(see models.py), preserving the original import-time order in app.py.
"""
import os

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from services.ai_config import bounded_env_int


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./vact.db")

# requirements.txt installs psycopg v3, so select its SQLAlchemy dialect
# explicitly. `postgresql://` otherwise defaults to psycopg2 on SQLAlchemy 2.0.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql+psycopg2://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql+psycopg2://", "postgresql+psycopg://", 1)

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False, "timeout": 30}
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
        finally:
            cursor.close()
else:
    # Optimized for Supabase PostgreSQL (both Direct 5432 and Connection Pooler 6543)
    db_pool_size = bounded_env_int("DB_POOL_SIZE", 10, 3, 50)
    db_max_overflow = bounded_env_int("DB_MAX_OVERFLOW", 10, 0, 50)
    db_pool_timeout = bounded_env_int("DB_POOL_TIMEOUT", 15, 5, 60)

    connect_args = {}
    # When connecting through Supabase / PgBouncer / Supavisor Transaction Pooler
    # (port 6543 or pooler hostname), disable psycopg prepared statements to avoid transaction conflicts.
    if ":6543" in DATABASE_URL or "pooler.supabase.com" in DATABASE_URL:
        connect_args["prepare_threshold"] = None

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=db_pool_size,
        max_overflow=db_max_overflow,
        pool_timeout=db_pool_timeout,
        connect_args=connect_args
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Nhãn nguồn mặc định cho đề luyện riêng trong sách, để lọc/tìm nhanh ở Phòng Coop.
# Đặt ở đây vì migrate_schema() (cùng module) dùng hằng này; models.py import lại.
PRACTICE_EXAM_SOURCE_NAME = "Đề luyện tập"


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_schema():
    """Small, idempotent additive migrations for existing private deployments."""
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "mistakes" in table_names:
        columns = {column["name"] for column in inspector.get_columns("mistakes")}
        if "is_bookmarked" not in columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE mistakes ADD COLUMN is_bookmarked BOOLEAN NOT NULL DEFAULT FALSE"
                ))
    if "submissions" in table_names:
        submission_columns = {column["name"] for column in inspector.get_columns("submissions")}
        if "scope_name" not in submission_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE submissions ADD COLUMN scope_name VARCHAR(80) NOT NULL DEFAULT 'full'"
                ))
            with engine.begin() as connection:
                connection.execute(text(
                    "CREATE INDEX IF NOT EXISTS ix_submissions_scope_name ON submissions (scope_name)"
                ))
        if "highlights_json" not in submission_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE submissions ADD COLUMN highlights_json TEXT NOT NULL DEFAULT '{}'"
                ))
        if "whiteboard_data_json" not in submission_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE submissions ADD COLUMN whiteboard_data_json TEXT NOT NULL DEFAULT '{}'"
                ))
        if "attempt_uuid" not in submission_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE submissions ADD COLUMN attempt_uuid VARCHAR(64) NULL"
                ))
        if "scope_question_numbers_json" not in submission_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE submissions ADD COLUMN scope_question_numbers_json TEXT NOT NULL DEFAULT '[]'"
                ))
        with engine.begin() as connection:
            connection.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_submissions_attempt_uuid ON submissions (attempt_uuid)"
            ))
    if "feedbacks" in table_names:
        feedback_columns = {column["name"] for column in inspector.get_columns("feedbacks")}
        if "exam_id" not in feedback_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE feedbacks ADD COLUMN exam_id INTEGER NULL"))
        if "exam_title" not in feedback_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE feedbacks ADD COLUMN exam_title VARCHAR(255) NULL"))
        if "question_number" not in feedback_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE feedbacks ADD COLUMN question_number INTEGER NULL"))
        if "responded_at" not in feedback_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE feedbacks ADD COLUMN responded_at TIMESTAMP NULL"))
        if "student_seen_at" not in feedback_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE feedbacks ADD COLUMN student_seen_at TIMESTAMP NULL"))
    if "coop_rooms" in table_names:
        coop_columns = {column["name"] for column in inspector.get_columns("coop_rooms")}
        if "scope_name" not in coop_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE coop_rooms ADD COLUMN scope_name VARCHAR(80) NOT NULL DEFAULT 'full'"))
        if "duration_minutes" not in coop_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE coop_rooms ADD COLUMN duration_minutes INTEGER NULL"))
        if "timer_mode" not in coop_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE coop_rooms ADD COLUMN timer_mode VARCHAR(20) NOT NULL DEFAULT 'countdown'"))
        if "flagged_questions" not in coop_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE coop_rooms ADD COLUMN flagged_questions TEXT NOT NULL DEFAULT '[]'"))
        if "outcome" not in coop_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE coop_rooms ADD COLUMN outcome VARCHAR(20) NULL"))
    if "exams" in table_names:
        exam_columns = {column["name"] for column in inspector.get_columns("exams")}
        if "source_id" not in exam_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE exams ADD COLUMN source_id INTEGER "
                    "REFERENCES exam_sources(id) ON DELETE SET NULL"
                ))
        with engine.begin() as connection:
            connection.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_exams_source_id ON exams (source_id)"
            ))
        if "book_id" not in exam_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE exams ADD COLUMN book_id INTEGER "
                    "REFERENCES practice_books(id) ON DELETE SET NULL"
                ))
        if "toc_id" not in exam_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE exams ADD COLUMN toc_id INTEGER "
                    "REFERENCES practice_toc_entries(id) ON DELETE SET NULL"
                ))
        with engine.begin() as connection:
            connection.execute(text("CREATE INDEX IF NOT EXISTS ix_exams_book_id ON exams (book_id)"))
            connection.execute(text("CREATE INDEX IF NOT EXISTS ix_exams_toc_id ON exams (toc_id)"))
        # Backfill nhãn mặc định cho đề luyện riêng đã nhập trước khi có cơ chế này:
        # chỉ tạo thẻ nguồn khi thật sự có đề trong sách chưa gắn nguồn (tránh thẻ rỗng).
        with engine.begin() as connection:
            needs_label = connection.execute(text(
                "SELECT 1 FROM exams WHERE book_id IS NOT NULL AND source_id IS NULL LIMIT 1"
            )).fetchone()
            if needs_label:
                normalized = PRACTICE_EXAM_SOURCE_NAME.casefold()
                row = connection.execute(
                    text("SELECT id FROM exam_sources WHERE normalized_name = :normalized"),
                    {"normalized": normalized},
                ).fetchone()
                if row is None:
                    connection.execute(
                        text("INSERT INTO exam_sources (name, normalized_name) VALUES (:name, :normalized)"),
                        {"name": PRACTICE_EXAM_SOURCE_NAME, "normalized": normalized},
                    )
                    row = connection.execute(
                        text("SELECT id FROM exam_sources WHERE normalized_name = :normalized"),
                        {"normalized": normalized},
                    ).fetchone()
                connection.execute(
                    text("UPDATE exams SET source_id = :source_id WHERE book_id IS NOT NULL AND source_id IS NULL"),
                    {"source_id": row[0]},
                )
        if "counts_for_ranking" not in exam_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE exams ADD COLUMN counts_for_ranking BOOLEAN NOT NULL DEFAULT FALSE"
                ))
            with engine.begin() as connection:
                rows = connection.execute(text("SELECT id, total_questions, questions_json FROM exams")).fetchall()
                for row in rows:
                    try:
                        q_list = json.loads(row.questions_json or "[]")
                    except Exception:
                        q_list = []
                    section_counts: dict = {}
                    for q in q_list:
                        if isinstance(q, dict):
                            name = normalize_section_name(q.get("section"))
                            section_counts[name] = section_counts.get(name, 0) + 1
                    if len(q_list) == 120 and section_counts == {name: 30 for name in VALID_SECTIONS}:
                        connection.execute(
                            text("UPDATE exams SET counts_for_ranking = TRUE WHERE id = :exam_id"),
                            {"exam_id": row.id},
                        )
        if "subject" not in exam_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE exams ADD COLUMN subject VARCHAR(50)"
                ))
