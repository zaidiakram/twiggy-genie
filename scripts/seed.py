import json
from pathlib import Path

from sqlalchemy import func, insert, select

from backend.db import Base, SessionLocal, engine
from backend.models import Dish, Restaurant

DATA = Path(__file__).resolve().parent.parent / "data"


def load(name: str) -> list[dict]:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def main():
    # Creates only the tables that do not exist yet
    Base.metadata.create_all(engine)

    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Restaurant)) == 0:
            db.execute(insert(Restaurant), load("restaurants.json"))
            db.execute(insert(Dish), load("dishes.json"))
            db.commit()
        else:
            print("Data is already loaded.")

        for model in (Restaurant, Dish):
            count = db.scalar(select(func.count()).select_from(model))
            print(model.__tablename__, count)


if __name__ == "__main__":
    main()