import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client.js';
import { useUser } from '../App.jsx';

export default function Login() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const { setUser } = useUser();
  const navigate = useNavigate();

  useEffect(() => {
    api.listUsers()
      .then(setUsers)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const handleSelect = async (u) => {
    setUser(u);
    navigate('/exams');
  };

  return (
    <div className="content">
      <p className="muted">Select a user to continue (dummy authentication).</p>
      {loading && <p>Loading users…</p>}
      {error && <p style={{ color: 'red' }}>{error}. Is the backend running?</p>}
      {users.map((u) => (
        <div key={u.id} className="card" onClick={() => handleSelect(u)}>
          <div className="card-title">{u.name}</div>
          <div className="card-subtitle">{u.email}</div>
        </div>
      ))}
      <div className="card center" onClick={() => navigate('/analytics')} style={{ background: '#075E54', color: 'white' }}>
        <div className="card-title">📊 View Analytics Dashboard</div>
      </div>
    </div>
  );
}
