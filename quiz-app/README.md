# WhatsApp-style Quiz Application

A full-stack quiz application (React + FastAPI + MongoDB) with an event-tracking
pipeline that powers four analytics APIs: Learning Velocity Index, Fatigue
Analysis, Question Difficulty Index, and user ranking.

## Architecture

```
quiz-app/
├── backend/            FastAPI app
│   ├── app/
│   │   ├── main.py         # app entrypoint, router registration, index creation
│   │   ├── db/connection.py# Motor (async Mongo) client + collections + indexes
│   │   ├── models/schemas.py # Pydantic request/response models
│   │   └── routers/
│   │       ├── auth.py       # dummy login, user list
│   │       ├── catalog.py    # exams / subjects / chapters
│   │       ├── quiz.py       # quiz lifecycle: start, current question, submit, result
│   │       └── analytics.py  # the 4 analytics endpoints (aggregation pipelines)
│   └── scripts/seed.py     # populates DB + simulates historical quiz events
└── frontend/           React (Vite) SPA, WhatsApp-styled chat-like quiz UI
```

### Data model

| Collection | Purpose |
|---|---|
| `users` | 50 seeded dummy users for login |
| `exams` → `subjects` → `chapters` → `questions` | Hierarchical content tree |
| `quizzes` | One document per quiz attempt: ordered `question_ids`, `current_index` (enforces no-revisit), status |
| `question_events` | **The core analytics table.** One row per question attempt: `user_id, quiz_id, question_id, exam_id, subject_id, chapter_id, question_index, question_shown_at, answer_submitted_at, response_duration_ms, selected_option, correct_option, is_correct` |

`quizzes.current_index` is the mechanism that prevents revisiting previous
questions — the API only accepts an answer for `question_ids[current_index]`
and rejects anything else.

Indexes are created on `user_id`, `question_id`, `quiz_id`,
`(quiz_id, question_index)`, `(user_id, submitted_at)`, and the
`exam_id/subject_id/chapter_id` foreign keys, since every analytics query
groups or filters by one of these.

### Analytics design (assumptions, documented since they aren't in the spec)

1. **Learning Velocity Index** — `0.5×Accuracy + 0.3×SpeedScore + 0.2×ConsistencyScore`,
   where SpeedScore/ConsistencyScore are `1 − min-max-normalized(avg response time / stddev)`
   across all users, computed via `$group` + `$stdDevPop` in one aggregation pass.
2. **Fatigue Analysis** — events bucketed by `question_index` in groups of 5
   (configurable), accuracy/avg-time computed per bucket via `$group` on
   `$floor($divide(question_index, bucket_size))`. Available per-user or
   across the whole cohort.
3. **Question Difficulty Index** — `0.7×(1−Accuracy) + 0.3×normalized(avg response time)`,
   ranked hardest→easiest.

Full derivations are documented as docstrings in `backend/app/routers/analytics.py`.

## Local setup

### Prerequisites
- Python 3.11+
- Node.js 18+
- MongoDB running locally (or a MongoDB Atlas connection string)

### 1. Backend

```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # edit MONGO_URI if not using local default
python scripts/seed.py      # populates users/exams/subjects/chapters/questions
                             # + simulates historical quiz events for analytics
uvicorn app.main:app --reload --port 8000
```

API docs available at `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env        # set VITE_API_BASE_URL if backend isn't on localhost:8000
npm run dev
```

Open `http://localhost:5173`.

## Deploying so you can share a live link

The simplest free-tier path:

1. **MongoDB Atlas** (free M0 cluster) → create a cluster, add a DB user,
   allow access from anywhere (0.0.0.0/0) for simplicity, copy the connection
   string into `MONGO_URI`.
2. **Backend → Render.com** (or Railway):
   - New Web Service → point at `backend/`
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Add env vars `MONGO_URI`, `DB_NAME`
   - After first deploy, run `python scripts/seed.py` once (Render's Shell tab,
     or run it locally pointed at the Atlas URI) to populate the DB.
3. **Frontend → Vercel or Netlify**:
   - Root directory: `frontend/`
   - Build command: `npm run build`, output dir: `dist`
   - Env var: `VITE_API_BASE_URL=https://<your-render-backend>.onrender.com/api`
4. Update the backend's CORS `allow_origins` (in `app/main.py`) from `"*"` to
   your Vercel domain before final submission if you want it locked down.

Once both are deployed, `https://<your-app>.vercel.app` is the link to share
with the interviewer.

## Assumptions made

- Authentication is dummy (pick a user from a list) per spec — no passwords/JWT.
- Each quiz is 10 questions by default, randomly sampled without replacement
  from the chosen chapter's question pool.
- No negative marking; unanswered/skipped states aren't part of the flow since
  the UI requires a selection before "Next" is enabled.
- `seed.py` also fabricates realistic historical quiz events (varying skill
  and fatigue per synthetic user) so the analytics dashboard has meaningful
  data immediately — this is clearly separated from the live quiz-taking flow.
