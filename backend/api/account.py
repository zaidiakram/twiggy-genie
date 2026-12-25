from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth import check_password, current_user, get_db, hash_password, issue_token
from backend.models import Restaurant, User
from backend.schemas import LoginIn, Profile, SignupIn, TokenOut

router = APIRouter(prefix="/api")


def city_centre(db: Session, city: str) -> tuple[float, float]:
    """The dataset gives no user location, so use the middle of the city's restaurants."""
    query = select(func.avg(Restaurant.lat), func.avg(Restaurant.lng))
    lat, lng = db.execute(query.where(Restaurant.city == city)).one()
    return float(lat), float(lng)


def create_user(db: Session, profile: Profile, **login) -> User:
    lat, lng = city_centre(db, profile.city)
    fields = profile.model_dump(include=set(Profile.model_fields))
    user = User(**fields, lat=lat, lng=lng, **login)
    db.add(user)
    db.commit()
    return user


@router.post("/signup", response_model=TokenOut)
def signup(data: SignupIn, db: Session = Depends(get_db)):
    try:
        user = create_user(
            db, data, email=data.email.lower(), password_hash=hash_password(data.password)
        )
    except IntegrityError:
        raise HTTPException(409, "This email is already registered")
    return TokenOut(token=issue_token(db, user.id))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user is None or not check_password(user.password_hash, data.password):
        raise HTTPException(401, "Wrong email or password")
    return TokenOut(token=issue_token(db, user.id))


@router.get("/profile", response_model=Profile)
def get_profile(user: User = Depends(current_user)):
    return user


@router.put("/profile", response_model=Profile)
def update_profile(
    data: Profile, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    row = db.get(User, user.id)
    for name, value in data.model_dump().items():
        setattr(row, name, value)
    row.lat, row.lng = city_centre(db, data.city)
    db.commit()
    return row


# Required by the assignment: their tests create a fresh user with this
@router.post("/eval/token", response_model=TokenOut)
def eval_token(profile: Profile, db: Session = Depends(get_db)):
    user = create_user(db, profile)
    return TokenOut(token=issue_token(db, user.id))