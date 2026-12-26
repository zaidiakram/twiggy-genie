"""Live order tracking. Pushes each status change to the browser as a Server-Sent Event."""
import asyncio
import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from backend.api.chat import signed_in_token
from backend.auth import user_from_token
from backend.db import SessionLocal
from backend.services import orders

router = APIRouter(prefix="/api")

CHECK_EVERY_SECONDS = 2
# A serverless request cannot stay open for ever, so the browser reconnects after this
STREAM_SECONDS = 50
FINAL = {"DELIVERED", "CANCELLED"}


def read_status(token: str, order_id: int) -> str:
    """Opens the database only for this one read. Only the user's own order is found."""
    with SessionLocal() as db:
        return orders.track_order(db, user_from_token(db, token), order_id).status


@router.get("/orders/{order_id}/events")
async def order_events(order_id: int, token: str = Depends(signed_in_token)):
    first = await asyncio.to_thread(read_status, token, order_id)  # fails here if not yours

    async def events():
        status, sent = first, None
        for _ in range(STREAM_SECONDS // CHECK_EVERY_SECONDS):
            if status != sent:
                yield f"data: {json.dumps({'status': status})}\n\n"
                sent = status
            if status in FINAL:
                return
            await asyncio.sleep(CHECK_EVERY_SECONDS)
            status = await asyncio.to_thread(read_status, token, order_id)

    return StreamingResponse(events(), media_type="text/event-stream")