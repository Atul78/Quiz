import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { api } from '../api/client.js';

export default function SubjectSelect() {
  const [subjects, setSubjects] = useState([]);
  const { examId } = useParams();
  const navigate = useNavigate();

  useEffect(() => {
    api.listSubjects(examId).then(setSubjects);
  }, [examId]);

  return (
    <div className="content">
      {subjects.map((s) => (
        <div key={s.id} className="card" onClick={() => navigate(`/chapters/${examId}/${s.id}`)}>
          <div className="card-title">{s.name}</div>
        </div>
      ))}
      {subjects.length === 0 && <p className="muted">No subjects found for this exam.</p>}
    </div>
  );
}
