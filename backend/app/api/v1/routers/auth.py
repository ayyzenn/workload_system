"""Web UI sign-in, checked against FWMS_LOGIN_USERNAME / FWMS_LOGIN_PASSWORD."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.security import verify_login

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(..., max_length=200)
    password: str = Field(..., max_length=500)


class LoginResult(BaseModel):
    success: bool


@router.post("/login", response_model=LoginResult, summary="Check the UI sign-in")
def login(payload: LoginRequest) -> LoginResult:
    verify_login(payload.username, payload.password)
    return LoginResult(success=True)
