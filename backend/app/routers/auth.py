from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.jwt_utils import create_access_token, get_current_user
from app.config import settings
from app.schemas.auth import LoginRequest, MeResponse, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest) -> TokenResponse:
    if body.username != settings.auth_username or body.password != settings.auth_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    token = create_access_token(body.username)
    return TokenResponse(access_token=token, username=body.username)


@router.get("/me", response_model=MeResponse)
async def me(username: str = Depends(get_current_user)) -> MeResponse:
    return MeResponse(username=username)
