import ast

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Session as InterviewSession
from app.schemas import (
    RepeatResponse,
    ScoreSnapshot,
    SessionRead,
    SessionSummaryResponse,
    SessionTurnRead,
    StartSessionRequest,
    StartSessionResponse,
    TurnResponse,
)
from app.services.audio import make_placeholder_tts_file, save_upload
from app.services.interview_engine import build_summary, create_session, create_turn, transcribe_answer

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _get_session_or_404(db: Session, session_id: int) -> InterviewSession:
    session = db.get(InterviewSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def _score_snapshot(score) -> ScoreSnapshot:
    return ScoreSnapshot(
        clarity=score.clarity,
        structure=score.structure,
        strategic_depth=score.strategic_depth,
        decisiveness=score.decisiveness,
        executive_presence=score.executive_presence,
        brevity=score.brevity,
        ownership=score.ownership,
        stakeholder_management=score.stakeholder_management,
        handling_pushback=score.handling_pushback,
        concreteness=score.concreteness,
        overall=score.overall,
        notes=score.notes,
    )


@router.post("/start", response_model=StartSessionResponse)
def start_session(payload: StartSessionRequest, db: Session = Depends(get_db)):
    session = create_session(
        db=db,
        mode=payload.mode,
        target_role=payload.target_role,
        target_company=payload.target_company,
        round_type=payload.round_type,
        difficulty=payload.difficulty,
    )
    return StartSessionResponse(
        session_id=session.id,
        opening_question=session.opening_question,
        opening_audio_url=make_placeholder_tts_file(session.opening_question, session.id),
    )


@router.post("/{session_id}/turn", response_model=TurnResponse)
async def submit_turn(
    session_id: int,
    audio: UploadFile = File(...),
    transcript_hint: str | None = Form(default=None),
    db: Session = Depends(get_db),
):
    session = _get_session_or_404(db, session_id)
    await save_upload(audio, session_id)
    transcript = transcribe_answer(transcript_hint)
    turn = create_turn(db, session, transcript)
    return TurnResponse(
        transcript=turn.answer_transcript,
        score_snapshot=_score_snapshot(turn.score),
        feedback_note=turn.weak_note,
        seniority_signal=turn.seniority_signal,
        action_taken=turn.action_taken,
        next_question_text=turn.interviewer_reply_text,
        next_question_audio_url=turn.audio_url_or_path,
    )


@router.post("/{session_id}/repeat", response_model=RepeatResponse)
def repeat_question(session_id: int, db: Session = Depends(get_db)):
    session = _get_session_or_404(db, session_id)
    return RepeatResponse(
        last_question_text=session.last_question_text,
        last_question_audio_url=make_placeholder_tts_file(session.last_question_text, session.id),
    )


@router.post("/{session_id}/end", response_model=SessionSummaryResponse)
def end_session(session_id: int, db: Session = Depends(get_db)):
    session = _get_session_or_404(db, session_id)
    summary = build_summary(db, session)
    return SessionSummaryResponse(
        final_score=summary.final_score,
        strengths=ast.literal_eval(summary.strengths),
        weaknesses=ast.literal_eval(summary.weaknesses),
        rewrite_advice=ast.literal_eval(summary.rewrite_advice),
        hiring_signal=summary.hiring_signal,
        best_answer=summary.best_answer,
        weakest_answer=summary.weakest_answer,
        top_patterns_to_fix=ast.literal_eval(summary.top_patterns_to_fix),
    )


@router.get("/{session_id}", response_model=SessionRead)
def get_session(session_id: int, db: Session = Depends(get_db)):
    session = _get_session_or_404(db, session_id)
    return SessionRead(
        id=session.id,
        created_at=session.created_at,
        mode=session.mode,
        target_role=session.target_role,
        target_company=session.target_company,
        round_type=session.round_type,
        difficulty=session.difficulty,
        opening_question=session.opening_question,
        last_question_text=session.last_question_text,
        turns=[
            SessionTurnRead(
                id=turn.id,
                question_text=turn.question_text,
                answer_transcript=turn.answer_transcript,
                interviewer_reply_text=turn.interviewer_reply_text,
                weak_note=turn.weak_note,
                seniority_signal=turn.seniority_signal,
                action_taken=turn.action_taken,
                created_at=turn.created_at,
                score=_score_snapshot(turn.score),
            )
            for turn in session.turns
        ],
        summary=(
            SessionSummaryResponse(
                final_score=session.summary.final_score,
                strengths=ast.literal_eval(session.summary.strengths),
                weaknesses=ast.literal_eval(session.summary.weaknesses),
                rewrite_advice=ast.literal_eval(session.summary.rewrite_advice),
                hiring_signal=session.summary.hiring_signal,
                best_answer=session.summary.best_answer,
                weakest_answer=session.summary.weakest_answer,
                top_patterns_to_fix=ast.literal_eval(session.summary.top_patterns_to_fix),
            )
            if session.summary
            else None
        ),
    )
