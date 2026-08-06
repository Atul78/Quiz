const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  listUsers: () => request('/users'),
  login: (userId) => request('/auth/login', { method: 'POST', body: JSON.stringify({ user_id: userId }) }),

  listExams: () => request('/exams'),
  listSubjects: (examId) => request(`/subjects?exam_id=${examId}`),
  listChapters: (subjectId) => request(`/chapters?subject_id=${subjectId}`),

  startQuiz: (payload) => request('/quiz/start', { method: 'POST', body: JSON.stringify(payload) }),
  getCurrentQuestion: (quizId) => request(`/quiz/${quizId}/current`),
  submitAnswer: (payload) => request('/quiz/answer', { method: 'POST', body: JSON.stringify(payload) }),
  getResult: (quizId) => request(`/quiz/${quizId}/result`),

  learningVelocity: () => request('/analytics/learning-velocity'),
  fatigue: (userId) => request(`/analytics/fatigue/${userId}`),
  fatigueAll: () => request('/analytics/fatigue'),
  questionDifficulty: () => request('/analytics/question-difficulty'),
};
