import logging
import os
import secrets
import sqlite3
import threading
import time
import uuid
from collections import deque
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from app.policy_bot import get_reply, load_policy

load_dotenv()
ACCESS_CODE = os.environ["ACCESS_CODE"]
DB_PATH = os.environ.get("DB_PATH", "data/app.db")
REQUESTS_PER_MINUTE = int(os.environ.get("REQUESTS_PER_MINUTE", "10"))
REQUESTS_PER_DAY = int(os.environ.get("REQUESTS_PER_DAY", "200"))
MAX_MESSAGES = 20  # 10 questions and 10 answers per conversation

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("te-bot")

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS feedback (
    message_id INTEGER PRIMARY KEY REFERENCES messages(id),
    rating TEXT NOT NULL,
    comment TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def connect():
    return closing(sqlite3.connect(DB_PATH))


Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
with connect() as db:
    db.executescript(SCHEMA)

policy = load_policy()
app = FastAPI(title="Northwind T&E Policy Bot")

lock = threading.Lock()
recent_requests = deque()
daily = {"date": date.today(), "count": 0}


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    conversation_id: str | None = Field(default=None, max_length=64)


class ChatResponse(BaseModel):
    conversation_id: str
    message_id: int
    answer: str


class Feedback(BaseModel):
    message_id: int
    rating: Literal["up", "down"]
    comment: str = Field(default="", max_length=500)


def check_access(x_access_code: str = Header(default="")):
    if not secrets.compare_digest(x_access_code.encode(), ACCESS_CODE.encode()):
        raise HTTPException(status_code=401, detail="That access code isn't right.")


def check_rate_limit():
    now = time.time()
    with lock:
        while recent_requests and now - recent_requests[0] > 60:
            recent_requests.popleft()
        if len(recent_requests) >= REQUESTS_PER_MINUTE:
            raise HTTPException(status_code=429, detail="Too many questions right now. Try again in a minute.")

        if daily["date"] != date.today():
            daily["date"] = date.today()
            daily["count"] = 0
        if daily["count"] >= REQUESTS_PER_DAY:
            raise HTTPException(status_code=429, detail="Daily limit reached. Try again tomorrow.")

        recent_requests.append(now)
        daily["count"] += 1


def load_history(conversation_id):
    with connect() as db:
        rows = db.execute(
            "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id",
            (conversation_id,),
        ).fetchall()
    return [{"role": role, "content": content} for role, content in rows]


def save_turn(conversation_id, question, answer):
    insert = "INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)"
    with connect() as db:
        db.execute(insert, (conversation_id, "user", question))
        message_id = db.execute(insert, (conversation_id, "assistant", answer)).lastrowid
        db.commit()
    return message_id


@app.get("/")
def home():
    return FileResponse("app/index.html")


@app.get("/policy")
def show_policy():
    return PlainTextResponse(policy)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", dependencies=[Depends(check_access)])
def chat(body: ChatRequest) -> ChatResponse:
    conversation_id = body.conversation_id or str(uuid.uuid4())
    history = load_history(conversation_id)
    if len(history) >= MAX_MESSAGES:
        raise HTTPException(status_code=400, detail="This conversation is full. Please start a new one.")

    check_rate_limit()

    start = time.perf_counter()
    try:
        answer = get_reply(history + [{"role": "user", "content": body.question}], policy)
        if not answer:
            raise RuntimeError("Model returned an empty answer.")
    except Exception:
        logger.exception("Chat failed. conversation=%s", conversation_id)
        raise HTTPException(status_code=500, detail="Something went wrong. Please try again.")

    message_id = save_turn(conversation_id, body.question, answer)
    logger.info("Answered. message=%s seconds=%.1f", message_id, time.perf_counter() - start)
    return ChatResponse(conversation_id=conversation_id, message_id=message_id, answer=answer)


@app.post("/feedback", dependencies=[Depends(check_access)])
def feedback(body: Feedback):
    with connect() as db:
        found = db.execute(
            "SELECT 1 FROM messages WHERE id = ? AND role = 'assistant'", (body.message_id,)
        ).fetchone()
        if not found:
            raise HTTPException(status_code=404, detail="Answer not found.")
        db.execute(
            "INSERT OR REPLACE INTO feedback (message_id, rating, comment) VALUES (?, ?, ?)",
            (body.message_id, body.rating, body.comment),
        )
        db.commit()
    return {"status": "saved"}
