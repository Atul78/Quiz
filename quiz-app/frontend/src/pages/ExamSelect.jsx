import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client.js';
import { useUser } from '../App.jsx';

export default function ExamSelect() {
  const [exams, setExams] = useState([]);
  const { user } = useUser();
  const navigate = useNavigate();

  useEffect(() => {
    if (!user) { navigate('/'); return; }
    api.listExams().then(setExams);
  }, [user]);

  return (
    <div className="content">
      <p className="muted">Hi {user?.name}, pick an exam.</p>
      {exams.map((e) => (
        <div key={e.id} className="card" onClick={() => navigate(`/subjects/${e.id}`)}>
          <div className="card-title">{e.name}</div>
          <div className="card-subtitle">{e.description}</div>
        </div>
      ))}
    </div>
  );
}
