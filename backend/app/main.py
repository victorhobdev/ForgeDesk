from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.errors import ConflictError, ExternalServiceError, ForgeDeskError, NotFoundError, ValidationError
from app.schemas.common import ErrorResponse


app = FastAPI(title="ForgeDesk API")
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


@app.get("/")
async def root() -> dict[str, str]:
    return {"name": app.title}
