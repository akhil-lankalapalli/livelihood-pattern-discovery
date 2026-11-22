"""SQLite store for households entered through the form or voice assistant (data_source = USER_ENTERED).

These records are kept apart from the synthetic demo data and are never used to train the model.
Set LIVELIHOOD_DB_URL to a PostgreSQL URL in production; SQLite is used for development.
"""
import datetime as dt
import json
import os

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, create_engine, select
from sqlalchemy.orm import Session, declarative_base

from .config import DB_PATH

Base = declarative_base()


class IntakeRecord(Base):
    __tablename__ = "intake_households"
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=lambda: dt.datetime.now(dt.timezone.utc))
    channel = Column(String(16))           # form | voice
    language = Column(String(8))
    consent = Column(Boolean, nullable=False)
    data_source = Column(String(32), default="USER_ENTERED")
    record_json = Column(Text)
    assessment_json = Column(Text)


def engine():
    url = os.environ.get("LIVELIHOOD_DB_URL") or f"sqlite:///{DB_PATH}"
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    e = create_engine(url, future=True)
    Base.metadata.create_all(e)
    return e


def save(record, assessment, channel, language, consent):
    if not consent:
        raise PermissionError("Consent is required before saving household information.")
    with Session(engine()) as s:
        r = IntakeRecord(channel=channel, language=language, consent=True, record_json=json.dumps(record),
                         assessment_json=json.dumps(assessment))
        s.add(r)
        s.commit()
        return r.id


def count():
    with Session(engine()) as s:
        return len(s.execute(select(IntakeRecord.id)).all())
