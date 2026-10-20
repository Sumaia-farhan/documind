from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import install_handlers
from app.core.logging import configure_logging
from app.middleware.request_id import request_id_middleware


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    app = FastAPI(
        title="DocuMind API",
        version="0.1.0",
        openapi_url="/api/v1/openapi.json",
        docs_url="/docs",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With", "Idempotency-Key"],
        expose_headers=["Content-Disposition", "X-Request-ID"],
    )
    app.middleware("http")(request_id_middleware)
    install_handlers(app)
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
