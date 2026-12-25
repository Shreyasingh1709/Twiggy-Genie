from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User
from backend.security import hash_password, create_access_token


router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


class EvalProfile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1, max_length=100)
    budget: float = Field(gt=0, allow_inf_nan=False)


@router.post("/token")
def create_eval_token(
    profile: EvalProfile,
    db: Session = Depends(get_db)
):
    unique_id = uuid4().hex

    user = User(
        email=f"eval_{unique_id}@twiggy.test",
        password_hash=hash_password(uuid4().hex),
        city=profile.city.strip(),
        address=None,
        diet=profile.diet,
        allergens=[
            allergen.strip().lower()
            for allergen in profile.allergens
            if allergen.strip()
        ],
        budget=profile.budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "token": create_access_token(user.id)
    }