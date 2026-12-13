const API_BASE = '/api';
const TOKEN_KEY = 'careervision_auth_token';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && !path.startsWith('/auth/')) {
    setStoredToken('');
    window.dispatchEvent(new Event('cv-unauthorized'));
  }
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  register: (payload) =>
    request('/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  login: (payload) =>
    request('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  logout: () => request('/auth/logout', { method: 'POST' }),
  bootstrap: () => request('/bootstrap'),
  submitOnboardingSurvey: (payload) =>
    request('/onboarding/survey', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateProfile: (payload) =>
    request('/profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  submitRiasec: (answers) =>
    request('/riasec', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ answers }),
    }),
  uploadResume: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/resume/upload', { method: 'POST', body: fd });
  },
  getRecommendations: () => request('/careers/recommend?top_n=5'),
  compareRoles: (roleIds) =>
    request('/careers/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role_ids: roleIds }),
    }),
  getCounterfactual: (roleId) => request(`/careers/counterfactual/${roleId}`),
  getSkillIntelligence: (roleId) =>
    request(`/skills/intelligence${roleId ? `?role_id=${encodeURIComponent(roleId)}` : ''}`),
  submitQuiz: (skill, selectedIndices) =>
    request('/skills/quiz', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ skill, selected_indices: selectedIndices }),
    }),
  getRoadmap: (roleId) =>
    request(`/roadmap${roleId ? `?role_id=${encodeURIComponent(roleId)}` : ''}`),
  toggleRoadmapItem: (roleId, itemTitle, completed) =>
    request('/roadmap/toggle', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role_id: roleId, item_title: itemTitle, completed }),
    }),
  startInterview: (roleId, interviewType, mode, extras = {}) =>
    request('/interview/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        role_id: roleId,
        interview_type: interviewType,
        mode,
        ...extras,
      }),
    }),
  sendInterviewTurn: (sessionId, answer) =>
    request('/interview/turn', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId, answer }),
    }),
  finishInterview: (sessionId) =>
    request('/interview/finish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId }),
    }),
  getInterviewHistory: () => request('/interview/history'),
  getDsaProblems: () => request('/coding/problems'),
  executeCode: (payload) =>
    request('/coding/execute', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  logProctoringEvent: (payload) =>
    request('/proctoring/event', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getProctoringEvents: (sessionKey) =>
    request(`/proctoring/events${sessionKey ? `?session_key=${encodeURIComponent(sessionKey)}` : ''}`),
  clearProctoringEvents: (sessionKey) =>
    request(`/proctoring/events${sessionKey ? `?session_key=${encodeURIComponent(sessionKey)}` : ''}`, {
      method: 'DELETE',
    }),
  getAnalytics: () => request('/analytics'),
  getResearchExperiments: () => request('/research/experiments'),
};
