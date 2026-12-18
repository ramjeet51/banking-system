class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class AuthenticationError(AppError):
    status_code, code = 401, "unauthenticated"


class PermissionDenied(AppError):
    status_code, code = 403, "forbidden"


class NotFoundError(AppError):
    status_code, code = 404, "not_found"


class ConflictError(AppError):
    status_code, code = 409, "conflict"


class BusinessRuleError(AppError):
    status_code, code = 422, "business_rule"


class InsufficientFunds(BusinessRuleError):
    code = "insufficient_funds"


class RateLimited(AppError):
    status_code, code = 429, "rate_limited"
