from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.config import database_url

url = database_url()
# Neon's pooled connection does not work with prepared statements
options = {"prepare_threshold": None} if url.startswith("postgresql") else {}

# pool_pre_ping: check a connection is alive before using it
engine = create_engine(url, pool_pre_ping=True, connect_args=options)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass