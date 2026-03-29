import { API_BASE_URL } from "./config";
import {
  RepeatResponse,
  SessionRead,
  SessionSummary,
  StartSessionPayload,
  StartSessionResponse,
  TurnResponse,
} from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function startSession(payload: StartSessionPayload): Promise<StartSessionResponse> {
  return request<StartSessionResponse>("/sessions/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function submitTurn(sessionId: number, fileUri: string, transcriptHint?: string): Promise<TurnResponse> {
  const formData = new FormData();
  formData.append("audio", {
    uri: fileUri,
    name: "answer.m4a",
    type: "audio/m4a",
  } as unknown as Blob);
  if (transcriptHint?.trim()) {
    formData.append("transcript_hint", transcriptHint.trim());
  }
  return request<TurnResponse>(`/sessions/${sessionId}/turn`, {
    method: "POST",
    body: formData,
  });
}

export async function repeatQuestion(sessionId: number): Promise<RepeatResponse> {
  return request<RepeatResponse>(`/sessions/${sessionId}/repeat`, { method: "POST" });
}

export async function endSession(sessionId: number): Promise<SessionSummary> {
  return request<SessionSummary>(`/sessions/${sessionId}/end`, { method: "POST" });
}

export async function getSession(sessionId: number): Promise<SessionRead> {
  return request<SessionRead>(`/sessions/${sessionId}`);
}
