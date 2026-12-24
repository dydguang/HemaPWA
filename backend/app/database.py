from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()

if settings.database_url.startswith("sqlite:///"):
    db_path = Path(settings.database_url.replace("sqlite:///", ""))
    if db_path.parent:
        db_path.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
    pool_pre_ping=not settings.database_url.startswith("sqlite"),
)


if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, connection_record) -> None:  # noqa: ARG001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite()


def _migrate_sqlite() -> None:
    if not settings.database_url.startswith("sqlite"):
        return

    patient_columns = {
        "owner_user_id": "INTEGER",
        "shared_with_all": "INTEGER DEFAULT 0",
        "sex": "VARCHAR(20)",
        "birth_date": "VARCHAR(40)",
        "diagnosis": "VARCHAR(255)",
        "diagnosis_code": "VARCHAR(80)",
        "diagnosis_detail": "TEXT",
        "disease_status": "VARCHAR(120)",
        "deleted_at": "DATETIME",
        "deleted_by_user_id": "INTEGER",
    }
    treatment_columns = {
        "admission_episode_id": "INTEGER",
        "regimen_name": "VARCHAR(160)",
        "components": "JSON",
        "planned_end_date": "VARCHAR(40)",
        "actual_end_date": "VARCHAR(40)",
        "stop_reason": "VARCHAR(255)",
        "order_time": "VARCHAR(40)",
        "order_type": "VARCHAR(40)",
        "order_status": "VARCHAR(40)",
        "support_type": "VARCHAR(80)",
        "note": "TEXT",
        "standard_code": "VARCHAR(80)",
        "standard_name": "VARCHAR(160)",
    }
    antibiotic_columns = {
        "admission_episode_id": "INTEGER",
        "planned_end_date": "VARCHAR(40)",
        "actual_end_date": "VARCHAR(40)",
        "stop_reason": "VARCHAR(255)",
        "order_time": "VARCHAR(40)",
        "order_type": "VARCHAR(40)",
        "order_status": "VARCHAR(40)",
        "standard_code": "VARCHAR(80)",
        "standard_name": "VARCHAR(160)",
    }
    lab_columns = {
        "standard_code": "VARCHAR(80)",
        "standard_name": "VARCHAR(160)",
    }
    document_columns = {
        "admission_episode_id": "INTEGER",
        "batch_id": "INTEGER",
        "file_hash": "VARCHAR(64)",
    }
    draft_columns = {
        "admission_episode_id": "INTEGER",
        "batch_id": "INTEGER",
    }
    upload_batch_columns = {
        "admission_episode_id": "INTEGER",
    }
    shared_episode_columns = {
        "labs": {"admission_episode_id": "INTEGER"},
        "timeline_events": {"admission_episode_id": "INTEGER"},
        "fever_events": {"admission_episode_id": "INTEGER"},
        "microbiology_results": {"admission_episode_id": "INTEGER"},
        "calendar_todos": {"admission_episode_id": "INTEGER"},
    }
    ocr_columns = {
        "text_hash": "VARCHAR(64)",
    }
    with engine.begin() as conn:
        existing = {row[1] for row in conn.execute(text("PRAGMA table_info(patients)")).fetchall()}
        for name, ddl in patient_columns.items():
            if name not in existing:
                conn.execute(text(f"ALTER TABLE patients ADD COLUMN {name} {ddl}"))
        existing_documents = {row[1] for row in conn.execute(text("PRAGMA table_info(documents)")).fetchall()}
        for name, ddl in document_columns.items():
            if name not in existing_documents:
                conn.execute(text(f"ALTER TABLE documents ADD COLUMN {name} {ddl}"))
        existing_drafts = {row[1] for row in conn.execute(text("PRAGMA table_info(extraction_drafts)")).fetchall()}
        for name, ddl in draft_columns.items():
            if name not in existing_drafts:
                conn.execute(text(f"ALTER TABLE extraction_drafts ADD COLUMN {name} {ddl}"))
        existing_batches = {row[1] for row in conn.execute(text("PRAGMA table_info(upload_batches)")).fetchall()}
        for name, ddl in upload_batch_columns.items():
            if name not in existing_batches:
                conn.execute(text(f"ALTER TABLE upload_batches ADD COLUMN {name} {ddl}"))
        existing_ocr = {row[1] for row in conn.execute(text("PRAGMA table_info(ocr_results)")).fetchall()}
        for name, ddl in ocr_columns.items():
            if name not in existing_ocr:
                conn.execute(text(f"ALTER TABLE ocr_results ADD COLUMN {name} {ddl}"))
        existing_treatments = {row[1] for row in conn.execute(text("PRAGMA table_info(treatments)")).fetchall()}
        for name, ddl in treatment_columns.items():
            if name not in existing_treatments:
                conn.execute(text(f"ALTER TABLE treatments ADD COLUMN {name} {ddl}"))
        existing_labs = {row[1] for row in conn.execute(text("PRAGMA table_info(labs)")).fetchall()}
        for name, ddl in lab_columns.items():
            if name not in existing_labs:
                conn.execute(text(f"ALTER TABLE labs ADD COLUMN {name} {ddl}"))
        existing_antibiotics = {row[1] for row in conn.execute(text("PRAGMA table_info(antibiotics)")).fetchall()}
        for name, ddl in antibiotic_columns.items():
            if name not in existing_antibiotics:
                conn.execute(text(f"ALTER TABLE antibiotics ADD COLUMN {name} {ddl}"))
        for table_name, columns in shared_episode_columns.items():
            existing_shared = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()}
            for name, ddl in columns.items():
                if name not in existing_shared:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {name} {ddl}"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_admission_episode_patient_no ON admission_episodes(patient_id, episode_no)"))
