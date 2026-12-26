"""
SQLAlchemy engine and session factory.
"""
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# Resolve SQLite database path relative to backend directory so it works from any CWD
raw_url = settings.DATABASE_URL
if raw_url.startswith("sqlite:///./"):
    base_dir = Path(__file__).resolve().parent.parent.parent
    db_file = (base_dir / raw_url.replace("sqlite:///./", "")).resolve()
    db_url = f"sqlite:///{db_file.as_posix()}"
else:
    db_url = raw_url

engine_kwargs = {"pool_pre_ping": True}
if "sqlite" in db_url:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs.update({"pool_size": 10, "max_overflow": 20})

engine = create_engine(db_url, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
