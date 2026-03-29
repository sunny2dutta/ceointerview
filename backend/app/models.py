from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    mode: Mapped[str] = mapped_column(String(50))
    target_role: Mapped[str] = mapped_column(String(100))
    target_company: Mapped[str | None] = mapped_column(String(100), nullable=True)
    round_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    difficulty: Mapped[str] = mapped_column(String(50), default="standard")
    interviewer_persona: Mapped[str] = mapped_column(String(100), default="executive_interviewer")
    opening_question: Mapped[str] = mapped_column(Text)
    last_question_text: Mapped[str] = mapped_column(Text)

    turns: Mapped[list["Turn"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    summary: Mapped["Summary | None"] = relationship(back_populates="session", cascade="all, delete-orphan")


class Turn(Base):
    __tablename__ = "turns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    question_text: Mapped[str] = mapped_column(Text)
    answer_transcript: Mapped[str] = mapped_column(Text)
    interviewer_reply_text: Mapped[str] = mapped_column(Text)
    audio_url_or_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    action_taken: Mapped[str] = mapped_column(String(30), default="probe")
    weak_note: Mapped[str] = mapped_column(Text)
    seniority_signal: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["Session"] = relationship(back_populates="turns")
    score: Mapped["Score"] = relationship(back_populates="turn", cascade="all, delete-orphan")


class Score(Base):
    __tablename__ = "scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    turn_id: Mapped[int] = mapped_column(ForeignKey("turns.id"), unique=True)
    clarity: Mapped[float] = mapped_column(Float)
    structure: Mapped[float] = mapped_column(Float)
    strategic_depth: Mapped[float] = mapped_column(Float)
    decisiveness: Mapped[float] = mapped_column(Float)
    executive_presence: Mapped[float] = mapped_column(Float)
    brevity: Mapped[float] = mapped_column(Float)
    ownership: Mapped[float] = mapped_column(Float)
    stakeholder_management: Mapped[float] = mapped_column(Float)
    handling_pushback: Mapped[float] = mapped_column(Float)
    concreteness: Mapped[float] = mapped_column(Float)
    overall: Mapped[float] = mapped_column(Float)
    notes: Mapped[str] = mapped_column(Text)

    turn: Mapped["Turn"] = relationship(back_populates="score")


class Summary(Base):
    __tablename__ = "summaries"

    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), primary_key=True)
    final_score: Mapped[float] = mapped_column(Float)
    strengths: Mapped[str] = mapped_column(Text)
    weaknesses: Mapped[str] = mapped_column(Text)
    rewrite_advice: Mapped[str] = mapped_column(Text)
    hiring_signal: Mapped[str] = mapped_column(String(50))
    best_answer: Mapped[str] = mapped_column(Text)
    weakest_answer: Mapped[str] = mapped_column(Text)
    top_patterns_to_fix: Mapped[str] = mapped_column(Text)

    session: Mapped["Session"] = relationship(back_populates="summary")
