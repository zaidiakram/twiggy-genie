from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route

from backend.api import account, chat, commerce, tracking
from backend.guardrails import GuardrailError
from backend.mcp_server import mcp, mcp_endpoint

# frontend folder: one level above backend/
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


# The MCP server needs this running while the app is up
@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.router.routes.append(Route("/mcp", endpoint=mcp_endpoint))
app.include_router(account.router)
app.include_router(commerce.router)
app.include_router(chat.router)
app.include_router(tracking.router)


# A broken safety rule becomes a clear 400 response
@app.exception_handler(GuardrailError)
def guardrail_error(request: Request, error: GuardrailError):
    return JSONResponse({"detail": str(error)}, status_code=400)


# Simple check that the server is running
@app.get("/api/health")
def health():
    return {"status": "ok"}


# Keep this last, otherwise it hides the routes written after it
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")