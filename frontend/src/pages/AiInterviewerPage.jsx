import { useEffect, useRef, useState } from 'react';
import {
  Bot,
  CheckCircle2,
  Clock,
  Flag,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  ShieldAlert,
  Sparkles,
  User,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { api } from '../api';

const EXAM_DURATION_SEC = 12 * 60;

export default function AiInterviewerPage({ data, onRefresh }) {
  const { roles, profile } = data;
  const [roleId, setRoleId] = useState(
    roles?.find((r) => r.title === profile?.target_role)?.id || roles?.[0]?.id || 'ml_engineer'
  );
  const [interviewType, setInterviewType] = useState('Technical');
  const [mode, setMode] = useState('Live Adaptive');
  const [session, setSession] = useState(null);
  const [answer, setAnswer] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState('');
  const [elapsedSec, setElapsedSec] = useState(0);
  const [restartCount, setRestartCount] = useState(0);
  const [history, setHistory] = useState([]);

  // Live Voice Bot (TTS + STT + Hands-Free Conversational Loop) state
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [handsFree, setHandsFree] = useState(false);
  const [botSpeaking, setBotSpeaking] = useState(false);
  const [listening, setListening] = useState(false);
  const [speechSupported] = useState(
    () => typeof window !== 'undefined' && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition)
  );

  const autoFinishedRef = useRef(false);
  const recognitionRef = useRef(null);
  const lastSpokenTurnRef = useRef('');
  const silenceTimerRef = useRef(null);
  const sessionRef = useRef(null);
  const handsFreeRef = useRef(false);

  sessionRef.current = session;
  handsFreeRef.current = handsFree;

  const cleanForSpeech = (rawText, turnNum = 1) => {
    const plain = rawText
      .replace(/`([^`]+)`/g, '$1')
      .replace(/\*\*/g, '')
      .replace(/\n+/g, '. ')
      .replace(/\b1\.\s*/g, 'First, ')
      .replace(/\b2\.\s*/g, 'Second, ')
      .replace(/\b3\.\s*/g, 'Third, ')
      .trim();
    if (turnNum === 1) {
      return `Hi! Thanks for joining today. Here is your first question. ${plain}`;
    }
    return `Got it, thanks for sharing that. Here is my next question. ${plain}`;
  };

  const pickNaturalVoice = () => {
    if (typeof window === 'undefined' || !window.speechSynthesis) return null;
    const voices = window.speechSynthesis.getVoices() || [];
    const preferred = [
      'Microsoft Aria Online',
      'Microsoft Jenny Online',
      'Microsoft Guy Online',
      'Google US English',
      'Google UK English Female',
      'Natural',
    ];
    for (const name of preferred) {
      const match = voices.find((v) => v.name.includes(name) && v.lang.startsWith('en'));
      if (match) return match;
    }
    return voices.find((v) => v.lang.startsWith('en')) || null;
  };

  const speakText = (text, turnNum = 1, autoListenAfter = false) => {
    if (!voiceEnabled || typeof window === 'undefined' || !window.speechSynthesis || !text) return;
    window.speechSynthesis.cancel();
    const spoken = cleanForSpeech(text, turnNum);
    const utter = new SpeechSynthesisUtterance(spoken);
    const voice = pickNaturalVoice();
    if (voice) utter.voice = voice;
    utter.rate = 0.98;
    utter.pitch = 1.02;
    utter.onstart = () => setBotSpeaking(true);
    utter.onend = () => {
      setBotSpeaking(false);
      if (autoListenAfter && handsFreeRef.current && sessionRef.current?.status === 'active') {
        startMicCapture(true);
      }
    };
    utter.onerror = () => setBotSpeaking(false);
    window.speechSynthesis.speak(utter);
  };

  const stopSpeaking = () => {
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    setBotSpeaking(false);
  };

  const stopListening = () => {
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    setListening(false);
  };

  const submitAnswerDirect = async (textToSend) => {
    const activeSess = sessionRef.current;
    if (!textToSend.trim() || !activeSess || activeSess.status !== 'active') return;
    stopListening();
    stopSpeaking();
    setSubmitting(true);
    setError('');
    try {
      const res = await api.sendInterviewTurn(activeSess.session_id, textToSend.trim());
      setSession({ ...activeSess, ...res });
      setAnswer('');
      if (res.status === 'completed') {
        await loadHistory();
        await onRefresh(true);
      }
    } catch (err) {
      setError(err.message || 'Failed to evaluate answer.');
    } finally {
      setSubmitting(false);
    }
  };

  const startMicCapture = (autoSubmitOnPause = false) => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      setError('Speech recognition is not supported in this browser. Please use Chrome or Edge, or type your answer.');
      return;
    }
    stopSpeaking();
    stopListening();
    setError('');

    const rec = new SpeechRec();
    rec.lang = 'en-US';
    rec.continuous = true;
    rec.interimResults = true;

    const baseText = answer.trim() ? `${answer.trim()} ` : '';
    let finalTranscript = '';

    rec.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalTranscript += `${chunk} `;
        } else {
          interim += chunk;
        }
      }
      const combined = (baseText + finalTranscript + interim).trimStart();
      setAnswer(combined);

      if (autoSubmitOnPause && combined.trim().length > 10) {
        if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = setTimeout(() => {
          submitAnswerDirect(combined);
        }, 2400);
      }
    };

    rec.onerror = (ev) => {
      if (ev.error !== 'aborted') {
        setError(`Microphone error: ${ev.error}. Ensure microphone permission is allowed.`);
      }
      setListening(false);
    };

    rec.onend = () => {
      setListening(false);
    };

    recognitionRef.current = rec;
    rec.start();
    setListening(true);
  };

  const toggleMic = () => {
    if (listening) {
      stopListening();
      return;
    }
    startMicCapture(handsFree);
  };

  // Preload browser speech voices
  useEffect(() => {
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.getVoices();
    }
    return () => {
      stopSpeaking();
      stopListening();
    };
  }, []);

  // Automatically speak the latest interviewer question when a new turn arrives
  useEffect(() => {
    if (!session || session.status !== 'active' || !voiceEnabled) return;
    const latestBot = [...(session.transcript || [])].reverse().find((t) => t.sender === 'interviewer');
    if (!latestBot) return;
    const key = `${session.session_id}_${latestBot.turn}_${latestBot.text}`;
    if (lastSpokenTurnRef.current !== key) {
      lastSpokenTurnRef.current = key;
      speakText(latestBot.text, latestBot.turn, handsFree);
    }
  }, [session, voiceEnabled, handsFree]);

  const loadHistory = async () => {
    try {
      const res = await api.getInterviewHistory();
      setHistory((res.sessions || []).filter((s) => s.status !== 'restarted'));
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  useEffect(() => {
    if (!session || session.status !== 'active') return undefined;
    const id = setInterval(() => {
      setElapsedSec((s) => s + 1);
    }, 1000);
    return () => clearInterval(id);
  }, [session?.session_id, session?.status]);

  useEffect(() => {
    if (
      session?.status === 'active' &&
      session?.mode === 'Assessment' &&
      elapsedSec >= EXAM_DURATION_SEC &&
      !autoFinishedRef.current
    ) {
      autoFinishedRef.current = true;
      handleFinishExam();
    }
  }, [elapsedSec, session]);

  const handleStart = async (isRestart = false) => {
    stopSpeaking();
    stopListening();
    setStarting(true);
    setError('');
    autoFinishedRef.current = false;
    lastSpokenTurnRef.current = '';
    try {
      const prevPrompts =
        isRestart && session?.transcript
          ? session.transcript.filter((t) => t.sender === 'interviewer').map((t) => t.text)
          : [];
      const nextOffset = isRestart ? restartCount + 1 : 0;
      const res = await api.startInterview(roleId, interviewType, mode, {
        exclude_prompts: prevPrompts,
        rotate_offset: nextOffset,
        previous_session_id: isRestart ? session?.session_id : null,
      });
      setSession(res);
      setAnswer('');
      setElapsedSec(0);
      setRestartCount(nextOffset);
      await loadHistory();
    } catch (err) {
      setError(err.message || 'Could not start interview session.');
    } finally {
      setStarting(false);
    }
  };

  const handleSend = async (e) => {
    e.preventDefault();
    if (!answer.trim() || !session || submitting) return;
    stopListening();
    stopSpeaking();
    setSubmitting(true);
    setError('');
    try {
      const res = await api.sendInterviewTurn(session.session_id, answer.trim());
      setSession({ ...session, ...res });
      setAnswer('');
      if (res.status === 'completed') {
        await loadHistory();
        await onRefresh(true);
      }
    } catch (err) {
      setError(err.message || 'Failed to evaluate answer.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleFinishExam = async () => {
    if (!session || session.status !== 'active') return;
    stopListening();
    stopSpeaking();
    setSubmitting(true);
    setError('');
    try {
      const res = await api.finishInterview(session.session_id);
      setSession({ ...session, ...res });
      setAnswer('');
      await loadHistory();
      await onRefresh(true);
    } catch (err) {
      setError(err.message || 'Failed to finalize exam.');
    } finally {
      setSubmitting(false);
    }
  };

  const formatTime = (sec) => {
    const safe = Math.max(0, sec);
    return `${String(Math.floor(safe / 60)).padStart(2, '0')}:${String(safe % 60).padStart(2, '0')}`;
  };

  const isExam = session?.mode === 'Assessment';
  const remainingSec = Math.max(0, EXAM_DURATION_SEC - elapsedSec);
  const currentTurn = session ? session.transcript.filter((t) => t.sender === 'interviewer').length : 0;
  const totalQuestions = session?.total_questions || 4;
  const candidateTurnsCount = session ? session.transcript.filter((t) => t.sender === 'candidate').length : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 04</span>
          <h2 className="text-2xl font-bold text-slate-900">Conversational Live Voice &amp; Text AI Interviewer</h2>
          <p className="text-sm text-slate-500">
            The AI interviewer speaks questions aloud and listens to your spoken or typed answers across Practice, Exam, and Live Adaptive modes.
          </p>
        </div>

        <div className="flex flex-wrap gap-2 self-start">
          <button
            type="button"
            onClick={() => {
              if (voiceEnabled) {
                stopSpeaking();
                setHandsFree(false);
              }
              setVoiceEnabled(!voiceEnabled);
            }}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold border inline-flex items-center gap-1.5 ${
              voiceEnabled
                ? 'bg-indigo-50 text-indigo-700 border-indigo-200'
                : 'bg-white text-slate-600 border-slate-200'
            }`}
          >
            {voiceEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            {voiceEnabled ? 'Bot Voice: ON' : 'Bot Voice: MUTED'}
          </button>

          {speechSupported && (
            <button
              type="button"
              onClick={() => {
                const next = !handsFree;
                setHandsFree(next);
                if (next && !voiceEnabled) setVoiceEnabled(true);
                if (!next) stopListening();
              }}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold border inline-flex items-center gap-1.5 ${
                handsFree
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-white text-slate-600 border-slate-200'
              }`}
            >
              <Mic className="w-4 h-4" />
              {handsFree ? 'Hands-Free Call: ON' : 'Hands-Free Call: OFF'}
            </button>
          )}
        </div>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Target Role</label>
          <select
            value={roleId}
            onChange={(e) => setRoleId(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
          >
            {(roles || []).map((r) => (
              <option key={r.id} value={r.id}>
                {r.title}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Interview Type</label>
          <select
            value={interviewType}
            onChange={(e) => setInterviewType(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
          >
            {['Technical', 'Resume-Based', 'Behavioral', 'HR'].map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Interview Mode</label>
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
          >
            <option value="Practice">Practice (Instant Feedback)</option>
            <option value="Assessment">Assessment (Timed Exam)</option>
            <option value="Live Adaptive">Live Adaptive (Dynamic Follow-ups)</option>
          </select>
        </div>

        <button
          onClick={() => handleStart(session?.status === 'active')}
          disabled={starting}
          className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold hover:opacity-95 inline-flex items-center gap-1.5 disabled:opacity-60"
        >
          {session?.status === 'active' && <RotateCcw className="w-4 h-4" />}
          {starting
            ? 'Starting...'
            : session?.status === 'active'
            ? 'Restart With New Questions'
            : 'Start Interview Session'}
        </button>

        {session && (
          <div className="ml-auto flex flex-wrap items-center gap-2">
            {botSpeaking && (
              <span className="px-2.5 py-1.5 rounded-xl bg-violet-100 text-violet-700 text-xs font-bold animate-pulse">
                Bot Speaking...
              </span>
            )}
            {session.status === 'active' && (
              <span className="px-3 py-2 rounded-xl bg-indigo-50 text-indigo-700 text-xs font-bold">
                Question {currentTurn} / {totalQuestions}
              </span>
            )}
            <div
              className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold ${
                isExam && session.status === 'active' && remainingSec <= 120
                  ? 'bg-rose-100 text-rose-700'
                  : 'bg-slate-100 text-slate-700'
              }`}
            >
              <Clock className="w-4 h-4 text-indigo-600" />
              <span>{isExam && session.status === 'active' ? `Left: ${formatTime(remainingSec)}` : formatTime(elapsedSec)}</span>
              <span className="px-2 py-0.5 rounded-full bg-white text-indigo-700">{session.status}</span>
            </div>
            {session.status === 'active' && candidateTurnsCount > 0 && (
              <button
                onClick={handleFinishExam}
                disabled={submitting}
                className="px-4 py-2 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white text-xs font-semibold hover:brightness-105 inline-flex items-center gap-1 transition shadow-sm"
              >
                <Flag className="w-3.5 h-3.5" /> End &amp; Grade
              </button>
            )}
          </div>
        )}
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
          {error}
        </div>
      )}

      {isExam && session?.status === 'active' && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0" />
          <span>
            <strong>Assessment (Exam) Mode Active:</strong> Per-question scores and hints are locked during the 12-minute exam. Full 6-metric grading unlocks once all questions are completed or you click <strong>End &amp; Grade</strong>.
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col min-h-[460px]">
          {!session ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center py-12">
              <Bot className="w-10 h-10 text-indigo-600 mb-3" />
              <h3 className="font-bold text-slate-800">Ready to begin your live voice or text interview</h3>
              <p className="text-xs text-slate-500 max-w-md mt-1">
                The AI bot will speak each question aloud (when Bot Voice is ON), and you can click the Microphone button to answer by voice or type directly.
              </p>
            </div>
          ) : (
            <>
              <div className="flex-1 space-y-4 overflow-y-auto max-h-[440px] pr-1">
                {session.transcript.map((turn, idx) => (
                  <div
                    key={idx}
                    className={`flex gap-3 ${turn.sender === 'candidate' ? 'flex-row-reverse' : ''}`}
                  >
                    <div
                      className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${
                        turn.sender === 'interviewer' ? 'bg-indigo-600 text-white' : 'bg-slate-200 text-slate-700'
                      }`}
                    >
                      {turn.sender === 'interviewer' ? <Bot className="w-4 h-4" /> : <User className="w-4 h-4" />}
                    </div>
                    <div
                      className={`max-w-[82%] rounded-2xl p-4 text-sm ${
                        turn.sender === 'interviewer'
                          ? 'bg-indigo-50/70 border border-indigo-100 text-slate-900'
                          : 'bg-slate-100 text-slate-900'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        {turn.difficulty && (
                          <div className="text-[10px] font-bold uppercase text-indigo-600">
                            Turn {turn.turn} • {turn.difficulty}
                          </div>
                        )}
                        {turn.sender === 'interviewer' && (
                          <button
                            type="button"
                            onClick={() => speakText(turn.text, turn.turn, false)}
                            className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 inline-flex items-center gap-1"
                            title="Replay question audio"
                          >
                            <Volume2 className="w-3.5 h-3.5" /> Listen
                          </button>
                        )}
                      </div>
                      <p className="whitespace-pre-wrap">{turn.text}</p>
                      {turn.sender === 'interviewer' && turn.focus_guide && (
                        <div className="mt-2.5 text-xs text-indigo-800 bg-white/80 border border-indigo-100 rounded-lg px-3 py-2">
                          <strong>What to cover:</strong> {turn.focus_guide}
                        </div>
                      )}

                      {turn.evaluation && (session.mode !== 'Assessment' || session.status === 'completed') && (
                        <div className="mt-3 pt-2.5 border-t border-slate-200/80 text-xs space-y-1">
                          <div className="font-bold text-indigo-700 flex items-center gap-1">
                            {turn.evaluation.overall_score !== null ? (
                              <>
                                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                                <span>
                                  Score: {turn.evaluation.overall_score}/100 ({turn.evaluation.mode})
                                </span>
                              </>
                            ) : (
                              <span>{turn.evaluation.mode}</span>
                            )}
                          </div>
                          {turn.evaluation.feedback?.map((f, fi) => (
                            <div key={fi} className="text-slate-600">• {f}</div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {session.status === 'active' ? (
                <form onSubmit={handleSend} className="mt-4 pt-4 border-t border-slate-100 space-y-2">
                  {listening && (
                    <div className="text-xs font-semibold text-rose-600 flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-rose-600 animate-ping" />
                      Listening... speak your answer clearly, then click Stop Mic or Submit.
                    </div>
                  )}
                  <div className="flex gap-2">
                    <textarea
                      rows={3}
                      value={answer}
                      onChange={(e) => setAnswer(e.target.value)}
                      placeholder="Speak using the Mic button or type your structured answer here..."
                      className="flex-1 rounded-xl border border-slate-200 p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                    <div className="flex flex-col gap-2">
                      <button
                        type="button"
                        onClick={toggleMic}
                        disabled={!speechSupported}
                        title={speechSupported ? 'Speak your answer' : 'Speech recognition requires Chrome or Edge'}
                        className={`px-4 py-2 rounded-xl font-semibold text-xs inline-flex items-center justify-center gap-1.5 border transition ${
                          listening
                            ? 'bg-rose-600 text-white border-rose-600'
                            : 'bg-slate-100 text-slate-700 border-slate-200 hover:bg-slate-200 disabled:opacity-50'
                        }`}
                      >
                        {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                        {listening ? 'Stop Mic' : 'Speak'}
                      </button>
                      <button
                        type="submit"
                        disabled={submitting || !answer.trim()}
                        className="flex-1 px-4 rounded-xl bg-indigo-600 text-white font-semibold text-sm hover:bg-indigo-700 disabled:opacity-50 inline-flex items-center justify-center gap-1.5"
                      >
                        <Send className="w-4 h-4" /> {submitting ? '...' : 'Submit'}
                      </button>
                    </div>
                  </div>
                </form>
              ) : (
                <div className="mt-4 p-4 rounded-xl bg-emerald-50 border border-emerald-200">
                  <div className="flex items-center justify-between">
                    <div className="font-bold text-emerald-900 flex items-center gap-1.5">
                      <Sparkles className="w-4 h-4" /> Final {session.mode === 'Assessment' ? 'Exam' : 'Session'} Report
                    </div>
                    <div className="text-xl font-bold text-emerald-700">{session.overall_score}/100</div>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 mt-3">
                    {Object.entries(session.summary?.metrics || {}).map(([k, v]) => (
                      <div key={k} className="bg-white rounded-lg p-2.5 border border-emerald-100">
                        <div className="text-[10px] uppercase font-semibold text-slate-500">{k.replace('_', ' ')}</div>
                        <div className="text-sm font-bold text-slate-900">{v}/100</div>
                      </div>
                    ))}
                  </div>
                  <div className="mt-2.5 text-xs text-emerald-900 space-y-1">
                    {session.summary?.summary_notes?.map((n, i) => (
                      <div key={i}>• {n}</div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>

        {/* Past Sessions */}
        <div className="lg:col-span-4 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-3">
          <h3 className="font-bold text-slate-900">Recent Interview Sessions</h3>
          <div className="space-y-2.5 max-h-[420px] overflow-y-auto">
            {history.length ? (
              history.map((h) => (
                <div key={h.id} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-800">{h.role_title}</span>
                    <span className="text-xs font-bold text-indigo-600">{h.overall_score}/100</span>
                  </div>
                  <div className="text-[11px] text-slate-500 mt-1">
                    {h.interview_type} • {h.mode} • {h.status}
                  </div>
                </div>
              ))
            ) : (
              <p className="text-xs text-slate-400">No interview sessions recorded yet.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
