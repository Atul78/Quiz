import React, { useEffect, useState } from 'react';
import { api } from '../api/client.js';

const TABS = ['Learning Velocity', 'Fatigue Analysis', 'Question Difficulty'];

export default function Analytics() {
  const [tab, setTab] = useState(TABS[0]);
  const [lvi, setLvi] = useState([]);
  const [difficulty, setDifficulty] = useState([]);
  const [fatigue, setFatigue] = useState(null);
  const [selectedUserId, setSelectedUserId] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.learningVelocity(), api.questionDifficulty()])
      .then(([lviData, diffData]) => {
        setLvi(lviData);
        setDifficulty(diffData);
        if (lviData.length) setSelectedUserId(lviData[0].user_id);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (tab === 'Fatigue Analysis') {
      if (selectedUserId) {
        api.fatigue(selectedUserId).then(setFatigue);
      } else {
        api.fatigueAll().then(setFatigue);
      }
    }
  }, [tab, selectedUserId]);

  if (loading) return <div className="content">Loading analytics…</div>;

  return (
    <div className="content">
      <div className="tabs">
        {TABS.map((t) => (
          <div key={t} className={`tab ${tab === t ? 'active' : ''}`} onClick={() => setTab(t)}>
            {t}
          </div>
        ))}
      </div>

      {tab === 'Learning Velocity' && (
        <>
          <p className="muted">
            LVI = 0.5×Accuracy + 0.3×Speed Score + 0.2×Consistency Score (ranked highest first)
          </p>
          <table>
            <thead>
              <tr><th>#</th><th>User</th><th>Accuracy</th><th>Avg RT (ms)</th><th>Consistency</th><th>LVI</th></tr>
            </thead>
            <tbody>
              {lvi.map((r) => (
                <tr key={r.user_id}>
                  <td>{r.rank}</td>
                  <td>{r.user_name}</td>
                  <td>{(r.accuracy * 100).toFixed(1)}%</td>
                  <td>{r.avg_response_time_ms}</td>
                  <td>{r.consistency_score}</td>
                  <td><strong>{r.learning_velocity_index}</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      {tab === 'Fatigue Analysis' && (
        <>
          <p className="muted">Performance by question-range bucket (does the user slow down / get less accurate?)</p>
          <select
            value={selectedUserId || ''}
            onChange={(e) => setSelectedUserId(e.target.value || null)}
            style={{ marginBottom: 12, padding: 8, width: '100%', borderRadius: 8 }}
          >
            {lvi.map((u) => (
              <option key={u.user_id} value={u.user_id}>{u.user_name}</option>
            ))}
            <option value="">All users (cohort view)</option>
          </select>
          {fatigue && (
            <>
              <table>
                <thead>
                  <tr><th>Questions</th><th>Attempts</th><th>Accuracy</th><th>Avg RT (ms)</th></tr>
                </thead>
                <tbody>
                  {fatigue.buckets.map((b) => (
                    <tr key={b.question_range}>
                      <td>{b.question_range}</td>
                      <td>{b.total_attempts}</td>
                      <td>{(b.accuracy * 100).toFixed(1)}%</td>
                      <td>{b.avg_response_time_ms}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {fatigue.trend && (
                <p className="muted" style={{ marginTop: 10 }}>
                  {fatigue.trend.shows_fatigue
                    ? '⚠️ Signs of fatigue: accuracy drops and response time increases across the quiz.'
                    : 'No strong fatigue signal detected for this user.'}
                </p>
              )}
            </>
          )}
        </>
      )}

      {tab === 'Question Difficulty' && (
        <>
          <p className="muted">
            Difficulty = 0.7×(1−Accuracy) + 0.3×Normalized Avg Response Time (hardest first)
          </p>
          <table>
            <thead>
              <tr><th>#</th><th>Question</th><th>Attempts</th><th>Accuracy</th><th>Avg RT (ms)</th><th>Difficulty</th></tr>
            </thead>
            <tbody>
              {difficulty.slice(0, 50).map((q) => (
                <tr key={q.question_id}>
                  <td>{q.rank}</td>
                  <td style={{ maxWidth: 220 }}>{q.question_text}</td>
                  <td>{q.total_attempts}</td>
                  <td>{q.accuracy_percentage}%</td>
                  <td>{q.avg_response_time_ms}</td>
                  <td><strong>{q.difficulty_score}</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted">Showing top 50 hardest questions.</p>
        </>
      )}
    </div>
  );
}
