"""WSGI entry point for deploying the planner to Vercel."""

from __future__ import annotations

from email.message import Message
from http import HTTPStatus
from io import BytesIO
import json
import os
from threading import Lock
from time import perf_counter
from typing import Any

import psycopg

from web_app import LOGIN_SESSIONS, PlannerHandler, initialize_store

_initialization_lock = Lock()


class WSGIPlannerHandler(PlannerHandler):
    """Adapt the existing request handler to Vercel's WSGI interface."""

    def send_response(self, code: int, message: str | None = None) -> None:
        self._status_code = code

    def send_header(self, keyword: str, value: str) -> None:
        self._response_headers.append((keyword, value))

    def end_headers(self) -> None:
        pass


def _ensure_store() -> None:
    if PlannerHandler.store is not None:
        return

    required = (
        "DATABASE_URL",
        "DEMO_LOGIN_EMAIL",
        "DEMO_LOGIN_PASSWORD",
        "SESSION_SECRET",
    )
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Set the required Vercel environment variables: " + ", ".join(missing)
        )
    secret = os.environ["SESSION_SECRET"]
    if len(secret.encode()) < 32:
        raise RuntimeError("SESSION_SECRET must contain at least 32 bytes.")

    with _initialization_lock:
        if PlannerHandler.store is None:
            LOGIN_SESSIONS.set_secret(secret)
            initialize_store(os.environ["DATABASE_URL"])


def _error_response(
    start_response: Any, status: HTTPStatus, message: str
) -> list[bytes]:
    body = json.dumps({"error": message}).encode()
    start_response(
        f"{status.value} {status.phrase}",
        [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("X-Content-Type-Options", "nosniff"),
        ],
    )
    return [body]


def app(environ: dict[str, Any], start_response: Any) -> list[bytes]:
    """Dispatch a WSGI request through the existing planner HTTP routes."""
    try:
        _ensure_store()
    except RuntimeError as error:
        return _error_response(
            start_response, HTTPStatus.SERVICE_UNAVAILABLE, str(error)
        )
    except psycopg.Error as error:
        print(f"[planner] PostgreSQL initialization failed: {error}")
        return _error_response(
            start_response,
            HTTPStatus.SERVICE_UNAVAILABLE,
            "PostgreSQL is unavailable. Check DATABASE_URL and the database provider.",
        )

    method = str(environ.get("REQUEST_METHOD", "GET")).upper()
    if method not in {"GET", "POST"}:
        return _error_response(
            start_response, HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed."
        )

    try:
        content_length = int(environ.get("CONTENT_LENGTH") or 0)
        if content_length < 0:
            raise ValueError
    except ValueError:
        return _error_response(
            start_response, HTTPStatus.BAD_REQUEST, "Invalid Content-Length."
        )

    headers = Message()
    headers["Content-Length"] = str(content_length)
    if environ.get("CONTENT_TYPE"):
        headers["Content-Type"] = str(environ["CONTENT_TYPE"])
    if environ.get("HTTP_COOKIE"):
        headers["Cookie"] = str(environ["HTTP_COOKIE"])
    body = b""
    if content_length <= 10_000_000:
        body = environ["wsgi.input"].read(content_length)

    handler = WSGIPlannerHandler.__new__(WSGIPlannerHandler)
    handler.command = method
    handler.path = str(environ.get("PATH_INFO", "/"))
    query = str(environ.get("QUERY_STRING", ""))
    if query:
        handler.path += "?" + query
    handler.headers = headers
    handler.rfile = BytesIO(body)
    handler.wfile = BytesIO()
    handler._request_started_at = perf_counter()
    handler._status_code = HTTPStatus.INTERNAL_SERVER_ERROR.value
    handler._response_headers = []

    if method == "GET":
        handler.do_GET()
    else:
        handler.do_POST()

    response_body = handler.wfile.getvalue()
    status = HTTPStatus(handler._status_code)
    start_response(
        f"{status.value} {status.phrase}",
        handler._response_headers,
    )
    return [response_body]
