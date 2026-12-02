"""FastAPI entry point. Run locally with: uvicorn app.main:app --reload"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.modules.broker.client import BrokerError, BrokerNotConfiguredError

log = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        docs_url="/docs",
        openapi_url="/api/v1/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(api_router)

    @app.exception_handler(BrokerNotConfiguredError)
    def broker_not_configured(_: Request, __: BrokerNotConfiguredError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": "Alpaca is not connected. Add ALPACA_API_KEY and ALPACA_SECRET_KEY "
                "to .env and restart.",
                "code": "broker_not_configured",
            },
        )

    @app.exception_handler(BrokerError)
    def broker_error(_: Request, exc: BrokerError) -> JSONResponse:
        log.warning("Broker request failed: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "Alpaca request failed. Try again shortly.", "code": "broker_error"},
        )

    log.info(
        "API starting: environment=%s trading_mode=%s", settings.environment, settings.trading_mode
    )
    return app


app = create_app()
