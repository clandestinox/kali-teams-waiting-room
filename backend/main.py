import asyncio
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Deque

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, Integer, String, Text, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://waiting_room:waiting_room@db:5432/waiting_room")
ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN", "https://teams.solucionesunifix.cl").rstrip("/")
MEETING_URL = os.getenv("MEETING_URL", "https://teams.solucionesunifix.cl/")
SURVEY_RATE_LIMIT_RPM = int(os.getenv("SURVEY_RATE_LIMIT_RPM", "10"))
WS_RATE_LIMIT_RPM = int(os.getenv("WS_RATE_LIMIT_RPM", "30"))
MUSIC_DEFAULT_ENABLED = os.getenv("MUSIC_DEFAULT_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}


class Base(DeclarativeBase):
    pass


class Lead(Base):
    __tablename__ = "waiting_room_leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    challenge: Mapped[str] = mapped_column(String(40), nullable=False)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class SurveyPayload(BaseModel):
    challenge: str = Field(min_length=3, max_length=40)


class AdminStatePayload(BaseModel):
    live: bool | None = None
    music_enabled: bool | None = None
    meeting_url: str | None = Field(default=None, max_length=500)


class RoomState:
    def __init__(self) -> None:
        self.live = False
        self.music_enabled = MUSIC_DEFAULT_ENABLED
        self.meeting_url = MEETING_URL
        self.updated_at = datetime.now(timezone.utc).isoformat()

    def payload(self, connected: int) -> dict:
        return {
            "live": self.live,
            "music_enabled": self.music_enabled,
            "meeting_url": self.meeting_url if self.live else "",
            "connected": connected,
            "updated_at": self.updated_at,
        }

    def update(self, *, live: bool | None = None, music_enabled: bool | None = None, meeting_url: str | None = None) -> None:
        if live is not None:
            self.live = live
        if music_enabled is not None:
            self.music_enabled = music_enabled
        if meeting_url:
            self.meeting_url = meeting_url
        self.updated_at = datetime.now(timezone.utc).isoformat()


engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
room_state = RoomState()
clients: set[WebSocket] = set()
rate_buckets: dict[str, Deque[float]] = defaultdict(deque)


def client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",", 1)[0].strip() or (request.client.host if request.client else "unknown")
    return ip[:80]


def websocket_key(websocket: WebSocket) -> str:
    forwarded = websocket.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",", 1)[0].strip() or (websocket.client.host if websocket.client else "unknown")
    return ip[:80]


def check_rate(key: str, limit: int) -> bool:
    now = time.monotonic()
    bucket = rate_buckets[key]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= limit:
        return False
    bucket.append(now)
    return True


def stable_ip_hash(value: str) -> str:
    import hashlib

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


async def broadcast(event: str, extra: dict | None = None) -> None:
    payload = {"event": event, "state": room_state.payload(len(clients))}
    if extra:
        payload.update(extra)
    stale: list[WebSocket] = []
    for websocket in list(clients):
        try:
            await websocket.send_json(payload)
        except Exception:
            stale.append(websocket)
    for websocket in stale:
        clients.discard(websocket)


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(title="XScale Waiting Room", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED_ORIGIN],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "service": "xscale-waiting-room"}


@app.get("/api/state")
async def state() -> dict:
    return room_state.payload(len(clients))


@app.post("/api/survey", status_code=201)
async def survey(payload: SurveyPayload, request: Request) -> dict:
    if not check_rate(f"survey:{client_key(request)}", SURVEY_RATE_LIMIT_RPM):
        raise HTTPException(status_code=429, detail="rate_limited")

    allowed = {"Infraestructura", "Automatizacion", "Seguridad"}
    if payload.challenge not in allowed:
        raise HTTPException(status_code=400, detail="invalid_challenge")

    lead = Lead(
        challenge=payload.challenge,
        user_agent=(request.headers.get("user-agent") or "")[:800],
        ip_hash=stable_ip_hash(client_key(request)),
    )
    async with SessionLocal() as session:
        session.add(lead)
        await session.commit()
    return {"ok": True}


@app.get("/api/admin/metrics")
async def admin_metrics() -> dict:
    async with SessionLocal() as session:
        rows = await session.execute(select(Lead.challenge, Lead.created_at).order_by(Lead.created_at.desc()).limit(50))
        recent = [{"challenge": challenge, "created_at": created_at.isoformat()} for challenge, created_at in rows.all()]
    return {"connected": len(clients), "state": room_state.payload(len(clients)), "recent_leads": recent}


@app.post("/api/admin/state")
async def admin_state(payload: AdminStatePayload) -> dict:
    meeting_url = payload.meeting_url
    if meeting_url is not None:
        clean = meeting_url.strip()
        if clean and not clean.startswith(("https://teams.solucionesunifix.cl/", "https://meet.jit.si/")):
            raise HTTPException(status_code=400, detail="invalid_meeting_url")
        meeting_url = clean or None
    room_state.update(live=payload.live, music_enabled=payload.music_enabled, meeting_url=meeting_url)
    await broadcast("state_changed")
    if payload.live:
        await broadcast("go_live")
    return {"ok": True}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    origin = websocket.headers.get("origin", "").rstrip("/")
    if origin and origin != ALLOWED_ORIGIN:
        await websocket.close(code=1008)
        return
    if not check_rate(f"ws:{websocket_key(websocket)}", WS_RATE_LIMIT_RPM):
        await websocket.close(code=1013)
        return

    await websocket.accept()
    clients.add(websocket)
    await broadcast("metrics")
    await websocket.send_json({"event": "hello", "state": room_state.payload(len(clients))})
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(websocket)
        await broadcast("metrics")
