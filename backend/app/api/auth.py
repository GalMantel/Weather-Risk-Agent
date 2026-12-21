from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.api.errors import ApiError
from app.auth import User, current_user, issue_token, verify_credentials

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    username: str
    role: str
    display_name: str


class LoginResponse(BaseModel):
    token: str
    user: UserOut


def user_out(u: User) -> UserOut:
    return UserOut(username=u.username, role=u.role, display_name=u.display_name)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request):
    settings = request.app.state.settings
    user = verify_credentials(settings, body.username.strip(), body.password)
    if user is None:
        raise ApiError(401, "invalid_credentials", "Incorrect username or password.")
    return LoginResponse(token=issue_token(settings, user), user=user_out(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user_out(user)
