from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import User
from backend.schemas import UserSignup, UserLogin, UserProfileUpdate
from backend.security import (
    hash_password,
    verify_password,
    create_access_token,
)

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


def profile_data(user: User) -> dict:
    return {
        "user_id": user.id,
        "email": user.email,
        "city": user.city,
        "address": user.address,
        "diet": user.diet,
        "allergens": user.allergens or [],
        "budget": user.budget,
    }


@router.post("/signup")
def signup(
    user_data: UserSignup,
    db: Session = Depends(get_db),
):
    email = str(user_data.email).strip().lower()

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        )

    new_user = User(
        email=email,
        password_hash=hash_password(user_data.password),
        city=user_data.city,
        address=user_data.address,
        diet=user_data.diet if user_data.diet is not None else "veg",
        allergens=(
            user_data.allergens if user_data.allergens is not None else []
        ),
        budget=user_data.budget,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "User registered successfully",
        "user_id": new_user.id,
        "email": new_user.email,
    }


@router.post("/login")
def login(
    user_data: UserLogin,
    db: Session = Depends(get_db),
):
    email = str(user_data.email).strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if not user or not verify_password(
        user_data.password, user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    return {
        "message": "Login successful",
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user_id": user.id,
    }


@router.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return profile_data(current_user)


@router.put("/me")
def update_my_profile(
    profile: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.city = profile.city
    current_user.address = profile.address
    # Preserve existing diet/allergens/budget when omitted by the client.
    if profile.diet is not None:
        current_user.diet = profile.diet
    if profile.allergens is not None:
        current_user.allergens = profile.allergens
    if profile.budget is not None:
        current_user.budget = profile.budget

    db.commit()
    db.refresh(current_user)

    return profile_data(current_user)


@router.post("/token")
def login_for_swagger(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form_data.username.strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if not user or not verify_password(
        form_data.password, user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
    }