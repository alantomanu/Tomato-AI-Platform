"""PostgreSQL schema mismatch exception handlers (composition root only)."""

from __future__ import annotations

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import ProgrammingError

from api.api.errors.codes import ErrorCode
from api.api.errors.handlers import _build_error_response
from api.api.errors.messages import ErrorMessages

logger = logging.getLogger(__name__)


def _is_postgres_undefined_relation(exc: BaseException) -> bool:
    """True when PostgreSQL reports an undefined table/relation (SQLSTATE 42P01)."""
    cur: BaseException | None = exc
    for _ in range(8):
        if cur is None:
            return False
        sqlstate = getattr(cur, "sqlstate", None) or getattr(cur, "pgcode", None)
        if sqlstate == "42703":
            return False
        if sqlstate == "42P01":
            return True
        name = type(cur).__name__
        if name == "UndefinedColumnError":
            return False
        if name == "UndefinedTableError":
            return True
        nxt = getattr(cur, "__cause__", None)
        if nxt is None:
            nxt = getattr(cur, "orig", None)
        cur = nxt
    return False


def _is_postgres_undefined_column(exc: BaseException) -> bool:
    """True when PostgreSQL reports an undefined column (SQLSTATE 42703)."""
    cur: BaseException | None = exc
    for _ in range(8):
        if cur is None:
            return False
        sqlstate = getattr(cur, "sqlstate", None) or getattr(cur, "pgcode", None)
        if sqlstate == "42703":
            return True
        name = type(cur).__name__
        if name == "UndefinedColumnError":
            return True
        msg = str(cur).lower()
        if "undefinedcolumn" in msg.replace(" ", ""):
            return True
        if "column " in msg and "does not exist" in msg:
            return True
        nxt = getattr(cur, "__cause__", None)
        if nxt is None:
            nxt = getattr(cur, "orig", None)
        cur = nxt
    return False


def register_postgres_schema_exception_handlers(app: FastAPI) -> None:
    """Register SQLAlchemy ``ProgrammingError`` handler on the FastAPI app."""

    @app.exception_handler(ProgrammingError)
    async def handle_programming_error(
        request: Request, exc: ProgrammingError
    ) -> JSONResponse:
        """Map missing table/column to a stable schema-outdated response (run migrations)."""
        if _is_postgres_undefined_column(exc):
            logger.error(
                "Database schema missing expected column (undefined_column / 42703)",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                },
                exc_info=True,
            )
            return JSONResponse(
                status_code=HTTPStatus.SERVICE_UNAVAILABLE,
                content=_build_error_response(
                    code=ErrorCode.SCHEMA_OUTDATED,
                    detail=ErrorMessages.get(ErrorCode.SCHEMA_OUTDATED),
                ),
            )
        if _is_postgres_undefined_relation(exc):
            logger.error(
                "Database schema missing expected relation (undefined_table / 42P01)",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                },
                exc_info=True,
            )
            return JSONResponse(
                status_code=HTTPStatus.SERVICE_UNAVAILABLE,
                content=_build_error_response(
                    code=ErrorCode.SCHEMA_OUTDATED,
                    detail=ErrorMessages.get(ErrorCode.SCHEMA_OUTDATED),
                ),
            )

        logger.error(
            "SQL programming error",
            extra={
                "path": request.url.path,
                "method": request.method,
            },
            exc_info=True,
        )
        return JSONResponse(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            content=_build_error_response(
                code=ErrorCode.DATABASE_ERROR,
                detail=ErrorMessages.get(ErrorCode.DATABASE_ERROR),
            ),
        )
