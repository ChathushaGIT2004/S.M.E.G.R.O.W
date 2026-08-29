import asyncio

from starlette.requests import Request
from starlette.responses import Response

from app.security.middleware import SecurityMiddleware


def _request(path: str, method: str = "GET") -> Request:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
    }
    return Request(scope)


def test_media_get_bypasses_api_authentication():
    middleware = SecurityMiddleware(lambda scope, receive, send: None)

    async def call_next(request):
        return Response("ok", status_code=200)

    response = asyncio.run(
        middleware.dispatch(
            _request("/media/businesses/42/branding/logo-test.jpg", "GET"),
            call_next,
        )
    )

    assert response.status_code == 200


def test_media_head_bypasses_api_authentication():
    middleware = SecurityMiddleware(lambda scope, receive, send: None)

    async def call_next(request):
        return Response(status_code=200)

    response = asyncio.run(
        middleware.dispatch(
            _request("/media/businesses/42/products/item-test.webp", "HEAD"),
            call_next,
        )
    )

    assert response.status_code == 200
