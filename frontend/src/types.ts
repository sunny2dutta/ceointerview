export type Mode = "executive" | "board_challenge" | "reflective_coach";

export interface StartSessionPayload {
  mode: Mode;
  target_role: string;
  target_company?: string;
  round_type?: string;
  difficulty: string;
}

export interface StartSessionResponse {
  session_id: number;
  opening_question: string;
  opening_audio_url?: string | null;
}

export interface ScoreSnapshot {
  clarity: number;
  structure: number;
  strategic_depth: number;
  decisiveness: number;
  executive_presence: number;
  brevity: number;
  ownership: number;
  stakeholder_management: number;
  handling_pushback: number;
  concreteness: number;
  overall: number;
  notes: string;
}

export interface TurnResponse {
  transcript: string;
  score_snapshot: ScoreSnapshot;
  feedback_note: string;
  seniority_signal: string;
  action_taken: string;
  next_question_text: string;
  next_question_audio_url?: string | null;
}

export interface RepeatResponse {
  last_question_text: string;
  last_question_audio_url?: string | null;
}

export interface SessionSummary {
  final_score: number;
  strengths: string[];
  weaknesses: string[];
  rewrite_advice: string[];
  hiring_signal: string;
  best_answer: string;
  weakest_answer: string;
  top_patterns_to_fix: string[];
}

export interface SessionTurnRead {
  id: number;
  question_text: string;
  answer_transcript: string;
  interviewer_reply_text: string;
  weak_note: string;
  seniority_signal: string;
  action_taken: string;
  created_at: string;
  score: ScoreSnapshot;
}

export interface SessionRead {
  id: number;
  created_at: string;
  mode: Mode;
  target_role: string;
  target_company?: string;
  round_type?: string;
  difficulty: string;
  opening_question: string;
  last_question_text: string;
  turns: SessionTurnRead[];
  summary?: SessionSummary | null;
}
