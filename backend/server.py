from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api import account, commerce
from backend.guardrails import GuardrailError

# frontend folder: one level above backend/
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="Twiggy Genie")
app.include_router(account.router)
app.include_router(commerce.router)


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