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
  getHealth: () => request('/health'),
  getAdminStatus: () => request('/auth/admin/status'),
  getOauthProviders: () => request('/auth/oauth/providers'),
  startOauth: (provider) => request(`/auth/oauth/${encodeURIComponent(provider)}/start`),
  requestEmailOtp: (email) =>
    request('/auth/email-otp/request', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email }),
    }),
  verifyEmailOtp: (email, code, fullName = '') =>
    request('/auth/email-otp/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, code, full_name: fullName }),
    }),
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
  verifyEmail: (email, code) =>
    request('/auth/verify-email', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, code }),
    }),
  forgotPassword: (email) =>
    request('/auth/forgot-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email }),
    }),
  resetPassword: (email, code, newPassword) =>
    request('/auth/reset-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, code, new_password: newPassword }),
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
  generateSkillQuiz: (skill) =>
    request('/skills/quiz/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ skill }),
    }),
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
  generateDsaProblem: (difficulty = 'Medium', category = '') =>
    request('/coding/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ difficulty, category }),
    }),
  getExamDsaChallenge: (roleId) =>
    request(`/coding/exam-challenge${roleId ? `?role_id=${encodeURIComponent(roleId)}` : ''}`),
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
  downloadReadinessPdf: async () => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/analytics/report.pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error('Failed to generate PDF report');
    return res.blob();
  },
  getAdminOverview: () => request('/admin/overview'),
  getAdminSystem: () => request('/admin/system'),
  createAdminBackup: () => request('/admin/backup', { method: 'POST' }),
  downloadAdminBackup: async (filename) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/admin/backups/${encodeURIComponent(filename)}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error('Failed to download backup');
    return res.blob();
  },
  setAdminUserRole: (userId, role) =>
    request(`/admin/users/${userId}/role`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role }),
    }),
  resetAdminUserPassword: (userId, newPassword) =>
    request(`/admin/users/${userId}/password`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ new_password: newPassword }),
    }),
  verifyAdminUser: (userId, verified) =>
    request(`/admin/users/${userId}/verify`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ verified }),
    }),
  addAdminQuiz: (payload) =>
    request('/admin/quizzes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  addAdminDsaProblem: (payload) =>
    request('/admin/dsa-problems', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getResearchExperiments: () => request('/research/experiments'),
};
