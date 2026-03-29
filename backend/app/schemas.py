from datetime import datetime

from pydantic import BaseModel, Field


class StartSessionRequest(BaseModel):
    mode: str = Field(pattern="^(executive|board_challenge|reflective_coach)$")
    target_role: str
    target_company: str | None = None
    round_type: str | None = None
    difficulty: str = "standard"


class ScoreSnapshot(BaseModel):
    clarity: float
    structure: float
    strategic_depth: float
    decisiveness: float
    executive_presence: float
    brevity: float
    ownership: float
    stakeholder_management: float
    handling_pushback: float
    concreteness: float
    overall: float
    notes: str


class StartSessionResponse(BaseModel):
    session_id: int
    opening_question: str
    opening_audio_url: str | None = None


class TurnResponse(BaseModel):
    transcript: str
    score_snapshot: ScoreSnapshot
    feedback_note: str
    seniority_signal: str
    action_taken: str
    next_question_text: str
    next_question_audio_url: str | None = None


class RepeatResponse(BaseModel):
    last_question_text: str
    last_question_audio_url: str | None = None


class SessionTurnRead(BaseModel):
    id: int
    question_text: str
    answer_transcript: str
    interviewer_reply_text: str
    weak_note: str
    seniority_signal: str
    action_taken: str
    created_at: datetime
    score: ScoreSnapshot


class SessionSummaryResponse(BaseModel):
    final_score: float
    strengths: list[str]
    weaknesses: list[str]
    rewrite_advice: list[str]
    hiring_signal: str
    best_answer: str
    weakest_answer: str
    top_patterns_to_fix: list[str]


class SessionRead(BaseModel):
    id: int
    created_at: datetime
    mode: str
    target_role: str
    target_company: str | None = None
    round_type: str | None = None
    difficulty: str
    opening_question: str
    last_question_text: str
    turns: list[SessionTurnRead]
    summary: SessionSummaryResponse | None = None
