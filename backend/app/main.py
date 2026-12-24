"""Local FastAPI foundation with opt-in authenticated workspace operations."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware

from .config import Settings
from .auth import AuthRuntime, runtime_from_env, router as auth_router
from .analytics_api import router as analytics_router
from .export_api import router as export_router
from .import_api import router as import_router
from .http_boundary import (
    ApiError,
    ErrorBoundaryMiddleware,
    RequestMetadataMiddleware,
    error_response,
    http_error_response,
)


class Health(BaseModel):
    status: str = 'ok'


def create_app(settings: Settings | None = None, auth: AuthRuntime | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    auth = auth if auth is not None else runtime_from_env()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if auth is None:
            yield
            return
        try:
            auth.pool.open(wait=True, timeout=5)
            yield
        finally:
            auth.pool.close()
    app = FastAPI(
        title='Sales Insight Foundation', version='0.3.1',
        docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan,
    )

    app.state.auth = auth
    app.include_router(auth_router)
    app.include_router(import_router)
    app.include_router(analytics_router)
    app.include_router(export_router)

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        return error_response(request, exc.code, exc.message, exc.status, exc.headers, exc.details)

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
        allow_credentials=False, allow_methods=['GET', 'POST', 'DELETE'] if auth else ['GET'],
        allow_headers=['Authorization', 'Content-Type'] if auth else [],
        expose_headers=['X-Request-ID'], max_age=600,
    )
    app.add_middleware(RequestMetadataMiddleware)
    return app


app = create_app()
