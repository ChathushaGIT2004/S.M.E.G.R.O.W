from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    def http_exception_handler(_: Request, exc: StarletteHTTPException):
        # FastAPI/Starlette HTTPException.detail is intentionally written for the
        # API client. Preserve a string detail as the response message instead of
        # replacing it with the generic "Request failed" text. This is
        # especially important for expected conflicts such as duplicate users.
        message = exc.detail if isinstance(exc.detail, str) and exc.detail.strip() else "Request failed"

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "message": message,
                "data": None,
                "error": exc.detail
            }
        )

    @app.exception_handler(RequestValidationError)
    def validation_exception_handler(_: Request, exc: RequestValidationError):
        # Pydantic validation context can contain exception objects (for example
        # ValueError), which stdlib json.dumps cannot serialize directly. Convert
        # context values to strings so a normal 422 never becomes a 500.
        errors = []
        for item in exc.errors():
            safe_item = dict(item)
            if isinstance(safe_item.get("ctx"), dict):
                safe_item["ctx"] = {
                    key: str(value)
                    for key, value in safe_item["ctx"].items()
                }
            errors.append(safe_item)

        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "message": "Validation failed",
                "data": None,
                "error": errors
            }
        )

    @app.exception_handler(Exception)
    def unhandled_exception_handler(_: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": "Internal server error",
                "data": None,
                "error": str(exc)
            }
        )
