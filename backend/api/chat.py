"""Streaming chat endpoint. Sends the agent's events as Server-Sent Events."""
import asyncio
import json
import logging
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from backend.agent import run_agent
from backend.auth import bearer, current_user
from backend.db import SessionLocal

router = APIRouter(prefix="/api")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class Pending(BaseModel):
    confirmation_id: str
    total: int
    needs_extra_confirmation: bool = False
    asked_again: bool = False


class ChatIn(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=40)
    pending: Pending | None = None


def signed_in_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    """Checks the token and closes the database at once, not after the long stream."""
    with SessionLocal() as db:
        current_user(credentials, db)
    return credentials.credentials


@router.post("/chat")
async def chat(data: ChatIn, token: str = Depends(signed_in_token)):
    queue: asyncio.Queue = asyncio.Queue()
    history = [m.model_dump() for m in data.messages]
    pending = data.pending.model_dump() if data.pending else None

    async def work():
        try:
            await run_agent(token, history, pending, queue.put)
        except Exception:
            logging.exception("chat failed")
            await queue.put({"type": "error", "message": "Genie is busy. Please try again."})
        finally:
            await queue.put(None)

    async def events():
        task = asyncio.create_task(work())
        try:
            while (event := await queue.get()) is not None:
                yield f"data: {json.dumps(event)}\n\n"
            yield 'data: {"type": "done"}\n\n'
        finally:
            task.cancel()

    return StreamingResponse(events(), media_type="text/event-stream")