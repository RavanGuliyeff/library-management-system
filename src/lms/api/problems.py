"""Maps errors to RFC 9457 Problem Details responses (NFR-05)."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from lms.errors import AppError

PROBLEM_JSON = "application/problem+json"


def problem(status: int, rule: str, title: str, detail: str, **extra) -> JSONResponse:
    body = {"type": f"https://library.local/problems/{rule}", "title": title, "status": status,
            "detail": detail, "rule": rule, **extra}
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse(status_code=status, content=body, media_type=PROBLEM_JSON, headers=headers)


def register_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return problem(exc.status_code, exc.rule_code, type(exc).__name__, exc.message)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
        return problem(400, "VAL-REQUEST", "Invalid request", "The request body or parameters are invalid.",
                       errors=errors)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return problem(exc.status_code, f"HTTP-{exc.status_code}", "HTTP error", str(exc.detail))
