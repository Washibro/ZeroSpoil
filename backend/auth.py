import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import RecoveryPartner, Supermarket, User

JWT_ALGO = "HS256"
TOKEN_TTL_HOURS = 24

_pwd_hasher = PasswordHash.recommended()
_bearer = HTTPBearer(auto_error=False)


def _jwt_secret() -> str:
    return os.getenv("JWT_SECRET", "zerospoil-dhaka-b2b-secret-key-2026")


def hash_password(password: str) -> str:
    return _pwd_hasher.hash(password)


def verify_password(plain_password: str, password_hash: Optional[str]) -> bool:
    if not password_hash:
        return False
    try:
        return _pwd_hasher.verify(plain_password, password_hash)
    except Exception:
        return False


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.full_name,
        "role": user.role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=TOKEN_TTL_HOURS)).timestamp()),
    }
    return jwt.encode(payload, _jwt_secret(), algorithm=JWT_ALGO)


def decode_access_token(token: str) -> Dict:
    try:
        return jwt.decode(token, _jwt_secret(), algorithms=[JWT_ALGO])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Please sign in again.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.")


def verify_google_credential(credential: str) -> Dict:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google Sign-In is not configured on this server (missing GOOGLE_CLIENT_ID).",
        )
    try:
        id_info = google_id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            client_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Google ID token verification failed: {exc}",
        )
    if not id_info.get("email") or not id_info.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incomplete Google account profile.")
    return id_info


def serialize_user(user: User, db: Session) -> Dict:
    store_name = None
    store_code = None
    partner_name = None
    partner_type = None
    if user.supermarket_id:
        s = db.query(Supermarket).filter(Supermarket.id == user.supermarket_id).first()
        if s:
            store_name = s.name
            store_code = s.code
    if user.partner_id:
        p = db.query(RecoveryPartner).filter(RecoveryPartner.id == user.partner_id).first()
        if p:
            partner_name = p.name
            partner_type = p.partner_type

    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "name": user.full_name,
        "avatar_url": user.avatar_url,
        "auth_provider": user.auth_provider,
        "role": user.role,
        "supermarket_id": user.supermarket_id,
        "store_name": store_name,
        "store_code": store_code,
        "partner_id": user.partner_id,
        "partner_name": partner_name,
        "partner_type": partner_type,
        "is_demo": user.is_demo,
        "can_change_password": bool(user.password_hash) and user.auth_provider in ("local", "both"),
    }


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first() if str(user_id).isdigit() else None
    if not user:
        user = db.query(User).filter(User.email == payload.get("email")).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account no longer exists.")
    return user


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not credentials or credentials.scheme.lower() != "bearer":
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = payload.get("sub")
        if str(user_id).isdigit():
            return db.query(User).filter(User.id == int(user_id)).first()
    except HTTPException:
        return None
    return None


def require_roles(*allowed_roles: str) -> Callable:
    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' lacks permission for this action.",
            )
        return user

    return _dep


def require_docs_admin(
    request: Request,
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
    user: Optional[User] = Depends(get_optional_user),
) -> str:
    """Allows either a logged-in admin JWT user OR a valid X-Admin-Key header."""
    if user and user.role == "admin":
        return user.email

    configured_key = os.getenv("DOCS_ADMIN_KEY", "").strip()
    if configured_key and x_admin_key and hmac.compare_digest(x_admin_key, configured_key):
        return f"admin-key:{request.client.host if request.client else 'local'}"

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Admin role or valid X-Admin-Key required to modify /docs settings.",
    )
