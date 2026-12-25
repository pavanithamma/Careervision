import { useEffect, useRef, useState } from 'react';
import Editor from '@monaco-editor/react';
import {
  AlertTriangle,
  Bot,
  Camera,
  CheckCircle2,
  Clock,
  Code2,
  Flag,
  Maximize2,
  Play,
  Send,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import { useTheme } from '../context/ThemeContext';

const EXAM_SECONDS = 20 * 60;

export default function LiveExamShell({ config, onExitExam, onRefresh }) {
  const { isDark } = useTheme();
  const { roleId, roleTitle, interviewType, includeDsa, preflightStream } = config;
  const sessionKeyRef = useRef(`exam_${Date.now()}`);

  const [activeTab, setActiveTab] = useState('qa'); // 'qa' | 'dsa'
  const [phase, setPhase] = useState('loading'); // 'loading' | 'active' | 'report'
  const [error, setError] = useState('');

  // Interview Q&A state
  const [interviewSession, setInterviewSession] = useState(null);
  const [answer, setAnswer] = useState('');
  const [submittingQa, setSubmittingQa] = useState(false);

  // DSA Coding state
  const [problems, setProblems] = useState([]);
  const [problemId, setProblemId] = useState('');
  const [language, setLanguage] = useState('python');
  const [code, setCode] = useState('');
  const [runningCode, setRunningCode] = useState(false);
  const [codeResult, setCodeResult] = useState(null);
  const [submittedCodeResult, setSubmittedCodeResult] = useState(null);

  // Timer & Proctoring state
  const [remainingSec, setRemainingSec] = useState(EXAM_SECONDS);
  const [isFullscreen, setIsFullscreen] = useState(Boolean(document.fullscreenElement));
  const [focusOk, setFocusOk] = useState(true);
  const [cameraOk, setCameraOk] = useState(false);
  const [faceStatus, setFaceStatus] = useState('Checking camera...');
  const [liveWarning, setLiveWarning] = useState('');
  const [terminationReason, setTerminationReason] = useState('');
  const [events, setEvents] = useState([]);
  const [reviewCount, setReviewCount] = useState(0);

  const videoRef = useRef(null);
  const streamRef = useRef(preflightStream || null);
  const armedRef = useRef(false);
  const wasFullscreenRef = useRef(Boolean(document.fullscreenElement));
  const finishedRef = useRef(false);
  const lastAlertTimeRef = useRef({});

  const logEventWithCooldown = (eventType, severity, details, cooldownMs = 0) => {
    const now = Date.now();
    if (cooldownMs > 0 && now - (lastAlertTimeRef.current[eventType] || 0) < cooldownMs) {
      return;
    }
    lastAlertTimeRef.current[eventType] = now;
    if (severity === 'warning' || severity === 'high') {
      setLiveWarning(details);
    }
    logEvent(eventType, severity, details);
  };

  const logEvent = async (eventType, severity, details) => {
    try {
      const res = await api.logProctoringEvent({
        session_key: sessionKeyRef.current,
        event_type: eventType,
        severity,
        details,
      });
      setEvents(res.events || []);
      setReviewCount(res.review_count || 0);
    } catch {
      // ignore transient logging errors
    }
  };

  // Initialize Exam session, DSA problems, Webcam, and Fullscreen
  useEffect(() => {
    let cancelled = false;

    async function bootExam() {
      try {
        // 1. Start fresh Adaptive Assessment interview + fetch unique Exam DSA challenge in parallel
        const [intRes, examDsaRes, dsaListRes] = await Promise.all([
          api.startInterview(roleId, interviewType || 'Technical', 'Assessment'),
          includeDsa ? api.getExamDsaChallenge(roleId).catch(() => ({ problem: null })) : Promise.resolve({ problem: null }),
          includeDsa ? api.getDsaProblems() : Promise.resolve({ problems: [] }),
        ]);
        if (cancelled) return;
        setInterviewSession(intRes);

        if (includeDsa) {
          const baseList = dsaListRes.problems || [];
          const examProb = examDsaRes?.problem;
          const merged = examProb && !baseList.some((p) => p.id === examProb.id) ? [examProb, ...baseList] : baseList;
          setProblems(merged);
          const pick = examProb || merged.find((p) => p.id === dsaListRes.recommended_problem_id) || merged[0];
          if (pick) {
            setProblemId(pick.id);
            setCode(pick.starter_code.python || '');
          }
        }

        // 2. Attach preflight camera stream or request once before arming blur checks
        if (!streamRef.current && navigator.mediaDevices?.getUserMedia) {
          try {
            streamRef.current = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
          } catch {
            streamRef.current = null;
          }
        }
        if (streamRef.current) {
          setCameraOk(true);
          setFaceStatus('Camera Active');
          if (videoRef.current) {
            videoRef.current.srcObject = streamRef.current;
          }
        } else {
          setCameraOk(false);
          setFaceStatus('No Camera / Permission Denied');
          setLiveWarning('Warning: Webcam is not active. Please enable camera access for proctored verification.');
          await logEvent('camera_missing', 'warning', 'Webcam unavailable or permission denied during exam.');
        }

        await logEvent('exam_started', 'info', `Proctored exam started for ${roleTitle}.`);
        setPhase('active');

        // 3. Arm proctoring listeners & lock Escape key if already in fullscreen
        if (document.fullscreenElement) {
          wasFullscreenRef.current = true;
          navigator.keyboard?.lock?.(['Escape']).catch(() => {});
        }
        setTimeout(() => {
          if (!cancelled) {
            armedRef.current = true;
            const fsNow = Boolean(document.fullscreenElement);
            setIsFullscreen(fsNow);
            if (fsNow) {
              wasFullscreenRef.current = true;
            }
          }
        }, 1200);
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Failed to launch proctored exam.');
          setPhase('active');
        }
      }
    }

    bootExam();

    return () => {
      cancelled = true;
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      navigator.keyboard?.unlock?.();
    };
  }, []);

  // Re-attach video stream once <video> mounts in active phase
  useEffect(() => {
    if (phase === 'active' && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [phase]);

  // Browser focus, fullscreen, and clipboard proctoring listeners (only when armed)
  useEffect(() => {
    if (phase !== 'active') return undefined;

    const onVisibility = () => {
      if (!armedRef.current) return;
      if (document.hidden) {
        setFocusOk(false);
        logEvent('tab_switch', 'warning', 'Switched away from the exam tab.');
      } else {
        setFocusOk(true);
      }
    };
    const onBlur = () => {
      if (!armedRef.current) return;
      setFocusOk(false);
      logEvent('window_blur', 'warning', 'Exam window lost focus.');
    };
    const onFocus = () => setFocusOk(true);
    const onCopy = () => {
      if (armedRef.current) logEvent('copy_event', 'warning', 'Copy action detected during exam.');
    };
    const onPaste = () => {
      if (armedRef.current && activeTab === 'qa') {
        logEvent('paste_event', 'warning', 'Paste action detected in Q&A response.');
      }
    };
    const onFsChange = () => {
      const fs = Boolean(document.fullscreenElement);
      setIsFullscreen(fs);
      if (fs) {
        wasFullscreenRef.current = true;
        navigator.keyboard?.lock?.(['Escape']).catch(() => {});
        return;
      }
      if (wasFullscreenRef.current && !finishedRef.current) {
        finishedRef.current = true;
        armedRef.current = false;
        logEvent(
          'fullscreen_exit',
          'high',
          'Exited locked fullscreen (Esc or Exit Fullscreen) — proctored exam automatically terminated and submitted.'
        );
        handleFinishExam(
          'Exam Terminated: You exited the locked fullscreen screen (Esc pressed). Your test has been automatically ended and submitted.'
        );
      }
    };
    const onKeyDown = (e) => {
      if (e.key === 'Escape' || e.key === 'F11') {
        e.preventDefault();
        e.stopPropagation();
      }
    };

    document.addEventListener('visibilitychange', onVisibility);
    window.addEventListener('blur', onBlur);
    window.addEventListener('focus', onFocus);
    document.addEventListener('copy', onCopy);
    document.addEventListener('paste', onPaste);
    document.addEventListener('fullscreenchange', onFsChange);
    window.addEventListener('keydown', onKeyDown, true);

    return () => {
      document.removeEventListener('visibilitychange', onVisibility);
      window.removeEventListener('blur', onBlur);
      window.removeEventListener('focus', onFocus);
      document.removeEventListener('copy', onCopy);
      document.removeEventListener('paste', onPaste);
      document.removeEventListener('fullscreenchange', onFsChange);
      window.removeEventListener('keydown', onKeyDown, true);
    };
  }, [phase, activeTab]);

  // Periodic local webcam brightness, center-frame face presence & FaceDetector check
  useEffect(() => {
    if (phase !== 'active' || !cameraOk) return undefined;
    const canvas = document.createElement('canvas');
    canvas.width = 64;
    canvas.height = 48;
    const ctx = canvas.getContext('2d');
    const detector = typeof window.FaceDetector === 'function' ? new window.FaceDetector() : null;
    let consecutiveNoFace = 0;

    const id = setInterval(async () => {
      const vid = videoRef.current;
      if (!vid || vid.readyState < 2 || !ctx) return;
      ctx.drawImage(vid, 0, 0, 64, 48);
      const pixels = ctx.getImageData(0, 0, 64, 48).data;

      let sumLuma = 0;
      let centerSkinPixels = 0;
      let centerPixels = 0;

      for (let y = 0; y < 48; y += 1) {
        for (let x = 0; x < 64; x += 1) {
          const idx = (y * 64 + x) * 4;
          const r = pixels[idx];
          const g = pixels[idx + 1];
          const b = pixels[idx + 2];
          const luma = 0.299 * r + 0.587 * g + 0.114 * b;
          sumLuma += luma;

          // Center 50% bounding box for YCbCr skin-tone presence fallback
          if (x >= 16 && x <= 48 && y >= 8 && y <= 40) {
            centerPixels += 1;
            const cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b;
            const cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b;
            if (luma > 35 && cb >= 77 && cb <= 127 && cr >= 133 && cr <= 175) {
              centerSkinPixels += 1;
            }
          }
        }
      }

      const avgLuma = sumLuma / (64 * 48);
      if (avgLuma < 15) {
        setFaceStatus('Camera Obstructed / Dark');
        if (armedRef.current) {
          logEventWithCooldown(
            'camera_obstructed',
            'warning',
            'Warning: Camera appears covered or too dark. Uncover your webcam.',
            8000
          );
        }
        return;
      }

      let faceDetected = false;
      let multiCount = 0;

      if (detector) {
        try {
          const faces = await detector.detect(vid);
          if (faces.length === 1) faceDetected = true;
          else if (faces.length > 1) {
            faceDetected = true;
            multiCount = faces.length;
          }
        } catch {
          // Fallback to YCbCr presence ratio if FaceDetector throws on device
          faceDetected = centerSkinPixels / Math.max(1, centerPixels) >= 0.05;
        }
      } else {
        faceDetected = centerSkinPixels / Math.max(1, centerPixels) >= 0.05;
      }

      if (multiCount > 1) {
        consecutiveNoFace = 0;
        setFaceStatus(`Multiple Faces (${multiCount})`);
        if (armedRef.current) {
          logEventWithCooldown(
            'multiple_faces',
            'warning',
            `Warning: ${multiCount} faces detected in camera frame. Only the candidate should be visible.`,
            8000
          );
        }
      } else if (!faceDetected) {
        consecutiveNoFace += 1;
        setFaceStatus('No Face Detected');
        if (armedRef.current && consecutiveNoFace >= 2) {
          logEventWithCooldown(
            'no_face_detected',
            'warning',
            'Warning: No face detected in camera frame. Please stay centered in front of the webcam.',
            8000
          );
        }
      } else {
        consecutiveNoFace = 0;
        setFaceStatus('Face Detected');
      }
    }, 2500);

    return () => clearInterval(id);
  }, [phase, cameraOk]);

  // Exam countdown timer
  useEffect(() => {
    if (phase !== 'active') return undefined;
    const id = setInterval(() => {
      setRemainingSec((prev) => {
        if (prev <= 1) {
          if (!finishedRef.current) {
            finishedRef.current = true;
            handleFinishExam();
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [phase]);

  const handleEnterFullscreen = async () => {
    try {
      await document.documentElement.requestFullscreen();
      await navigator.keyboard?.lock?.(['Escape']).catch(() => {});
      wasFullscreenRef.current = true;
      setIsFullscreen(true);
    } catch {
      // ignore if blocked
    }
  };

  const handleQaSubmit = async (e) => {
    e.preventDefault();
    if (!answer.trim() || !interviewSession || submittingQa) return;
    setSubmittingQa(true);
    setError('');
    try {
      const res = await api.sendInterviewTurn(interviewSession.session_id, answer.trim());
      setInterviewSession({ ...interviewSession, ...res });
      setAnswer('');
      if (res.status === 'completed' && includeDsa) {
        setActiveTab('dsa');
      }
    } catch (err) {
      setError(err.message || 'Failed to submit exam answer.');
    } finally {
      setSubmittingQa(false);
    }
  };

  const handleRunOrSubmitDsa = async (mode) => {
    if (!problemId) return;
    setRunningCode(true);
    setError('');
    try {
      const res = await api.executeCode({
        problem_id: problemId,
        language,
        code,
        mode,
        assessment_mode: true,
      });
      setCodeResult(res);
      if (mode === 'submit') {
        setSubmittedCodeResult(res);
      }
    } catch (err) {
      setError(err.message || 'Code execution failed.');
    } finally {
      setRunningCode(false);
    }
  };

  const handleFinishExam = async (autoTerminateMsg = '') => {
    const reason = typeof autoTerminateMsg === 'string' ? autoTerminateMsg : '';
    finishedRef.current = true;
    armedRef.current = false;
    if (reason) {
      setTerminationReason(reason);
    }
    setSubmittingQa(true);
    try {
      if (interviewSession?.session_id) {
        const fin = await api.finishInterview(interviewSession.session_id);
        setInterviewSession((prev) => ({ ...prev, ...fin }));
      }
      await logEvent(
        reason ? 'exam_terminated' : 'exam_submitted',
        reason ? 'high' : 'info',
        reason || 'Candidate submitted proctored exam.'
      );
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      navigator.keyboard?.unlock?.();
      if (document.fullscreenElement) {
        await document.exitFullscreen().catch(() => {});
      }
      setPhase('report');
      if (onRefresh) {
        onRefresh();
      }
    } catch (err) {
      setError(err.message || 'Error finalizing exam.');
      setPhase('report');
    } finally {
      setSubmittingQa(false);
    }
  };

  const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
  const currentProblem = problems.find((p) => p.id === problemId);

  if (phase === 'loading') {
    return (
      <div className="min-h-screen cv-mesh-bg cv-app-shell text-[var(--cv-ink)] flex flex-col items-center justify-center gap-3">
        <ShieldCheck className="w-10 h-10 text-[var(--cv-accent)]" />
        <p className="text-sm font-semibold text-[var(--cv-muted)]">Initializing Fullscreen Proctored Exam Environment...</p>
      </div>
    );
  }

  if (phase === 'report') {
    return (
      <div className="min-h-screen cv-mesh-bg cv-app-shell p-6 lg:p-10">
        <div className="max-w-4xl mx-auto cv-glass-card rounded-2xl p-8 shadow-sm space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-100 pb-5">
            <div>
              <span
                className={`text-xs font-bold uppercase px-3 py-1 rounded-full ${
                  terminationReason ? 'text-rose-700 bg-rose-50' : 'text-emerald-700 bg-emerald-50'
                }`}
              >
                {terminationReason ? 'Exam Auto-Terminated (Fullscreen Exit)' : 'Proctored Exam Complete'}
              </span>
              <h2 className="text-2xl font-bold text-slate-900 mt-2">{roleTitle} — Official Exam Report</h2>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => onExitExam('dashboard')}
                className="px-4 py-2.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-sm font-semibold"
              >
                Back to Overview
              </button>
              <button
                onClick={() => onExitExam('analytics')}
                className="px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
              >
                Exit to Performance Analytics
              </button>
            </div>
          </div>

          {terminationReason && (
            <div className="p-4 rounded-xl bg-rose-50 border border-rose-300 text-sm text-rose-800 font-semibold flex items-center gap-2.5">
              <XCircle className="w-5 h-5 shrink-0 text-rose-600" />
              <span>{terminationReason}</span>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl bg-indigo-50 border border-indigo-100">
              <div className="text-xs font-semibold uppercase text-indigo-700">Technical Q&A Score</div>
              <div className="text-3xl font-bold text-indigo-900 mt-1">{interviewSession?.overall_score ?? 0}/100</div>
              <div className="text-xs text-indigo-700 mt-1">
                {interviewSession?.summary?.turns_evaluated || 0} question(s) graded
              </div>
            </div>

            <div className="p-4 rounded-xl bg-violet-50 border border-violet-100">
              <div className="text-xs font-semibold uppercase text-violet-700">DSA Coding Assessment</div>
              <div className="text-2xl font-bold text-violet-900 mt-1">
                {submittedCodeResult ? submittedCodeResult.status : includeDsa ? 'Not Submitted' : 'N/A'}
              </div>
              <div className="text-xs text-violet-700 mt-1">
                {submittedCodeResult
                  ? `${submittedCodeResult.passed_count}/${submittedCodeResult.total_count} cases (${submittedCodeResult.runtime_ms} ms)`
                  : 'No final DSA submission'}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs font-semibold uppercase text-slate-600">Session Integrity Flags</div>
              <div className="text-3xl font-bold text-slate-900 mt-1">{reviewCount}</div>
              <div className="text-xs text-slate-500 mt-1">Observable events from this exam session</div>
            </div>
          </div>

          {interviewSession?.summary?.metrics && (
            <div>
              <h3 className="text-sm font-bold text-slate-900 mb-3">6-Dimension Evaluation Breakdown</h3>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {Object.entries(interviewSession.summary.metrics).map(([k, v]) => (
                  <div key={k} className="p-3 rounded-xl bg-slate-50 border border-slate-200/70">
                    <div className="text-[10px] font-bold uppercase text-slate-500">{k.replace('_', ' ')}</div>
                    <div className="text-lg font-bold text-slate-900">{v}/100</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div>
            <h3 className="text-sm font-bold text-slate-900 mb-2">Proctoring Issues Summary</h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 mb-4 text-xs">
              {[
                { label: 'No Face Detected', key: 'no_face_detected' },
                { label: 'Camera Obstructed/Missing', keys: ['camera_obstructed', 'camera_missing'] },
                { label: 'Tab Switch / Focus Loss', keys: ['tab_switch', 'window_blur'] },
                { label: 'Fullscreen / Clipboard', keys: ['fullscreen_exit', 'exam_terminated', 'copy_event', 'paste_event'] },
              ].map((cat) => {
                const count = events.filter((e) =>
                  cat.key ? e.event_type === cat.key : cat.keys.includes(e.event_type)
                ).length;
                return (
                  <div
                    key={cat.label}
                    className={`p-3 rounded-xl border ${
                      count > 0 ? 'bg-amber-50 border-amber-200 text-amber-900' : 'bg-emerald-50/50 border-emerald-200 text-emerald-900'
                    }`}
                  >
                    <div className="font-semibold text-[11px]">{cat.label}</div>
                    <div className="text-xl font-bold mt-0.5">{count}</div>
                  </div>
                );
              })}
            </div>

            <h3 className="text-sm font-bold text-slate-900 mb-2">Full Timestamped Proctoring Log</h3>
            <div className="max-h-48 overflow-y-auto border border-slate-200 rounded-xl divide-y divide-slate-100 text-xs">
              {events.map((ev) => (
                <div key={ev.id} className="px-3.5 py-2 flex items-center justify-between">
                  <div>
                    <span className="font-bold uppercase text-slate-700 mr-2">{ev.event_type}</span>
                    <span className="text-slate-600">{ev.details}</span>
                  </div>
                  <span className="text-slate-400">{ev.created_at?.slice(11, 19)}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen cv-mesh-bg cv-app-shell text-[var(--cv-ink)] flex flex-col relative">
      {/* Hard Fullscreen Lock Gate */}
      {!isFullscreen && (
        <div className="fixed inset-0 z-50 bg-[var(--cv-bg)]/90 backdrop-blur-xl flex items-center justify-center p-6">
          <div className="max-w-md w-full glass-card rounded-2xl p-7 text-center space-y-4">
            <div className="mx-auto h-12 w-12 rounded-2xl bg-[var(--cv-soft)] border border-[var(--cv-border)] flex items-center justify-center text-[var(--cv-ink)]">
              <Maximize2 className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-[var(--cv-ink)]">Locked Fullscreen Mode Required</h3>
            <p className="text-xs text-[var(--cv-muted)] leading-relaxed">
              This proctored exam runs strictly in locked fullscreen. Once locked, pressing{' '}
              <kbd className="px-1.5 py-0.5 rounded bg-[var(--cv-soft)] border border-[var(--cv-border)] text-[var(--cv-ink)]">Esc</kbd>{' '}
              or leaving fullscreen will <strong className="text-[var(--cv-ink)]">immediately terminate and auto-submit</strong> your exam.
            </p>
            <button
              type="button"
              onClick={handleEnterFullscreen}
              className="w-full py-3 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] hover:brightness-105 text-white text-sm font-semibold transition shadow-sm"
            >
              Lock Screen &amp; Enter Fullscreen Exam
            </button>
          </div>
        </div>
      )}

      {/* Top Proctored Exam Bar */}
      <header className="px-5 py-3 glass-navbar flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-[#6344F5] to-[#8B5CF6] flex items-center justify-center">
            <ShieldCheck className="w-4 h-4 text-white" />
          </div>
          <div>
            <div className="text-sm font-bold text-[var(--cv-ink)]">CareerVision Proctored Exam — {roleTitle}</div>
            <div className="text-[11px] text-[var(--cv-muted)]">Distraction-free Assessment Mode</div>
          </div>
        </div>

        {/* Section Tabs */}
        <div className="flex bg-[var(--cv-soft)] border border-[var(--cv-border)] p-1 rounded-xl gap-1">
          <button
            onClick={() => setActiveTab('qa')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition ${
              activeTab === 'qa' ? 'bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white' : 'text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
            }`}
          >
            <Bot className="w-3.5 h-3.5" /> Part 1 · Technical Q&A
          </button>
          {includeDsa && (
            <button
              onClick={() => setActiveTab('dsa')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition ${
                activeTab === 'dsa' ? 'bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white' : 'text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
              }`}
            >
              <Code2 className="w-3.5 h-3.5" /> Part 2 · Live DSA Arena
            </button>
          )}
        </div>

        {/* Live Telemetry & Submit */}
        <div className="flex items-center gap-2.5 text-xs">
          {!isFullscreen && (
            <button
              onClick={handleEnterFullscreen}
              className="px-2.5 py-1.5 rounded-lg bg-[var(--cv-soft)] text-[var(--cv-ink)] border border-[var(--cv-border)] font-semibold inline-flex items-center gap-1"
            >
              <Maximize2 className="w-3.5 h-3.5" /> Re-enter Fullscreen
            </button>
          )}
          <span
            className={`px-2.5 py-1.5 rounded-lg font-bold inline-flex items-center gap-1.5 border ${
              remainingSec <= 120
                ? 'bg-rose-600 text-white border-rose-600'
                : 'bg-[var(--cv-subtle)] text-[var(--cv-ink)] border-[var(--cv-border)]'
            }`}
          >
            <Clock className="w-3.5 h-3.5" /> {fmt(remainingSec)}
          </span>
          <span className="px-2.5 py-1.5 rounded-lg font-semibold border bg-[var(--cv-subtle)] text-[var(--cv-ink)] border-[var(--cv-border)]">
            Flags: {reviewCount}
          </span>
          <button
            onClick={() => handleFinishExam('')}
            disabled={submittingQa}
            className="px-4 py-1.5 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] hover:brightness-105 text-white font-semibold inline-flex items-center gap-1.5 transition"
          >
            <Flag className="w-3.5 h-3.5" /> Submit &amp; Exit Exam
          </button>
        </div>
      </header>

      {error && (
        <div className="mx-5 mt-3 p-3 rounded-xl bg-[var(--cv-soft)] border border-[var(--cv-border)] text-xs text-[var(--cv-ink)] flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" /> {error}
        </div>
      )}

      {liveWarning && (
        <div className="mx-5 mt-3 p-3 rounded-xl bg-[var(--cv-soft)] border border-[var(--cv-border)] text-xs text-[var(--cv-ink)] flex items-center justify-between gap-3">
          <span className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="w-4 h-4 shrink-0" /> {liveWarning}
          </span>
          <button
            onClick={() => setLiveWarning('')}
            className="text-[11px] underline text-[var(--cv-muted)] hover:text-[var(--cv-ink)] shrink-0"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main Workspace + Right Proctoring Rail */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-4 p-5 min-h-0">
        {/* Main Exam Content */}
        <div className="lg:col-span-9 glass-card rounded-2xl p-6 flex flex-col min-h-[540px]">
          {activeTab === 'qa' && interviewSession && (
            <>
              <div className="flex items-center justify-between border-b border-slate-100 pb-3 mb-4">
                <div className="text-sm font-bold text-slate-900">
                  Technical & Resume Questions ({interviewSession.status === 'completed' ? 'Completed' : 'In Progress'})
                </div>
                <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700">
                  Question {interviewSession.transcript.filter((t) => t.sender === 'interviewer').length} /{' '}
                  {interviewSession.total_questions || 4}
                </span>
              </div>

              <div className="flex-1 space-y-3 overflow-y-auto max-h-[380px] pr-1">
                {interviewSession.transcript.map((t, idx) => (
                  <div
                    key={idx}
                    className={`p-4 rounded-xl text-sm ${
                      t.sender === 'interviewer'
                        ? 'bg-indigo-50 border border-indigo-100'
                        : 'bg-slate-100 ml-10'
                    }`}
                  >
                    <div className="text-[10px] font-bold uppercase text-indigo-600 mb-1">
                      {t.sender === 'interviewer' ? `Examiner • ${t.difficulty || 'Technical'}` : 'Your Recorded Answer'}
                    </div>
                    <p className="whitespace-pre-wrap">{t.text}</p>
                    {t.sender === 'interviewer' && t.focus_guide && (
                      <div className="mt-2 text-xs text-indigo-800 bg-white/80 border border-indigo-100 rounded-lg px-3 py-1.5">
                        <strong>What to cover:</strong> {t.focus_guide}
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {interviewSession.status === 'active' ? (
                <form onSubmit={handleQaSubmit} className="mt-4 pt-4 border-t border-slate-100 flex gap-2">
                  <textarea
                    rows={3}
                    value={answer}
                    onChange={(e) => setAnswer(e.target.value)}
                    placeholder="Type your exam response clearly with reasoning and examples..."
                    className="flex-1 rounded-xl border border-slate-300 p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                  <button
                    type="submit"
                    disabled={submittingQa || !answer.trim()}
                    className="px-5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 inline-flex items-center gap-1.5"
                  >
                    <Send className="w-4 h-4" /> Submit
                  </button>
                </form>
              ) : (
                <div className="mt-4 p-4 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-between text-xs font-semibold text-emerald-900">
                  <span>All Part 1 questions recorded! Proceed to Part 2 (Live DSA) or click Submit & Exit Exam.</span>
                  {includeDsa && (
                    <button
                      onClick={() => setActiveTab('dsa')}
                      className="px-3 py-1.5 rounded-lg bg-emerald-700 text-white"
                    >
                      Go to Part 2 · DSA →
                    </button>
                  )}
                </div>
              )}
            </>
          )}

          {activeTab === 'dsa' && currentProblem && (
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 flex-1">
              <div className="xl:col-span-5 space-y-3 overflow-y-auto max-h-[540px] pr-2">
                <div className="flex items-center justify-between gap-2">
                  <select
                    value={problemId}
                    onChange={(e) => {
                      const p = problems.find((x) => x.id === e.target.value);
                      setProblemId(e.target.value);
                      setCodeResult(null);
                      if (p) setCode(p.starter_code[language] || '');
                    }}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold bg-white"
                  >
                    {problems.map((p) => (
                      <option key={p.id} value={p.id}>
                        [{p.difficulty}] {p.title}
                      </option>
                    ))}
                  </select>
                  <select
                    value={language}
                    onChange={(e) => {
                      setLanguage(e.target.value);
                      setCode(currentProblem.starter_code[e.target.value] || '');
                    }}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold bg-white"
                  >
                    <option value="python">Python 3</option>
                    <option value="java">Java</option>
                  </select>
                </div>

                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-base font-bold text-slate-900">{currentProblem.title}</h3>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold shrink-0 ${
                      currentProblem.difficulty === 'Easy'
                        ? 'bg-emerald-50 text-emerald-700'
                        : currentProblem.difficulty === 'Hard'
                        ? 'bg-rose-50 text-rose-700'
                        : 'bg-amber-50 text-amber-700'
                    }`}
                  >
                    {currentProblem.difficulty}
                  </span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">{currentProblem.description}</p>
                <div className="space-y-2">
                  {currentProblem.examples.map((ex, i) => (
                    <div key={i} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 font-mono text-[11px]">
                      <div>Input: {ex.input}</div>
                      <div>Output: {ex.output}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="xl:col-span-7 flex flex-col gap-3">
                <div className="rounded-xl overflow-hidden border border-[var(--cv-border)]">
                  <div className="px-3 py-2 bg-[var(--cv-soft)] text-[var(--cv-ink)] flex items-center justify-between text-xs border-b border-[var(--cv-border)]">
                    <span className="font-semibold">Monaco Code Editor ({language})</span>
                    <div className="flex gap-2">
                      <button
                        onClick={() => handleRunOrSubmitDsa('run')}
                        disabled={runningCode}
                        className="px-2.5 py-1 rounded bg-[var(--cv-subtle)] hover:bg-[var(--cv-soft)] text-[var(--cv-ink)] border border-[var(--cv-border)] inline-flex items-center gap-1"
                      >
                        <Play className="w-3 h-3" /> Run
                      </button>
                      <button
                        onClick={() => handleRunOrSubmitDsa('submit')}
                        disabled={runningCode}
                        className="px-3 py-1 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] hover:brightness-105 text-white font-semibold"
                      >
                        {runningCode ? 'Testing...' : 'Submit DSA'}
                      </button>
                    </div>
                  </div>
                  <Editor
                    height="330px"
                    language={language}
                    theme={isDark ? 'vs-dark' : 'light'}
                    value={code}
                    onChange={(v) => setCode(v || '')}
                    options={{ minimap: { enabled: false }, fontSize: 13, automaticLayout: true }}
                  />
                </div>

                {codeResult && (
                  <div className="p-3 rounded-xl bg-[var(--cv-subtle)] border border-[var(--cv-border)] text-xs space-y-1.5">
                    <div className="font-bold flex items-center gap-1.5 text-[var(--cv-ink)]">
                      {codeResult.status === 'Accepted' ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-700" />
                      ) : (
                        <XCircle className="w-4 h-4 text-rose-700" />
                      )}
                      <span>
                        {codeResult.status} ({codeResult.passed_count}/{codeResult.total_count} passed • {codeResult.runtime_ms} ms)
                      </span>
                    </div>
                    {codeResult.compile_error && (
                      <pre className="p-2 rounded bg-[var(--cv-soft)] text-[var(--cv-ink)] overflow-x-auto">{codeResult.compile_error}</pre>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right Proctoring Telemetry Rail (Matte Plum Glass) */}
        <aside className="lg:col-span-3 glass-card rounded-2xl p-4 flex flex-col gap-4">
          <div className="rounded-xl overflow-hidden bg-[var(--cv-soft)] aspect-video relative border border-[var(--cv-border)] flex items-center justify-center">
            <video ref={videoRef} autoPlay muted playsInline className={`w-full h-full object-cover ${cameraOk ? 'block' : 'hidden'}`} />
            {!cameraOk && (
              <div className="text-[var(--cv-muted)] text-xs flex flex-col items-center gap-1">
                <Camera className="w-5 h-5" />
                <span>Camera Unavailable</span>
              </div>
            )}
            <span className="absolute bottom-2 left-2 px-2 py-0.5 rounded bg-[var(--cv-dropdown-bg)] text-[10px] font-semibold text-[var(--cv-ink)]">
              {faceStatus}
            </span>
          </div>

          <div className="space-y-2 text-xs">
            <div className="font-bold text-[var(--cv-muted)] uppercase text-[10px] tracking-wider">Live Proctoring Status</div>
            <div className="flex justify-between p-2.5 rounded-lg bg-[var(--cv-subtle)] border border-[var(--cv-border)]">
              <span className="text-[var(--cv-muted)]">Fullscreen</span>
              <span className="text-[var(--cv-ink)] font-semibold">
                {isFullscreen ? 'Locked' : 'Windowed'}
              </span>
            </div>
            <div className="flex justify-between p-2.5 rounded-lg bg-[var(--cv-subtle)] border border-[var(--cv-border)]">
              <span className="text-[var(--cv-muted)]">Browser Focus</span>
              <span className="text-[var(--cv-ink)] font-semibold">
                {focusOk ? 'Focused' : 'Focus Lost'}
              </span>
            </div>
            <div className="flex justify-between p-2.5 rounded-lg bg-[var(--cv-subtle)] border border-[var(--cv-border)]">
              <span className="text-[var(--cv-muted)]">Review Flags</span>
              <span className="text-[var(--cv-ink)] font-semibold">
                {reviewCount}
              </span>
            </div>
          </div>

          <div className="flex-1 flex flex-col min-h-0">
            <div className="font-bold text-[var(--cv-muted)] uppercase text-[10px] tracking-wider mb-2">
              This Exam&apos;s Event Log
            </div>
            <div className="flex-1 overflow-y-auto space-y-1.5 text-[11px] max-h-52">
              {events.map((ev) => (
                <div key={ev.id} className="p-2 rounded-lg bg-[var(--cv-subtle)] border border-[var(--cv-border)]">
                  <div className="flex justify-between font-semibold">
                    <span className="text-[var(--cv-ink)]">{ev.event_type}</span>
                    <span className="text-[var(--cv-muted)]">{ev.created_at?.slice(11, 19)}</span>
                  </div>
                  <div className="text-[var(--cv-muted)] mt-0.5">{ev.details}</div>
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
