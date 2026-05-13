from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError as PydanticValidationError

from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import ConflictError, ExternalServiceError, ForgeDeskError, NotFoundError, ValidationError
from app.schemas.common import ErrorResponse


def _cors_origins() -> list[str]:
    try:
        configured_origin = get_settings().backend_cors_origin
    except PydanticValidationError:
        configured_origin = "http://localhost:3000"

    origins = [configured_origin]
    localhost_origin = "http://localhost:3000"
    loopback_origin = "http://127.0.0.1:3000"

    if configured_origin == localhost_origin:
        origins.append(loopback_origin)
    elif configured_origin == loopback_origin:
        origins.append(localhost_origin)

    return origins


def _request_validation_detail(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "request validation failed"

    first_error = errors[0]
    message = first_error.get("msg")
    if not message:
        return "request validation failed"

    location = list(first_error.get("loc") or ())
    if location and location[0] in {"body", "query", "path"}:
        location = location[1:]

    if location:
        normalized_location = ".".join(str(part) for part in location)
        return f"{normalized_location}: {message}"

    return str(message)


app = FastAPI(title="ForgeDesk API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)


def _error_response(error: ForgeDeskError, status_code: int) -> JSONResponse:
    payload = ErrorResponse(code=error.code, detail=error.detail)
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


@app.exception_handler(ValidationError)
async def handle_validation_error(_request: Request, exc: ValidationError) -> JSONResponse:
    return _error_response(exc, 422)


@app.exception_handler(NotFoundError)
async def handle_not_found_error(_request: Request, exc: NotFoundError) -> JSONResponse:
    return _error_response(exc, 404)


@app.exception_handler(ConflictError)
async def handle_conflict_error(_request: Request, exc: ConflictError) -> JSONResponse:
    return _error_response(exc, 409)


@app.exception_handler(ExternalServiceError)
async def handle_external_service_error(_request: Request, exc: ExternalServiceError) -> JSONResponse:
    return _error_response(exc, 502)


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    payload = ErrorResponse(code="validation_error", detail=_request_validation_detail(exc))
    return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))


@app.get("/")
async def root() -> dict[str, str]:
    return {"name": "ForgeDesk API"}
