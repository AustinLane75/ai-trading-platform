"""FastAPI entry point. Run locally with: uvicorn app.main:app --reload"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.middleware import MaxBodySize, SecurityHeaders
from app.modules.ai.client import AIError, AINotConfiguredError
from app.modules.broker.client import BrokerError, BrokerNotConfiguredError

log = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    production = settings.environment == "production"
    # The interactive API docs list every endpoint; handy locally, not for the public.
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/api/v1/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(MaxBodySize, limit=settings.max_request_bytes)
    app.add_middleware(SecurityHeaders, production=production)
    app.include_router(api_router)

    @app.exception_handler(BrokerNotConfiguredError)
    def broker_not_configured(_: Request, __: BrokerNotConfiguredError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": "Your Alpaca practice account isn't connected yet. "
                "Connect it in Settings to see prices and trade.",
                "code": "broker_not_configured",
            },
        )

    @app.exception_handler(AINotConfiguredError)
    def ai_not_configured(_: Request, __: AINotConfiguredError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": "AI is not connected. Add OPENAI_API_KEY to .env and restart.",
                "code": "ai_not_configured",
            },
        )

    @app.exception_handler(AIError)
    def ai_error(_: Request, exc: AIError) -> JSONResponse:
        log.warning("AI request failed: %s", exc)
        message = (
            str(exc)
            if "allowed ranges" in str(exc)
            else (
                "The AI request failed. Check your OpenAI credit and spend limit, then try again."
            )
        )
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": message, "code": "ai_error"},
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
