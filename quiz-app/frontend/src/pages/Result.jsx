import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { api } from '../api/client.js';

export default function Result() {
  const { quizId } = useParams();
  const [result, setResult] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    api.getResult(quizId).then(setResult);
  }, [quizId]);

  if (!result) return <div className="content">Loading result…</div>;

  return (
    <div className="content center">
      <h2>Quiz Completed!</h2>
      <div className="score-circle">
        <div className="score-num">{result.score_percentage}%</div>
        <div className="score-label">Score</div>
      </div>
      <p>{result.correct_answers} / {result.total_questions} correct</p>
      <p className="muted">Total time: {(result.total_time_ms / 1000).toFixed(1)}s</p>

      <button className="btn" onClick={() => navigate('/exams')} style={{ marginTop: 20 }}>
        Take Another Quiz
      </button>
      <button className="btn btn-secondary" onClick={() => navigate('/analytics')} style={{ marginTop: 10 }}>
        View Analytics Dashboard
      </button>
    </div>
  );
}
