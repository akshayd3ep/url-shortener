class AppException(Exception):
    """Base class for all handled application exceptions."""
    status_code: int = 500
    detail: str = "Internal server error"

    def __init__(self, detail: str | None = None):
        if detail:
            self.detail = detail
        super().__init__(self.detail)


class AliasAlreadyTakenError(AppException):
    status_code = 409
    detail = "This custom alias is already in use"


class ShortURLNotFoundError(AppException):
    status_code = 404
    detail = "Short URL not found"


class ShortURLExpiredError(AppException):
    status_code = 410
    detail = "This short URL has expired"


class ShortURLInactiveError(AppException):
    status_code = 410
    detail = "This short URL has been deactivated"


class CodeGenerationExhaustedError(AppException):
    status_code = 503
    detail = "Could not generate a unique short code, please retry"


class InvalidCredentialsError(AppException):
    status_code = 401
    detail = "Invalid email or password"


class EmailAlreadyRegisteredError(AppException):
    status_code = 409
    detail = "An account with this email already exists"


class NotAuthenticatedError(AppException):
    status_code = 401
    detail = "Authentication required"


class ForbiddenError(AppException):
    status_code = 403
    detail = "You do not have permission to perform this action"
