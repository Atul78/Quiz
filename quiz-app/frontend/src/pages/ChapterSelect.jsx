import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { api } from '../api/client.js';
import { useUser } from '../App.jsx';

export default function ChapterSelect() {
  const [chapters, setChapters] = useState([]);
  const [starting, setStarting] = useState(false);
  const { examId, subjectId } = useParams();
  const { user } = useUser();
  const navigate = useNavigate();

  useEffect(() => {
    api.listChapters(subjectId).then(setChapters);
  }, [subjectId]);

  const startQuiz = async (chapterId) => {
    setStarting(true);
    try {
      const res = await api.startQuiz({
        user_id: user.id,
        exam_id: examId,
        subject_id: subjectId,
        chapter_id: chapterId,
        num_questions: 10,
      });
      navigate(`/quiz/${res.quiz_id}`, { state: { firstQuestion: res } });
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="content">
      {chapters.map((c) => (
        <div key={c.id} className="card" onClick={() => !starting && startQuiz(c.id)}>
          <div className="card-title">{c.name}</div>
          <div className="card-subtitle">Tap to start a 10-question quiz</div>
        </div>
      ))}
      {chapters.length === 0 && <p className="muted">No chapters found for this subject.</p>}
      {starting && <p className="muted">Starting quiz…</p>}
    </div>
  );
}
