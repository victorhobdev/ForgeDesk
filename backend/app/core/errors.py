from app.schemas.common import ErrorCode


class ForgeDeskError(Exception):
    code: ErrorCode

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class ValidationError(ForgeDeskError):
    code = ErrorCode.VALIDATION_ERROR


class NotFoundError(ForgeDeskError):
    code = ErrorCode.NOT_FOUND


class ConflictError(ForgeDeskError):
    code = ErrorCode.CONFLICT


class ExternalServiceError(ForgeDeskError):
    code = ErrorCode.EXTERNAL_SERVICE_ERROR
