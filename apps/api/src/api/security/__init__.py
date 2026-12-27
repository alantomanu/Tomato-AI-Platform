"""Security module for comprehensive security hardening.

This module provides:
- Security configuration
- Security middleware (headers, CSRF, rate limiting)
- Secure logging with sensitive data masking
- Database security (TLS/SSL enforcement)
- Secure error handling
"""

from api.security.config import (
    CSRFSettings,
    InputValidationSettings,
    LoggingSecuritySettings,
    MonitoringSettings,
    RateLimitSettings,
    SecurityConfig,
    SecurityHeadersSettings,
    SessionSecuritySettings,
    load_security_config,
)
from api.security.database import (
    DatabaseSecurityValidator,
    create_secure_engine,
    validate_query_parameters,
)
from api.security.errors import (
    ErrorClassifier,
    SecureErrorResponse,
    handle_unexpected_error,
    handle_validation_error,
    log_security_relevant_error,
)
from api.security.logging import (
    SecurityLogger,
    SensitiveDataFilter,
    mask_sensitive_data,
    setup_secure_logging,
)
from api.security.middleware import (
    CSRFProtectionMiddleware,
    MetricsAuthenticationMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
    TrustedHostMiddleware,
)
from api.security.rate_limiter import (
    EnhancedRateLimitMiddleware,
    InMemoryRateLimitBackend,
    RateLimitBackend,
    RedisRateLimitBackend,
)

__all__ = [
    # Config
    "SecurityConfig",
    "SecurityHeadersSettings",
    "RateLimitSettings",
    "CSRFSettings",
    "SessionSecuritySettings",
    "InputValidationSettings",
    "LoggingSecuritySettings",
    "MonitoringSettings",
    "load_security_config",
    # Middleware
    "SecurityHeadersMiddleware",
    "CSRFProtectionMiddleware",
    "RequestSizeLimitMiddleware",
    "MetricsAuthenticationMiddleware",
    "TrustedHostMiddleware",
    "EnhancedRateLimitMiddleware",
    # Rate Limiting
    "RateLimitBackend",
    "InMemoryRateLimitBackend",
    "RedisRateLimitBackend",
    # Logging
    "SecurityLogger",
    "SensitiveDataFilter",
    "mask_sensitive_data",
    "setup_secure_logging",
    # Database
    "create_secure_engine",
    "validate_query_parameters",
    "DatabaseSecurityValidator",
    # Errors
    "SecureErrorResponse",
    "ErrorClassifier",
    "handle_validation_error",
    "handle_unexpected_error",
    "log_security_relevant_error",
]
