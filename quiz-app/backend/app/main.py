from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.connection import create_indexes
from app.routers import auth, catalog, quiz, analytics

app = FastAPI(title="WhatsApp-style Quiz App API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(quiz.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")


@app.on_event("startup")
async def startup():
    await create_indexes()


@app.get("/")
async def root():
    return {"status": "ok", "service": "quiz-app-api"}


@app.get("/api/health")
async def health():
    return {"status": "healthy"}
