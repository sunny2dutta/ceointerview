import { StatusBar } from "expo-status-bar";
import { useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Pressable,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { Audio } from "expo-av";

import { endSession, getSession, repeatQuestion, startSession, submitTurn } from "./src/api";
import { SessionRead, SessionSummary, StartSessionPayload, TurnResponse } from "./src/types";

const MODES: StartSessionPayload["mode"][] = ["executive", "board_challenge", "reflective_coach"];

export default function App() {
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [mode, setMode] = useState<StartSessionPayload["mode"]>("executive");
  const [targetRole, setTargetRole] = useState("CAIO");
  const [targetCompany, setTargetCompany] = useState("Acme");
  const [currentQuestion, setCurrentQuestion] = useState("");
  const [transcript, setTranscript] = useState("");
  const [lastTurn, setLastTurn] = useState<TurnResponse | null>(null);
  const [sessionSummary, setSessionSummary] = useState<SessionSummary | null>(null);
  const [history, setHistory] = useState<SessionRead | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const recordingRef = useRef<Audio.Recording | null>(null);
  const soundRef = useRef<Audio.Sound | null>(null);

  useEffect(() => {
    return () => {
      if (soundRef.current) {
        soundRef.current.unloadAsync();
      }
    };
  }, []);

  async function playAudio(uri?: string | null) {
    if (!uri) {
      return;
    }
    try {
      if (soundRef.current) {
        await soundRef.current.unloadAsync();
      }
      const { sound } = await Audio.Sound.createAsync({ uri });
      soundRef.current = sound;
      await sound.playAsync();
    } catch (_error) {
      // TTS is optional in the current scaffold; ignore playback failures until a real audio provider is wired.
    }
  }

  async function handleStart() {
    setIsBusy(true);
    setSessionSummary(null);
    try {
      const response = await startSession({
        mode,
        target_role: targetRole,
        target_company: targetCompany,
        difficulty: "standard",
        round_type: "behavioral",
      });
      setSessionId(response.session_id);
      setCurrentQuestion(response.opening_question);
      setTranscript("");
      setLastTurn(null);
      await playAudio(response.opening_audio_url);
      const session = await getSession(response.session_id);
      setHistory(session);
    } catch (error) {
      Alert.alert("Start failed", String(error));
    } finally {
      setIsBusy(false);
    }
  }

  async function beginRecording() {
    try {
      const permission = await Audio.requestPermissionsAsync();
      if (!permission.granted) {
        Alert.alert("Microphone required", "Enable microphone access to record answers.");
        return;
      }
      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: true,
      });
      const recording = new Audio.Recording();
      await recording.prepareToRecordAsync(Audio.RecordingOptionsPresets.HIGH_QUALITY);
      await recording.startAsync();
      recordingRef.current = recording;
      setIsRecording(true);
    } catch (error) {
      Alert.alert("Recording failed", String(error));
    }
  }

  async function stopRecordingAndUpload() {
    if (!recordingRef.current || !sessionId) {
      return;
    }
    setIsBusy(true);
    try {
      await recordingRef.current.stopAndUnloadAsync();
      const uri = recordingRef.current.getURI();
      recordingRef.current = null;
      setIsRecording(false);
      if (!uri) {
        throw new Error("Missing recording URI");
      }

      const response = await submitTurn(sessionId, uri, transcript);
      setLastTurn(response);
      setCurrentQuestion(response.next_question_text);
      setTranscript(response.transcript);
      await playAudio(response.next_question_audio_url);
      const session = await getSession(sessionId);
      setHistory(session);
    } catch (error) {
      Alert.alert("Upload failed", String(error));
    } finally {
      setIsBusy(false);
    }
  }

  async function handleRepeat() {
    if (!sessionId) {
      return;
    }
    setIsBusy(true);
    try {
      const response = await repeatQuestion(sessionId);
      setCurrentQuestion(response.last_question_text);
      await playAudio(response.last_question_audio_url);
    } catch (error) {
      Alert.alert("Repeat failed", String(error));
    } finally {
      setIsBusy(false);
    }
  }

  async function handleEnd() {
    if (!sessionId) {
      return;
    }
    setIsBusy(true);
    try {
      const summary = await endSession(sessionId);
      setSessionSummary(summary);
      const session = await getSession(sessionId);
      setHistory(session);
    } catch (error) {
      Alert.alert("End failed", String(error));
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <SafeAreaView style={styles.safeArea}>
      <StatusBar style="dark" />
      <ScrollView contentContainerStyle={styles.container}>
        <Text style={styles.title}>CEO Interview Coach</Text>
        <Text style={styles.subtitle}>Phone-first executive interview prep over a simple HTTP audio loop.</Text>

        <View style={styles.card}>
          <Text style={styles.sectionTitle}>Session Setup</Text>
          <View style={styles.modeRow}>
            {MODES.map((candidateMode) => (
              <Pressable
                key={candidateMode}
                onPress={() => setMode(candidateMode)}
                style={[styles.chip, mode === candidateMode && styles.chipActive]}
              >
                <Text style={[styles.chipText, mode === candidateMode && styles.chipTextActive]}>
                  {candidateMode.replaceAll("_", " ")}
                </Text>
              </Pressable>
            ))}
          </View>
          <TextInput style={styles.input} value={targetRole} onChangeText={setTargetRole} placeholder="Target role" />
          <TextInput
            style={styles.input}
            value={targetCompany}
            onChangeText={setTargetCompany}
            placeholder="Target company"
          />
          <Pressable style={styles.primaryButton} onPress={handleStart} disabled={isBusy}>
            <Text style={styles.primaryButtonText}>Start Session</Text>
          </Pressable>
        </View>

        <View style={styles.card}>
          <Text style={styles.sectionTitle}>Current Question</Text>
          <Text style={styles.question}>{currentQuestion || "Start a session to receive the opening question."}</Text>
          <TextInput
            style={[styles.input, styles.transcriptInput]}
            multiline
            value={transcript}
            onChangeText={setTranscript}
            placeholder="Transcript hint for local development fallback. In production this comes from STT."
          />
          <View style={styles.actionRow}>
            <Pressable
              style={[styles.primaryButton, !sessionId && styles.buttonDisabled]}
              onPress={isRecording ? stopRecordingAndUpload : beginRecording}
              disabled={!sessionId || isBusy}
            >
              <Text style={styles.primaryButtonText}>{isRecording ? "Stop + Upload" : "Record Answer"}</Text>
            </Pressable>
            <Pressable style={styles.secondaryButton} onPress={handleRepeat} disabled={!sessionId || isBusy}>
              <Text style={styles.secondaryButtonText}>Repeat Question</Text>
            </Pressable>
          </View>
          <Pressable style={styles.ghostButton} onPress={handleEnd} disabled={!sessionId || isBusy}>
            <Text style={styles.ghostButtonText}>End Session</Text>
          </Pressable>
        </View>

        {isBusy ? <ActivityIndicator size="large" color="#0d3b66" /> : null}

        {lastTurn ? (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Last Turn</Text>
            <Text style={styles.meta}>Transcript</Text>
            <Text style={styles.body}>{lastTurn.transcript}</Text>
            <Text style={styles.meta}>What weakened your answer</Text>
            <Text style={styles.body}>{lastTurn.feedback_note}</Text>
            <Text style={styles.meta}>Next question</Text>
            <Text style={styles.body}>{lastTurn.next_question_text}</Text>
            <Text style={styles.meta}>
              Overall {lastTurn.score_snapshot.overall}/10 · {lastTurn.seniority_signal} · {lastTurn.action_taken}
            </Text>
          </View>
        ) : null}

        {sessionSummary ? (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Session Summary</Text>
            <Text style={styles.meta}>Final score</Text>
            <Text style={styles.summaryScore}>{sessionSummary.final_score}/10</Text>
            <Text style={styles.meta}>Strongest signals</Text>
            <Text style={styles.body}>{sessionSummary.strengths.join(" ")}</Text>
            <Text style={styles.meta}>Weakest signals</Text>
            <Text style={styles.body}>{sessionSummary.weaknesses.join(" ")}</Text>
            <Text style={styles.meta}>Top 3 patterns to fix</Text>
            <Text style={styles.body}>{sessionSummary.top_patterns_to_fix.join(" ")}</Text>
          </View>
        ) : null}

        {history ? (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>History</Text>
            {history.turns.map((turn) => (
              <View key={turn.id} style={styles.historyItem}>
                <Text style={styles.meta}>Q</Text>
                <Text style={styles.body}>{turn.question_text}</Text>
                <Text style={styles.meta}>A</Text>
                <Text style={styles.body}>{turn.answer_transcript}</Text>
                <Text style={styles.meta}>Score {turn.score.overall}/10</Text>
              </View>
            ))}
          </View>
        ) : null}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: "#f4f1ea",
  },
  container: {
    padding: 20,
    gap: 16,
  },
  title: {
    fontSize: 32,
    fontWeight: "700",
    color: "#0d1b2a",
  },
  subtitle: {
    color: "#415a77",
    lineHeight: 20,
  },
  card: {
    backgroundColor: "#fffdf8",
    borderRadius: 20,
    padding: 18,
    borderWidth: 1,
    borderColor: "#d9d0c1",
    gap: 12,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: "700",
    color: "#0d1b2a",
  },
  modeRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  chip: {
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 999,
    backgroundColor: "#e9e2d5",
  },
  chipActive: {
    backgroundColor: "#0d3b66",
  },
  chipText: {
    color: "#3d405b",
    textTransform: "capitalize",
  },
  chipTextActive: {
    color: "#ffffff",
  },
  input: {
    borderWidth: 1,
    borderColor: "#d9d0c1",
    borderRadius: 14,
    paddingHorizontal: 14,
    paddingVertical: 12,
    backgroundColor: "#ffffff",
  },
  transcriptInput: {
    minHeight: 92,
    textAlignVertical: "top",
  },
  primaryButton: {
    backgroundColor: "#8d5524",
    borderRadius: 14,
    paddingHorizontal: 16,
    paddingVertical: 14,
    alignItems: "center",
    justifyContent: "center",
    flex: 1,
  },
  primaryButtonText: {
    color: "#ffffff",
    fontWeight: "700",
  },
  secondaryButton: {
    borderRadius: 14,
    paddingHorizontal: 16,
    paddingVertical: 14,
    alignItems: "center",
    justifyContent: "center",
    flex: 1,
    backgroundColor: "#e9e2d5",
  },
  secondaryButtonText: {
    color: "#0d1b2a",
    fontWeight: "600",
  },
  ghostButton: {
    paddingVertical: 12,
    alignItems: "center",
  },
  ghostButtonText: {
    color: "#7f1d1d",
    fontWeight: "700",
  },
  buttonDisabled: {
    opacity: 0.5,
  },
  question: {
    fontSize: 20,
    lineHeight: 28,
    color: "#0d1b2a",
  },
  actionRow: {
    flexDirection: "row",
    gap: 10,
  },
  meta: {
    color: "#6b7280",
    fontSize: 12,
    fontWeight: "700",
    textTransform: "uppercase",
    letterSpacing: 0.8,
  },
  body: {
    color: "#102a43",
    lineHeight: 22,
  },
  summaryScore: {
    fontSize: 36,
    fontWeight: "800",
    color: "#0d3b66",
  },
  historyItem: {
    borderTopWidth: 1,
    borderTopColor: "#eee6da",
    paddingTop: 12,
    gap: 6,
  },
});
