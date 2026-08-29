from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse, success_response
from app.core.session import get_db
from app.domains.identity.users.schema import UserCreate, UserRead, UserUpdate
from app.domains.identity.users.service import service

router = APIRouter(prefix="/users", tags=["User"])

@router.post("", response_model=APIResponse[UserRead], status_code=status.HTTP_201_CREATED)
def create_users(payload: UserCreate, db: Session = Depends(get_db)):
    try:
        entity = service.create(db, payload)
        return success_response("User created successfully", UserRead.model_validate(entity))
    except IntegrityError as exc:
        db.rollback()
        detail = str(getattr(exc, "orig", exc)).lower()
        if "users_email" in detail or "email" in detail:
            message = "An account already exists with this email address. Sign in instead or use another email."
        elif "users_nic" in detail or "nic" in detail:
            message = "An account already exists with this NIC. Use the existing account or check the NIC value."
        else:
            message = "This user could not be created because one of the unique account fields is already in use."
        raise HTTPException(status_code=409, detail=message) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _current_user_id(request: Request) -> int:
    session = getattr(request.state, "session", None)
    if session is None:
        raise HTTPException(status_code=401, detail="Valid session required.")
    return int(session.user_id)

@router.get("/me", response_model=APIResponse[UserRead])
def get_me(request: Request, db: Session = Depends(get_db)):
    entity = service.get(db, _current_user_id(request))
    return success_response("User retrieved successfully", UserRead.model_validate(entity))

@router.patch("/me", response_model=APIResponse[UserRead])
def update_me(payload: UserUpdate, request: Request, db: Session = Depends(get_db)):
    try:
        entity = service.update(db, _current_user_id(request), payload)
        return success_response("User updated successfully", UserRead.model_validate(entity))
    except Exception as exc:
        db.rollback(); raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.delete("/me", response_model=APIResponse[None])
def delete_me(request: Request, db: Session = Depends(get_db)):
    try:
        service.delete(db, _current_user_id(request))
        return success_response("User deleted successfully")
    except Exception as exc:
        db.rollback(); raise HTTPException(status_code=400, detail=str(exc)) from exc

# Compatibility endpoints remain self-only; they no longer expose other users.
@router.get("/{entity_id}", response_model=APIResponse[UserRead])
def get_users(entity_id: int, request: Request, db: Session = Depends(get_db)):
    if entity_id != _current_user_id(request): raise HTTPException(403, "You can only access your own user profile.")
    return get_me(request, db)

@router.get("", response_model=APIResponse[list[UserRead]])
def list_users(request: Request, db: Session = Depends(get_db)):
    entity = service.get(db, _current_user_id(request))
    return success_response("Current user retrieved successfully", [UserRead.model_validate(entity)])

@router.patch("/{entity_id}", response_model=APIResponse[UserRead])
def update_users(entity_id: int, payload: UserUpdate, request: Request, db: Session = Depends(get_db)):
    if entity_id != _current_user_id(request): raise HTTPException(403, "You can only update your own user profile.")
    return update_me(payload, request, db)

@router.delete("/{entity_id}", response_model=APIResponse[None])
def delete_users(entity_id: int, request: Request, db: Session = Depends(get_db)):
    if entity_id != _current_user_id(request): raise HTTPException(403, "You can only delete your own user profile.")
    return delete_me(request, db)
