import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .config import get_settings
from .routers import account, auth, health

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app() -> FastAPI:
    s = get_settings()  # fails fast if secrets are missing/weak
    root = Path(s.upload_dir)
    try:
        root.mkdir(parents=True, exist_ok=True)
        if not os.access(root, os.W_OK):
            raise PermissionError(root)
    except OSError as exc:
        raise RuntimeError(f"UPLOAD_DIR {root} is not writable") from exc

    docs = "/api/docs" if s.enable_docs else None
    app = FastAPI(
        title="Portfolio API",
        docs_url=docs,
        redoc_url=None,
        openapi_url="/api/openapi.json" if s.enable_docs else None,
    )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Never echo submitted values back (they may contain passwords).
        errors = []
        for e in exc.errors():
            loc = [str(p) for p in e.get("loc", []) if p not in ("body", "query", "path")]
            msg = str(e.get("msg", "Invalid value")).removeprefix("Value error, ")
            errors.append({"field": loc[0] if loc else "", "message": msg})
        return JSONResponse({"detail": "Please check the highlighted fields.", "errors": errors}, status_code=422)

    @app.middleware("http")
    async def no_store(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(account.router, prefix="/api")
    return app


app = create_app()
