from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

# frontend folder: one level above backend/
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="Twiggy Genie")



@app.get("/api/health")
def health():
    return {"status": "ok"}



app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")