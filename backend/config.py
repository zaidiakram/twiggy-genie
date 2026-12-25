import os

from dotenv import load_dotenv

# Reads .env on your computer. On Vercel the values come from project settings.
load_dotenv()


def database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL is missing. Add it to .env or Vercel settings.")
    # Tell SQLAlchemy to use the psycopg 3 driver
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url