"""FastAPI application factory and startup wiring."""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from infrastructure.adapters.cache.redis_client import close_redis, init_redis
from observability import instrument_fastapi_tracing, setup_observability, setup_otlp_log_export
from observability.config import LogFormat, ObservabilitySettings
from observability.health import DatabaseCheck, RedisCheck

from api.api.errors.handlers import register_api_exception_handlers
from api.api.tomato_eval import router as tomato_eval_router
from api.api.tomato_gateway import router as tomato_gateway_router
from api.api.tomato_mcp import router as tomato_mcp_router
from api.api.v1.router import build_api_v1_router
from api.bootstrap.dependencies import BootstrapContainer
from api.bootstrap.initial_api_application_bootstrap import ensure_initial_api_application
from api.bootstrap.postgres_schema_handlers import register_postgres_schema_exception_handlers
from api.database.session import close_database, get_session_factory
from api.security.config import load_security_config
from api.security.logging import setup_secure_logging
from api.security.middleware import (
    CSRFProtectionMiddleware,
    MetricsAuthenticationMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
    TrustedHostMiddleware,
)
from api.security.rate_limiter import EnhancedRateLimitMiddleware

logger = logging.getLogger(__name__)


def _normalize_cors_allowed_origins(origins: list[str]) -> list[str]:
    """Split comma-separated origin entries (e.g. from a single env var) into discrete origins."""
    normalized: list[str] = []
    for raw in origins:
        for part in str(raw).split(","):
            cleaned = part.strip()
            if cleaned:
                normalized.append(cleaned)
    return normalized


def _expand_trusted_hosts_for_loopback(hosts: list[str]) -> list[str]:
    """Allow ``localhost`` and ``127.0.0.1`` interchangeably for probes and browser checks."""
    out = set(hosts)
    if "localhost" in out:
        out.add("127.0.0.1")
    if "127.0.0.1" in out:
        out.add("localhost")
    return sorted(out)


def _hostname_from_origin_or_host(value: str) -> str:
    """Return a bare hostname from a URL, host:port, or hostname."""
    cleaned = value.strip()
    if "://" in cleaned:
        cleaned = cleaned.split("://", 1)[1]
    return cleaned.split("/", 1)[0].split(":", 1)[0]


def _platform_public_hosts() -> list[str]:
    """
    Hosts that identify this API process itself.

    Browser CORS origins are the admin UI host. Server-side BFF calls and
    judges send the API's own Render hostname in ``Host``.
    """
    hosts: list[str] = []
    for raw in (
        os.getenv("RENDER_EXTERNAL_HOSTNAME"),
        os.getenv("RENDER_EXTERNAL_URL"),
        os.getenv("API_TRUSTED_HOSTS"),
    ):
        if not raw:
            continue
        for part in raw.split(","):
            host = _hostname_from_origin_or_host(part)
            if host:
                hosts.append(host)
    return hosts


def _trusted_hosts_for_middleware(
    hosts: list[str],
    *,
    allow_docker_desktop_scrape_host: bool,
) -> list[str]:
    """
    Build the ``TrustedHostMiddleware`` allowlist from CORS-derived hostnames.

    ``host.docker.internal`` is the Host header when Prometheus (in Docker) scrapes
    ``http://host.docker.internal:8000/metrics`` against an API bound on the host.
    """
    out = set(_expand_trusted_hosts_for_loopback(hosts))
    out.update(_platform_public_hosts())
    if allow_docker_desktop_scrape_host:
        out.add("host.docker.internal")
    return sorted(out)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler for startup and shutdown."""
    # Startup
    await init_redis(app.state.bootstrap_container.settings.redis_url)
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            await ensure_initial_api_application(session, app.state.bootstrap_container.settings)
            from infrastructure.tomato.repositories import SqlAlchemyCatalogueRepository

            from api.tomato.runtime import tomato_settings

            settings = tomato_settings()
            await SqlAlchemyCatalogueRepository(session).ensure_default_catalogue(
                gemini_model=settings.gemini_model,
                groq_model=settings.groq_model,
            )
            await session.commit()
        except Exception:
            await session.rollback()
            logger.exception("Database bootstrap failed during startup")
            raise

    yield
    # Shutdown
    await close_redis()
    await close_database()


def create_app(container: BootstrapContainer) -> FastAPI:
    """Create and configure FastAPI app with comprehensive security hardening."""
    # Load security configuration
    security_config = load_security_config(environment=container.settings.environment)

    # Setup secure logging with sensitive data masking
    setup_secure_logging(security_config.logging_security)

    logger.info(
        f"Creating {container.settings.service_name} with security hardening enabled",
        extra={
            "environment": container.settings.environment,
            "security_enabled": True,
        }
    )

    app = FastAPI(
        title=container.settings.service_name,
        version=container.settings.service_version,
        lifespan=lifespan,
        # Disable docs in production to reduce attack surface
        docs_url="/docs" if security_config.is_development() else None,
        redoc_url="/redoc" if security_config.is_development() else None,
    )
    app.state.bootstrap_container = container
    app.state.security_config = security_config

    # Setup observability (structured logging, metrics, tracing, health checks)
    obs_settings = ObservabilitySettings(
        service_name=container.settings.service_name,
        service_version=container.settings.service_version,
        environment=container.settings.environment,
        log_level=container.settings.logging.level,
        log_format=LogFormat.JSON if container.settings.logging.enable_json else LogFormat.TEXT,
        log_enable_correlation_id=container.settings.logging.enable_correlation_id,
        log_enable_trace_id=container.settings.logging.enable_trace_id,
        log_filter_sensitive_data=container.settings.logging.filter_sensitive_data,
        sensitive_keys=container.settings.logging.sensitive_keys,
        metrics_enabled=container.settings.observability.metrics_enabled,
        metrics_port=container.settings.observability.metrics_port,
        tracing_enabled=container.settings.observability.tracing_enabled,
        tracing_sample_rate=container.settings.observability.tracing_sample_rate,
        tracing_exporter=container.settings.observability.tracing_exporter,
        tracing_endpoint=container.settings.observability.tracing_endpoint,
        health_check_enabled=container.settings.observability.health_check_enabled,
        health_check_database=container.settings.observability.health_check_database,
        health_check_redis=container.settings.observability.health_check_redis,
        health_check_timeout_seconds=container.settings.observability.health_check_timeout_seconds,
    )

    # Create health checks
    health_checks = []
    if container.settings.observability.health_check_database:
        health_checks.append(
            DatabaseCheck(
                database_url=container.settings.database_url,
                enable_ssl=container.settings.database_enable_ssl,
            )
        )
    if container.settings.observability.health_check_redis:
        health_checks.append(RedisCheck(redis_url=container.settings.redis_url))

    setup_observability(
        app=app,
        service_name=container.settings.service_name,
        service_version=container.settings.service_version,
        environment=container.settings.environment,
        enable_metrics=container.settings.observability.metrics_enabled,
        enable_tracing=container.settings.observability.tracing_enabled,
        enable_health_checks=container.settings.observability.health_check_enabled,
        health_checks=health_checks,
        settings=obs_settings,
    )

    # SECURITY: Add security middleware (order matters - outer middleware executes first)
    cors_origins = _normalize_cors_allowed_origins(container.settings.cors.allowed_origins)

    # 1. Trusted host validation (prevent host header injection)
    allowed_hosts = cors_origins
    # Extract hosts from origins
    hosts = []
    for origin in allowed_hosts:
        if "://" in origin:
            host = origin.split("://")[1].split(":")[0]
            hosts.append(host)
        else:
            hosts.append(origin)
    if hosts:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=_trusted_hosts_for_middleware(
                hosts,
                allow_docker_desktop_scrape_host=security_config.is_development(),
            ),
        )

    # 2. Security headers
    app.add_middleware(SecurityHeadersMiddleware, security_config=security_config)

    # 3. Request size limits
    app.add_middleware(RequestSizeLimitMiddleware, security_config=security_config)

    # 4. CSRF protection (for cookie-based auth)
    app.add_middleware(CSRFProtectionMiddleware, security_config=security_config)

    # 5. Metrics endpoint protection
    app.add_middleware(MetricsAuthenticationMiddleware, security_config=security_config)

    # 6. Enhanced rate limiting with Redis support
    app.add_middleware(EnhancedRateLimitMiddleware, settings=security_config.rate_limit)

    # 7. Response compression for JSON payloads (rule 34)
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # 8. CORS (registered last so it is outermost and attaches headers to all responses)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=container.settings.cors.allow_credentials,
        allow_methods=container.settings.cors.allowed_methods,
        allow_headers=container.settings.cors.allowed_headers,
    )

    # Register exception handlers
    register_api_exception_handlers(app)
    register_postgres_schema_exception_handlers(app)

    # GET /health comes from observability.setup_observability (aggregated checks);
    # do not register a duplicate /health route here.

    # SECURITY FIX: Use only the v1 router to avoid duplicate auth endpoints
    # The v1 router includes Clean Architecture auth implementation
    # Legacy db_auth_router is deprecated and removed to prevent conflicts
    logger.info("Using unified v1 API router with Clean Architecture auth")
    app.include_router(build_api_v1_router(prefix=container.settings.api_prefix))
    app.include_router(tomato_gateway_router)
    app.include_router(tomato_eval_router)
    app.include_router(tomato_mcp_router)

    @app.get("/", tags=["root"], summary="Service metadata")
    def read_root() -> dict[str, str]:
        return {
            "service": container.settings.service_name,
            "version": container.settings.service_version,
        }

    logger.info(
        "Application created successfully with comprehensive security hardening",
        extra={
            "security_features": [
                "security_headers",
                "csrf_protection",
                "rate_limiting",
                "request_size_limits",
                "metrics_auth",
                "trusted_hosts",
                "sensitive_data_masking",
            ]
        }
    )

    instrument_fastapi_tracing(app, obs_settings)
    setup_otlp_log_export(obs_settings)

    return app
