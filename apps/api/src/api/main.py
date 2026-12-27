"""
Backend API entrypoint.

This module initializes the FastAPI application with proper configuration validation,
dependency injection, and fail-fast behavior.
"""

from __future__ import annotations

import logging
from pathlib import Path

from dotenv import load_dotenv
from py_config import fail_fast_on_invalid_config

from api.bootstrap.app_factory import create_app
from api.bootstrap.dependencies import build_container
from api.config.settings import load_settings
from api.config.startup_requirements import validate_api_serving_requirements

# Merge apps/api/.env into os.environ so undeclared keys are visible to the process.
_api_root = Path(__file__).resolve().parents[2]
_api_dotenv = _api_root / ".env"
try:
    load_dotenv(_api_dotenv, override=False)
except UnicodeDecodeError as exc:
    raise RuntimeError(
        f"{_api_dotenv} must be UTF-8 text (no UTF-16 / BOM). See apps/api/.env.example."
    ) from exc

# Configure logging before anything else
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Load and validate configuration (fail-fast if invalid)
logger.info("Loading and validating configuration...")
settings = load_settings()

logger.info("Validating integration requirements for serving...")
validate_api_serving_requirements(settings)

# Additional validation with fail-fast behavior
logger.info("Running startup validation checks...")
fail_fast_on_invalid_config(settings, exit_on_failure=True)

# Build dependency container
logger.info("Building dependency container...")
container = build_container(settings)

# Create FastAPI application
logger.info("Creating FastAPI application...")
app = create_app(container)

logger.info(f"✅ Backend API initialized successfully (environment: {settings.environment})")
