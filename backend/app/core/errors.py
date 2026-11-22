"""Tuzilgan ilova xatolari."""


class AppError(Exception):
    status_code: int = 400
    code: str = "APP_ERROR"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class ValidationAppError(AppError):
    code = "VALIDATION_ERROR"
    status_code = 422


class SecurityAppError(AppError):
    code = "INVALID_INIT_DATA"
    status_code = 401


class RegistrationRequired(AppError):
    code = "REGISTRATION_REQUIRED"
    status_code = 403


class ForbiddenAppError(AppError):
    code = "FORBIDDEN"
    status_code = 403


class NotFoundAppError(AppError):
    code = "NOT_FOUND"
    status_code = 404


class ConflictAppError(AppError):
    code = "CONFLICT"
    status_code = 409
