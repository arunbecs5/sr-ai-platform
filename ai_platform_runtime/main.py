"""FastAPI application entry point."""
import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from ai_platform_runtime.config.settings import get_settings
from ai_platform_runtime.api.middleware.correlation import CorrelationMiddleware
from ai_platform_runtime.api.middleware.logging_mw import LoggingMiddleware
from ai_platform_runtime.api.dependencies.database import init_db_pool, close_db_pool
from ai_platform_runtime.api.routes.health import router as health_router
from ai_platform_runtime.api.routes.conversations import router as conversations_router
from ai_platform_runtime.api.routes.agents import router as agents_router
from ai_platform_runtime.api.routes.documents import router as documents_router
from ai_platform_runtime.api.routes.knowledge import router as knowledge_router

logger = structlog.get_logger()


def _configure_logging(settings) -> None:
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
    ]
    if settings.debug:
        processors.append(structlog.dev.ConsoleRenderer())
    else:
        processors.append(structlog.processors.JSONRenderer())

    structlog.configure(
        processors=processors,
        logger_factory=structlog.PrintLoggerFactory(),
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    _configure_logging(settings)
    await logger.ainfo("starting_application", version=settings.app_version)
    await init_db_pool()
    await logger.ainfo("database_pool_initialized")
    yield
    await close_db_pool()
    await logger.ainfo("application_shutdown")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
    )

    # Middleware (order matters — first added = outermost)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(CorrelationMiddleware)

    # Routes
    app.include_router(health_router, prefix=settings.api_prefix)
    app.include_router(conversations_router, prefix=settings.api_prefix)
    app.include_router(agents_router, prefix=settings.api_prefix)
    app.include_router(documents_router, prefix=settings.api_prefix)
    app.include_router(knowledge_router, prefix=settings.api_prefix)

    return app


app = create_app()
