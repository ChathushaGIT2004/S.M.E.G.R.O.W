from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from passlib.hash import argon2

from app.core.config import settings


pwd_context = CryptContext(
    schemes=["argon2"],
    deprecated="auto"
)


# -------------------------------------------------
# Password
# -------------------------------------------------

def hash_password(password: str) -> str:
    return argon2.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return argon2.verify(password, hashed)


# -------------------------------------------------
# Access Token
# -------------------------------------------------

def create_access_token(data: dict) -> str:
    payload = data.copy()

    expire = datetime.utcnow() + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload.update({
        "type": "access",
        "exp": expire
    })

    return jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )


# -------------------------------------------------
# Refresh Token
# -------------------------------------------------

def create_refresh_token(data: dict) -> str:
    payload = data.copy()

    expire = datetime.utcnow() + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )

    payload.update({
        "type": "refresh",
        "exp": expire
    })

    return jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )


# -------------------------------------------------
# Decode Token
# -------------------------------------------------

def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
    except JWTError:
        return None


# -------------------------------------------------
# Extract Bearer Token
# -------------------------------------------------

def extract_bearer_token(auth_header: str | None) -> Optional[str]:
    """
    Authorization: Bearer <token>
    """

    if not auth_header:
        return None

    if not auth_header.startswith("Bearer "):
        return None

    return auth_header.replace("Bearer ", "", 1)


# -------------------------------------------------
# Validate Access Token
# -------------------------------------------------

def verify_access_token(token: str) -> Optional[dict]:

    payload = decode_token(token)

    if not payload:
        return None

    if payload.get("type") != "access":
        return None

    return payload


# -------------------------------------------------
# Validate Refresh Token
# -------------------------------------------------

def verify_refresh_token(token: str) -> Optional[dict]:

    payload = decode_token(token)

    if not payload:
        return None

    if payload.get("type") != "refresh":
        return None

    return payload