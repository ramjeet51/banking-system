import logging

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.controllers import admin, auth, customer, public, staff
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.redis import get_redis
from app.database.session import get_engine
from app.middleware.security import RateLimitMiddleware, SecurityHeadersMiddleware


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO)
    cfg = get_settings()
    prefix = cfg.API_PREFIX
    app = FastAPI(
        title=cfg.APP_NAME, version="1.0.0",
        docs_url=f"{prefix}/docs" if cfg.ENABLE_DOCS else None,
        redoc_url=f"{prefix}/redoc" if cfg.ENABLE_DOCS else None,
        openapi_url=f"{prefix}/openapi.json" if cfg.ENABLE_DOCS else None,
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware, allow_origins=cfg.cors_origin_list, allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Device-Id",
                       "Idempotency-Key"],
        expose_headers=["Content-Disposition"])

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return JSONResponse({"code": exc.code, "message": exc.message}, exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError):
        # never echo submitted values (they may contain passwords or ID numbers)
        errors = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]}
                  for e in exc.errors()]
        message = "; ".join(f"{e['field']}: {e['message']}" for e in errors)
        return JSONResponse({"code": "validation", "message": message, "errors": errors}, 422)

    @app.exception_handler(IntegrityError)
    async def conflict(_: Request, exc: IntegrityError):
        logging.getLogger("db").warning("integrity error: %s", type(exc.orig).__name__)
        return JSONResponse({"code": "conflict",
                             "message": "The request conflicts with existing data"}, 409)

    api = APIRouter(prefix=prefix)
    for router in (auth.router, customer.me, customer.router, staff.router, admin.router,
                   public.router):
        api.include_router(router)

    @api.get("/health", tags=["Health"])
    def health() -> dict[str, str]:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        get_redis().ping()
        return {"status": "ok"}

    app.include_router(api)
    return app


app = create_app()
