from typing import Any, Generic, Optional, TypeVar
from pydantic import BaseModel

T = TypeVar("T")

class APIResponse(BaseModel, Generic[T]):
    success: bool
    message: str
    data: Optional[T] = None
    error: Optional[Any] = None

def success_response(message: str, data: T | None = None) -> APIResponse[T]:
    return APIResponse(success=True, message=message, data=data, error=None)

def error_response(message: str, error: Any = None) -> APIResponse[None]:
    return APIResponse(success=False, message=message, data=None, error=error)
