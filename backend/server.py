from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.api import account

# frontend folder: one level above backend/
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="Twiggy Genie")
app.include_router(account.router)


# Simple check that the server is running
@app.get("/api/health")
def health():
    return {"status": "ok"}


# Keep this last, otherwise it hides the routes written after it
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")