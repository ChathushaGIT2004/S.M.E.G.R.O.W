from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ============================================================
# PASSWORD CREDENTIAL
# ============================================================

class AuthCredentialCreate(BaseModel):
    user_id: int
    password: str = Field(min_length=8, max_length=256)


class AuthCredentialUpdate(BaseModel):
    password: str = Field(min_length=8, max_length=256)


class AuthCredentialRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    credential_id: int
    user_id: int
    is_primary: bool
    is_verified: bool
    last_login: datetime | None = None
    created_at: datetime
    updated_at: datetime
    failed_login_attempt: int
    locked_until: datetime | None = None


# ============================================================
# LOGIN / OTP
# ============================================================

class PasswordLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class EmailLoginRequest(BaseModel):
    email: EmailStr


class EmailLoginVerifyRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=4, max_length=12)


# ============================================================
# PASSWORD RESET
# ============================================================

class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=4, max_length=12)
    new_password: str = Field(min_length=8, max_length=256)


class PasswordResetRead(BaseModel):
    password_reset: bool


class OtpRequestRead(BaseModel):
    email: str
    expires_in_minutes: int


# ============================================================
# BUSINESS ROLES
# Single definition only.
# ============================================================

class BusinessRoleSummary(BaseModel):
    # Opaque, temporary-session-bound membership reference.
    # No BusinessUser/Business database id is exposed during login selection.
    switch_ref: str
    business_name: str | None = None
    logo_url: str | None = None
    role: str
    status: str


# ============================================================
# IDENTITY SUCCESS
#
# Both password login and email OTP return a TEMPORARY session.
# ============================================================

class LoginRead(BaseModel):
    user_name: str
    email: str

    session_token: str
    session_type: str

    authentication_method: str

    has_business_roles: bool
    business_roles: list[BusinessRoleSummary]

    temporary_reason: str
    next_action: str
    expires_at: datetime


# ============================================================
# SELECT BUSINESS
# ============================================================

class BusinessSelectRequest(BaseModel):
    switch_ref: str = Field(min_length=35, max_length=64, pattern=r"^sw_[A-Za-z0-9_-]+$")


class BusinessSessionRead(BaseModel):
    # Browser-facing authentication response. Internal User, BusinessUser and
    # Business primary keys intentionally remain server-side.
    session_token: str
    session_type: str

    business_name: str | None = None
    role: str

    expires_at: datetime
    next_action: str = "DASHBOARD"

class SwitchBusinessRequest(BaseModel):
    switch_ref: str = Field(min_length=35, max_length=64, pattern=r"^sw_[A-Za-z0-9_-]+$")


class BusinessSwitchOptionRead(BaseModel):
    switch_ref: str
    business_name: str
    logo_url: str | None = None
    industry: str | None = None
    role: str
    status: str
    is_current: bool


class BusinessSwitchOptionsRead(BaseModel):
    items: list[BusinessSwitchOptionRead]
    total: int
