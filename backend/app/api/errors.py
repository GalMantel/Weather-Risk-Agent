"""Uniform error JSON: {"error": {"code", "message", "trace_id"}}."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.deps import trace_id_of
from app.observability.logging import get_logger

log = get_logger("errors")


class ApiError(HTTPException):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(status_code=status, detail=message)
        self.code = code


def _resp(request: Request, status: int, code: str, message: str) -> JSONResponse:
    tid = trace_id_of(request)
    return JSONResponse({"error": {"code": code, "message": message, "trace_id": tid}},
                        status_code=status, headers={"X-Trace-Id": tid})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(request: Request, e: ApiError):
        return _resp(request, e.status_code, e.code, str(e.detail))

    @app.exception_handler(HTTPException)
    async def _http(request: Request, e: HTTPException):
        return _resp(request, e.status_code, "http_error", str(e.detail))

    @app.exception_handler(RequestValidationError)
    async def _val(request: Request, e: RequestValidationError):
        msg = "; ".join(f"{'.'.join(str(p) for p in x['loc'])}: {x['msg']}" for x in e.errors())
        return _resp(request, 422, "validation_error", msg)

    @app.exception_handler(Exception)
    async def _any(request: Request, e: Exception):
        log.exception("unhandled_error")
        return _resp(request, 500, "internal_error", "Internal server error")
