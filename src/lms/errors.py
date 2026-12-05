"""Application errors. Each carries a rule code that links it to the requirements (e.g. "BR-01").

The API layer turns them into RFC 9457 Problem Details responses (NFR-05).
"""


class AppError(Exception):
    status_code = 400

    def __init__(self, rule_code: str, message: str) -> None:
        super().__init__(message)
        self.rule_code = rule_code
        self.message = message


class BusinessRuleError(AppError):
    """A lending rule (BR-xx) forbids the operation."""

    status_code = 422


class InvalidInputError(AppError):
    """Input has the wrong format (e.g. an ISBN with 11 digits)."""

    status_code = 400


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    """Duplicate data or a concurrent change (NFR-04)."""

    status_code = 409


class AuthenticationError(AppError):
    status_code = 401


class PermissionDeniedError(AppError):
    status_code = 403
