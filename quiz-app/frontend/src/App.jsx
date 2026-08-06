import React, { useState, useEffect, createContext, useContext } from 'react';
import { Routes, Route, useNavigate } from 'react-router-dom';

import Login from './pages/Login.jsx';
import ExamSelect from './pages/ExamSelect.jsx';
import SubjectSelect from './pages/SubjectSelect.jsx';
import ChapterSelect from './pages/ChapterSelect.jsx';
import Quiz from './pages/Quiz.jsx';
import Result from './pages/Result.jsx';
import Analytics from './pages/Analytics.jsx';

export const UserContext = createContext(null);
export const useUser = () => useContext(UserContext);

function Header({ title }) {
  const navigate = useNavigate();
  const { user, setUser } = useUser();
  return (
    <div className="app-header">
      <span>{title}</span>
      {user && (
        <span className="back-link" onClick={() => { setUser(null); navigate('/'); }}>
          Switch user
        </span>
      )}
    </div>
  );
}

export default function App() {
  const [user, setUserState] = useState(() => {
    const raw = sessionStorage.getItem('quiz_user');
    return raw ? JSON.parse(raw) : null;
  });

  const setUser = (u) => {
    setUserState(u);
    if (u) sessionStorage.setItem('quiz_user', JSON.stringify(u));
    else sessionStorage.removeItem('quiz_user');
  };

  return (
    <UserContext.Provider value={{ user, setUser }}>
      <div className="container">
        <Routes>
          <Route path="/" element={<><Header title="Quiz App — Login" /><Login /></>} />
          <Route path="/exams" element={<><Header title="Choose Exam" /><ExamSelect /></>} />
          <Route path="/subjects/:examId" element={<><Header title="Choose Subject" /><SubjectSelect /></>} />
          <Route path="/chapters/:examId/:subjectId" element={<><Header title="Choose Chapter" /><ChapterSelect /></>} />
          <Route path="/quiz/:quizId" element={<><Header title="Quiz" /><Quiz /></>} />
          <Route path="/result/:quizId" element={<><Header title="Result" /><Result /></>} />
          <Route path="/analytics" element={<><Header title="Analytics Dashboard" /><Analytics /></>} />
        </Routes>
      </div>
    </UserContext.Provider>
  );
}
