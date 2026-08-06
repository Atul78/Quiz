import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api/client.js';

export default function Quiz() {
  const { quizId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();

  const [current, setCurrent] = useState(location.state?.firstQuestion || null);
  const [loading, setLoading] = useState(!location.state?.firstQuestion);
  const [selected, setSelected] = useState(null);
  const [feedback, setFeedback] = useState(null); // { is_correct, correct_option }
  const [shownAt, setShownAt] = useState(() => new Date());
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!current) {
      api.getCurrentQuestion(quizId).then((q) => {
        setCurrent(q);
        setShownAt(new Date());
        setLoading(false);
      });
    } else {
      setShownAt(new Date());
    }
  }, [quizId]);

  const handleSelect = (key) => {
    if (feedback) return; // locked once answered
    setSelected(key);
  };

  const handleNext = async () => {
    if (!selected || submitting) return;
    setSubmitting(true);
    try {
      const result = await api.submitAnswer({
        quiz_id: quizId,
        question_id: current.question.id,
        selected_option: selected,
        question_shown_at: shownAt.toISOString(),
      });
      setFeedback(result);

      setTimeout(async () => {
        if (result.quiz_completed) {
          navigate(`/result/${quizId}`);
        } else {
          const nextQ = await api.getCurrentQuestion(quizId);
          setCurrent(nextQ);
          setSelected(null);
          setFeedback(null);
          setShownAt(new Date());
        }
        setSubmitting(false);
      }, 900);
    } catch (e) {
      setSubmitting(false);
      alert(e.message);
    }
  };

  if (loading || !current) return <div className="content">Loading question…</div>;

  const { question, question_index, total_questions } = current;
  const progress = ((question_index) / total_questions) * 100;

  return (
    <div className="content">
      <div className="progress-bar-track">
        <div className="progress-bar-fill" style={{ width: `${progress}%` }} />
      </div>
      <p className="muted">Question {question_index + 1} of {total_questions}</p>

      <div className="bubble">{question.text}</div>

      {question.options.map((opt) => {
        let cls = 'option';
        if (selected === opt.key) cls += ' selected';
        if (feedback) {
          if (opt.key === feedback.correct_option) cls += ' correct';
          else if (opt.key === selected) cls += ' incorrect';
        }
        return (
          <div key={opt.key} className={cls} onClick={() => handleSelect(opt.key)}>
            <strong>{opt.key}.</strong> {opt.text}
          </div>
        );
      })}

      <button className="btn" disabled={!selected || submitting} onClick={handleNext} style={{ marginTop: 12 }}>
        {question_index + 1 === total_questions ? 'Finish' : 'Next'}
      </button>
    </div>
  );
}
