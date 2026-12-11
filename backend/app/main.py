"""Local health-only FastAPI service; no business or provider routes."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware

from .config import Settings
from .http_boundary import (
    ErrorBoundaryMiddleware,
    RequestMetadataMiddleware,
    error_response,
    http_error_response,
)


class Health(BaseModel):
    status: str = 'ok'


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(
        title='Sales Insight Foundation', version='0.3.1',
        docs_url=None, redoc_url=None, openapi_url=None,
    )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return http_error_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return error_response(request, 'VALIDATION_ERROR', 'Invalid request.', 422)

    @app.get('/health', response_model=Health)
    async def health():
        return Health()

    @app.get('/ready', responses={503: {'description': 'Required dependencies are not configured'}})
    async def ready(request: Request):
        return error_response(
            request, 'NOT_READY', 'Required application dependencies are not configured.', 503,
        )

    # add_middleware installs the last added middleware outermost. Metadata must
    # cover preflights, and CORS must decorate sanitized application failures.
    app.add_middleware(ErrorBoundaryMiddleware)
    app.add_middleware(
        CORSMiddleware, allow_origins=list(settings.allowed_origins),
        allow_credentials=False, allow_methods=['GET'], allow_headers=[],
        expose_headers=['X-Request-ID'], max_age=600,
    )
    app.add_middleware(RequestMetadataMiddleware)
    return app


app = create_app()
