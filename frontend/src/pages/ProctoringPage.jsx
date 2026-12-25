import { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Eye,
  Maximize2,
  Play,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { api } from '../api';

export default function ProctoringPage({ data, onLaunchExam }) {
  const { roles, profile } = data || {};
  const [roleId, setRoleId] = useState(
    roles?.find((r) => r.title === profile?.target_role)?.id || roles?.[0]?.id || 'ml_engineer'
  );
  const [includeDsa, setIncludeDsa] = useState(true);
  const [consent, setConsent] = useState(false);
  const [cameraReady, setCameraReady] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [events, setEvents] = useState([]);
  const [reviewCount, setReviewCount] = useState(0);
  const [clearing, setClearing] = useState(false);

  const videoRef = useRef(null);
  const streamRef = useRef(null);

  const fetchEvents = async () => {
    try {
      const res = await api.getProctoringEvents();
      setEvents(res.events || []);
      setReviewCount(res.review_count || 0);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    fetchEvents();
    return () => {
      // Only stop preview stream if we didn't hand it off to LiveExamShell
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
  }, []);

  const handleTestCamera = async () => {
    setCameraError('');
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError('Browser does not support webcam access.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraReady(true);
    } catch {
      setCameraReady(false);
      setCameraError('Camera permission denied or no webcam found (you can still start without camera).');
    }
  };

  const handleClearEvents = async () => {
    setClearing(true);
    try {
      const res = await api.clearProctoringEvents();
      setEvents(res.events || []);
      setReviewCount(0);
    } finally {
      setClearing(false);
    }
  };

  const handleLaunchExam = async () => {
    if (!consent) return;
    // Request fullscreen directly inside user click handler so browser permits it cleanly
    if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
      try {
        await document.documentElement.requestFullscreen();
        await navigator.keyboard?.lock?.(['Escape']).catch(() => {});
      } catch {
        // Fallback overlay in LiveExamShell will prompt locked fullscreen before revealing questions
      }
    }
    const roleObj = (roles || []).find((r) => r.id === roleId) || roles?.[0];
    const handoffStream = streamRef.current;
    streamRef.current = null; // Prevent unmount cleanup from stopping handed-off webcam stream
    onLaunchExam({
      roleId: roleObj?.id || roleId,
      roleTitle: roleObj?.title || 'Technical Role',
      interviewType: 'Technical',
      includeDsa,
      preflightStream: handoffStream,
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 05</span>
        <h2 className="text-2xl font-bold text-slate-900">AI Proctoring & Live Exam Launchpad</h2>
        <p className="text-sm text-slate-500">
          Complete the pre-flight camera & consent check, then launch a distraction-free fullscreen proctored exam (sidebar hides automatically).
        </p>
      </div>

      <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
        <div>
          <strong>Transparency & Privacy Policy:</strong> Focus loss, tab switches, fullscreen exits, and camera checks are logged per exam session as <em>review indicators</em>—never an automatic cheating verdict. Video stays locally in your browser and is never uploaded.
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Pre-flight Exam Setup */}
        <div className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
          <h3 className="font-bold text-slate-900 flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-indigo-600" /> Pre-Exam Setup & System Check
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Exam Target Role</label>
              <select
                value={roleId}
                onChange={(e) => setRoleId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                {(roles || []).map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Exam Format</label>
              <select
                value={includeDsa ? 'combined' : 'qa'}
                onChange={(e) => setIncludeDsa(e.target.value === 'combined')}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                <option value="combined">Technical Q&A + Live DSA Coding</option>
                <option value="qa">Technical Q&A Exam Only</option>
              </select>
            </div>
          </div>

          <div className="rounded-2xl overflow-hidden bg-[var(--cv-soft)] border border-[var(--cv-border)] aspect-video flex items-center justify-center relative">
            <video
              ref={videoRef}
              autoPlay
              muted
              playsInline
              className={`w-full h-full object-cover ${cameraReady ? 'block' : 'hidden'}`}
            />
            {!cameraReady && (
              <div className="text-[var(--cv-muted)] text-xs flex flex-col items-center gap-2 font-medium">
                <Camera className="w-6 h-6 text-[var(--cv-accent)]" />
                <span>Click &ldquo;Test Camera&rdquo; below before launching the exam</span>
              </div>
            )}
            {cameraReady && (
              <span className="absolute bottom-2.5 left-2.5 px-2.5 py-1 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white text-[11px] font-semibold inline-flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5" /> Camera Ready
              </span>
            )}
          </div>

          {cameraError && <p className="text-xs text-amber-700 font-medium">{cameraError}</p>}

          <label className="flex items-start gap-2.5 text-xs text-slate-700 bg-slate-50 p-3.5 rounded-xl border border-slate-200 cursor-pointer">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="mt-0.5 accent-indigo-600"
            />
            <span>
              I consent to fullscreen exam mode, browser focus/tab monitoring, and local webcam presence checks for this exam session.
            </span>
          </label>

          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={handleTestCamera}
              className="px-4 py-2.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-800 text-xs font-semibold inline-flex items-center gap-1.5"
            >
              <Camera className="w-4 h-4" /> {cameraReady ? 'Camera Verified' : '1. Test Camera'}
            </button>
            <button
              type="button"
              onClick={handleLaunchExam}
              disabled={!consent}
              className="flex-1 px-5 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold hover:opacity-95 disabled:opacity-50 inline-flex items-center justify-center gap-2"
            >
              <Maximize2 className="w-4 h-4" />
              <Play className="w-3.5 h-3.5" />
              2. Launch Live Proctored Exam (Fullscreen)
            </button>
          </div>
        </div>

        {/* Historical Event Log with Clear Action */}
        <div className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-bold text-slate-900 flex items-center gap-2">
              <Eye className="w-5 h-5 text-indigo-600" /> Past Session Event Log
            </h3>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">
                {reviewCount} flag(s)
              </span>
              {events.length > 0 && (
                <button
                  onClick={handleClearEvents}
                  disabled={clearing}
                  className="px-3 py-1.5 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-semibold inline-flex items-center gap-1"
                >
                  <Trash2 className="w-3.5 h-3.5" /> {clearing ? 'Clearing...' : 'Clear Log'}
                </button>
              )}
            </div>
          </div>

          <p className="text-xs text-slate-500">
            Each newly launched proctored exam starts with a fresh session ID and <strong>0 flags</strong>. Use &ldquo;Clear Log&rdquo; to remove old test events.
          </p>

          <div className="flex-1 max-h-[420px] overflow-y-auto divide-y divide-slate-100 text-xs">
            {events.length ? (
              events.map((ev) => (
                <div key={ev.id} className="py-2.5 flex items-start justify-between gap-3">
                  <div>
                    <span
                      className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold uppercase mr-2 ${
                        ev.severity === 'warning' || ev.severity === 'high'
                          ? 'bg-amber-50 text-amber-700 border border-amber-200'
                          : 'bg-blue-50 text-blue-700 border border-blue-200'
                      }`}
                    >
                      {ev.event_type}
                    </span>
                    <span className="text-slate-700">{ev.details}</span>
                  </div>
                  <span className="text-slate-400 shrink-0">{ev.created_at?.slice(11, 19)}</span>
                </div>
              ))
            ) : (
              <div className="py-16 text-center text-slate-400">
                Clean slate — 0 proctoring events recorded.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
