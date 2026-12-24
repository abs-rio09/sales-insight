"""Safe HTTP errors, correlation and allowlisted diagnostics for the foundation."""

import json
import logging
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Uvicorn configures this parent logger for local runs. Never use access logging
# for customer URLs; the documented startup command disables it.
logger = logging.getLogger('uvicorn.error.sales_insight')

HTTP_ERRORS = {
    400: ('BAD_REQUEST', 'Invalid request.'),
    401: ('UNAUTHENTICATED', 'Authentication required.'),
    403: ('FORBIDDEN', 'Operation not permitted.'),
    404: ('NOT_FOUND', 'Resource not found.'),
    405: ('METHOD_NOT_ALLOWED', 'Method not allowed.'),
    409: ('CONFLICT', 'Request conflicts with current state.'),
    410: ('GONE', 'Resource no longer available.'),
    413: ('PAYLOAD_TOO_LARGE', 'Request exceeds allowed size.'),
    422: ('VALIDATION_ERROR', 'Invalid request.'),
    429: ('RATE_LIMITED', 'Request limit reached.'),
    500: ('INTERNAL_ERROR', 'Unexpected service error.'),
    503: ('SERVICE_UNAVAILABLE', 'Service temporarily unavailable.'),
}

# Only controlled, status-specific protocol headers may cross the error boundary.
# Route code must use static/server-generated challenge and retry values.
PROTOCOL_HEADERS = {
    401: {'www-authenticate'},
    405: {'allow'},
    429: {'retry-after'},
    503: {'retry-after'},
}


class ApiError(Exception):
    """Expected domain failure. Every argument must be static or bounded row/field/code data."""

    def __init__(self, status: int, code: str, message: str,
                 details: tuple[dict[str, object], ...] = (),
                 headers: dict[str, str] | None = None) -> None:
        super().__init__(code)
        self.status, self.code, self.message = status, code, message
        self.details, self.headers = details, headers


def error_response(
    request: Request, code: str, message: str, status: int,
    headers: dict[str, str] | None = None, details: tuple[dict[str, object], ...] = (),
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={'error': {'code': code, 'message': message, 'details': list(details),
                           'request_id': request.state.request_id}},
        headers=headers,
    )


def http_error_response(request: Request, exc: HTTPException) -> Response:
    status = exc.status_code
    # HTTPException is intended for errors. Bodyless statuses must not emit JSON.
    if status in (204, 304) or 100 <= status < 200:
        return Response(status_code=status)
    code, message = HTTP_ERRORS.get(status, ('REQUEST_FAILED', 'Request failed.'))
    if status >= 500:
        code, message = HTTP_ERRORS.get(status, HTTP_ERRORS[500])
    allowed = PROTOCOL_HEADERS.get(status, set())
    headers = {name.lower(): value for name, value in (exc.headers or {}).items()
               if name.lower() in allowed and '\r' not in value and '\n' not in value}
    return error_response(request, code, message, status, headers)


class ErrorBoundaryMiddleware:
    """Translate unexpected pre-response exceptions; do not double-send responses."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        started = False

        async def observe(message: Message) -> None:
            nonlocal started
            if message['type'] == 'http.response.start':
                started = True
            await send(message)

        try:
            await self.app(scope, receive, observe)
        except Exception:
            scope['state']['internal_failure'] = True
            if started:
                # A response already on the wire cannot be replaced. Raise a
                # sanitized error without original exception context in logs.
                raise RuntimeError('Response interrupted.') from None
            response = error_response(
                Request(scope), 'INTERNAL_ERROR', 'Unexpected service error.', 500,
            )
            await response(scope, receive, send)


class RequestMetadataMiddleware:
    """Apply metadata to HTTP responses including framework CORS preflights."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        state = scope.setdefault('state', {})
        request_id = uuid4().hex  # Never trust a client-supplied request ID.
        state['request_id'] = request_id
        state['internal_failure'] = False
        start = perf_counter()
        status = 500

        async def add_headers(message: Message) -> None:
            nonlocal status
            if message['type'] == 'http.response.start':
                status = message['status']
                headers = MutableHeaders(scope=message)
                headers['Cache-Control'] = 'no-store'
                headers['X-Content-Type-Options'] = 'nosniff'
                headers['X-Request-ID'] = request_id
            await send(message)

        try:
            await self.app(scope, receive, add_headers)
        finally:
            # No URL, method (untrusted), body, header values, exception text,
            # user identifiers or arbitrary traceback enter this event.
            failed = state['internal_failure'] or status >= 500
            event = {
                'event': 'http_internal_error' if state['internal_failure'] else 'http_response',
                'request_id': request_id,
                'status': status,
                'duration_ms': round((perf_counter() - start) * 1000, 2),
            }
            logger.log(logging.WARNING if failed else logging.INFO,
                       json.dumps(event, separators=(',', ':')))
