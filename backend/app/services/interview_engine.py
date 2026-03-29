from dataclasses import dataclass
from statistics import mean

from sqlalchemy.orm import Session

from app.models import Score, Session as InterviewSession, Summary, Turn
from app.services.audio import make_placeholder_tts_file
from app.services.prompt_loader import load_prompt


OPENING_QUESTIONS = {
    "executive": "Walk me through the hardest high-stakes decision you personally made in the last two years. What was the call, what trade-off did you accept, and what happened after?",
    "board_challenge": "You are asking this board to back a risky transformation in a constrained market. Why is your judgment better than preserving capital and waiting?",
    "reflective_coach": "What pattern in your interviews keeps costing you credibility, even when your experience is strong?",
}


@dataclass
class EvaluationResult:
    score: dict[str, float]
    weak_note: str
    seniority_signal: str
    action_taken: str
    next_question: str
    rewrite: str


def build_opening_question(mode: str, target_role: str, target_company: str | None) -> str:
    base = OPENING_QUESTIONS[mode]
    company_clause = f" for {target_company}" if target_company else ""
    return f"For this {target_role}{company_clause} interview: {base}"


def transcribe_answer(transcript_hint: str | None) -> str:
    if transcript_hint and transcript_hint.strip():
        return transcript_hint.strip()
    return "Transcript unavailable in local fallback mode. Provide transcript_hint during development or wire hosted STT."


def evaluate_answer(question: str, transcript: str, mode: str) -> EvaluationResult:
    _ = load_prompt("interviewer_system.md")
    _ = load_prompt("evaluator_system.md")

    text = transcript.strip()
    lower = text.lower()
    word_count = len(text.split())
    has_number = any(ch.isdigit() for ch in text)
    mentions_tradeoff = any(token in lower for token in ["trade-off", "tradeoff", "risk", "cost", "compromise"])
    mentions_ownership = any(token in lower for token in ["i decided", "i chose", "i owned", "my call", "i pushed"])
    mentions_outcome = any(token in lower for token in ["result", "outcome", "revenue", "margin", "impact", "launched", "reduced"])
    mentions_stakeholders = any(token in lower for token in ["board", "team", "finance", "ceo", "cto", "product", "customer"])
    is_vague = any(token in lower for token in ["leveraged", "synergy", "strategic alignment", "cross-functional"]) and not has_number
    is_long = word_count > 180

    clarity = 8.0 if not is_vague else 4.5
    structure = 7.5 if word_count < 160 else 5.5
    strategic_depth = 8.0 if mentions_tradeoff else 5.0
    decisiveness = 8.0 if mentions_ownership else 4.5
    executive_presence = 8.0 if mentions_ownership and mentions_tradeoff else 5.0
    brevity = 8.5 if word_count < 140 else 4.5
    ownership = 8.5 if mentions_ownership else 4.0
    stakeholder_management = 8.0 if mentions_stakeholders else 5.0
    handling_pushback = 7.5 if "disagreed" in lower or "pushback" in lower else 5.0
    concreteness = 8.5 if has_number and mentions_outcome else 4.5

    score = {
        "clarity": round(clarity, 1),
        "structure": round(structure, 1),
        "strategic_depth": round(strategic_depth, 1),
        "decisiveness": round(decisiveness, 1),
        "executive_presence": round(executive_presence, 1),
        "brevity": round(brevity, 1),
        "ownership": round(ownership, 1),
        "stakeholder_management": round(stakeholder_management, 1),
        "handling_pushback": round(handling_pushback, 1),
        "concreteness": round(concreteness, 1),
    }
    score["overall"] = round(mean(score.values()), 1)

    missing = []
    if not mentions_ownership:
        missing.append("ownership")
    if not mentions_tradeoff:
        missing.append("trade-offs")
    if not has_number:
        missing.append("numbers")
    if not mentions_outcome:
        missing.append("outcomes")

    if score["overall"] >= 7.5 and len(missing) <= 1:
        action = "advance"
        note = "Solid answer, but keep the same level of specificity on the next one."
        next_question = "What was the most unpopular call you made, and how did you handle dissent without slowing execution?"
        seniority = "executive"
    elif is_vague or len(missing) >= 3:
        action = "force_specificity"
        note = f"The answer lacked {', '.join(missing[:3])} and sounded more advisory than accountable."
        next_question = "Be precise. What decision did you make personally, what metric moved, and what trade-off did you knowingly accept?"
        seniority = "junior"
    else:
        action = "probe" if score["overall"] >= 6.0 else "challenge"
        note = f"The answer needs stronger evidence around {', '.join(missing[:2])}."
        next_question = "Go one level deeper. Who disagreed, what alternative did you reject, and why was your judgment better?"
        seniority = "senior" if score["overall"] >= 6.0 else "junior"

    if mode == "board_challenge" and action != "advance":
        next_question = "This still sounds abstract. What downside did you expose the company to, and why was that risk justified?"

    rewrite = (
        "Lead with the decision, quantify the stakes, name the trade-off, then close with the business outcome and what you learned."
    )

    return EvaluationResult(
        score=score,
        weak_note=note,
        seniority_signal=seniority,
        action_taken=action,
        next_question=next_question,
        rewrite=rewrite,
    )


def create_session(db: Session, mode: str, target_role: str, target_company: str | None, round_type: str | None, difficulty: str) -> InterviewSession:
    opening_question = build_opening_question(mode, target_role, target_company)
    record = InterviewSession(
        mode=mode,
        target_role=target_role,
        target_company=target_company,
        round_type=round_type,
        difficulty=difficulty,
        opening_question=opening_question,
        last_question_text=opening_question,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def create_turn(db: Session, session: InterviewSession, transcript: str) -> Turn:
    evaluation = evaluate_answer(session.last_question_text, transcript, session.mode)
    audio_url = make_placeholder_tts_file(evaluation.next_question, session.id)

    turn = Turn(
        session_id=session.id,
        question_text=session.last_question_text,
        answer_transcript=transcript,
        interviewer_reply_text=evaluation.next_question,
        audio_url_or_path=audio_url,
        action_taken=evaluation.action_taken,
        weak_note=evaluation.weak_note,
        seniority_signal=evaluation.seniority_signal,
    )
    db.add(turn)
    db.flush()

    db.add(
        Score(
            turn_id=turn.id,
            notes=evaluation.rewrite,
            **evaluation.score,
        )
    )

    session.last_question_text = evaluation.next_question
    db.commit()
    db.refresh(turn)
    db.refresh(session)
    return turn


def build_summary(db: Session, session: InterviewSession) -> Summary:
    _ = load_prompt("reflective_coach_system.md")
    turns = session.turns
    if not turns:
        summary = Summary(
            session_id=session.id,
            final_score=0.0,
            strengths="[]",
            weaknesses='["No answers recorded yet"]',
            rewrite_advice='["Complete at least one turn before ending the session"]',
            hiring_signal="insufficient_data",
            best_answer="",
            weakest_answer="",
            top_patterns_to_fix='["Answer with ownership", "Use metrics", "Name trade-offs"]',
        )
        db.merge(summary)
        db.commit()
        return summary

    overall_scores = [turn.score.overall for turn in turns]
    best_turn = max(turns, key=lambda turn: turn.score.overall)
    weakest_turn = min(turns, key=lambda turn: turn.score.overall)
    avg = round(mean(overall_scores), 1)

    strengths = []
    weaknesses = []
    if mean(turn.score.ownership for turn in [t.score for t in turns]) >= 7.0:
        strengths.append("You consistently spoke with clear ownership.")
    else:
        weaknesses.append("Your answers often described team process more than your own decisions.")

    if mean(turn.score.concreteness for turn in [t.score for t in turns]) >= 7.0:
        strengths.append("You anchored answers with specific facts and outcomes.")
    else:
        weaknesses.append("Your examples need more numbers, stakes, and measurable outcomes.")

    if mean(turn.score.executive_presence for turn in [t.score for t in turns]) >= 7.0:
        strengths.append("Your judgment came through with executive weight.")
    else:
        weaknesses.append("Your framing sometimes sounded advisory rather than accountable.")

    patterns = [
        "Open with the decision before describing the context.",
        "Name the trade-off you accepted instead of only defending the upside.",
        "Quantify the stakes and outcome in the first minute.",
    ]

    summary = Summary(
        session_id=session.id,
        final_score=avg,
        strengths=str(strengths[:3]),
        weaknesses=str(weaknesses[:3]),
        rewrite_advice=str(
            [
                "Use a tighter answer shape: decision, alternatives, trade-off, outcome.",
                "Replace abstract strategy language with a concrete operating call.",
                "State what you owned and who pushed back.",
            ]
        ),
        hiring_signal="executive_ready" if avg >= 7.5 else "mixed" if avg >= 6.0 else "below_bar",
        best_answer=best_turn.answer_transcript,
        weakest_answer=weakest_turn.answer_transcript,
        top_patterns_to_fix=str(patterns),
    )
    db.merge(summary)
    db.commit()
    db.refresh(summary)
    return summary
