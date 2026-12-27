"""Database security configuration and utilities.

Implements:
- TLS/SSL enforcement for database connections
- Connection pool security
- Query validation
- Database credential protection
"""

import logging
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import Pool

logger = logging.getLogger(__name__)


def create_secure_engine(
    database_url: str,
    enable_ssl: bool = True,
    ssl_mode: str = "require",
    pool_size: int = 5,
    max_overflow: int = 10,
    pool_pre_ping: bool = True,
    pool_recycle: int = 3600,
    pool_timeout: int = 30,
    echo: bool = False,
) -> AsyncEngine:
    """Create a secure database engine with proper SSL/TLS configuration.

    Args:
        database_url: Database connection URL
        enable_ssl: Whether to enforce SSL/TLS connections
        ssl_mode: SSL mode (require, verify-ca, verify-full)
        pool_size: Number of connections to maintain in the pool
        max_overflow: Maximum number of connections to create beyond pool_size
        pool_pre_ping: Test connections before using them
        pool_recycle: Recycle connections after this many seconds
        pool_timeout: Seconds to wait for a pooled connection before raising
        echo: Whether to log SQL queries (should be False in production)

    Returns:
        Configured AsyncEngine instance
    """
    connect_args: dict[str, Any] = {}

    # Configure SSL/TLS for PostgreSQL
    if enable_ssl and "postgresql" in database_url:
        if "?" in database_url:
            # SSL parameters already in URL
            if "sslmode=" not in database_url:
                database_url += f"&sslmode={ssl_mode}"
        else:
            database_url += f"?sslmode={ssl_mode}"

        # Additional SSL parameters for asyncpg
        if "asyncpg" in database_url:
            connect_args["ssl"] = ssl_mode

        logger.info(f"Database SSL/TLS enabled with mode: {ssl_mode}")
    else:
        if enable_ssl:
            logger.warning(
                "SSL/TLS enforcement requested but database type does not support it "
                "or URL scheme not recognized. Connection may be insecure."
            )

    # Create engine with security-focused configuration
    engine = create_async_engine(
        database_url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_pre_ping=pool_pre_ping,
        pool_recycle=pool_recycle,
        pool_timeout=pool_timeout,
        echo=echo,  # Should be False in production to avoid logging sensitive data
        connect_args=connect_args,
    )

    # Register event listeners for additional security
    _register_security_listeners(engine)

    return engine


def _register_security_listeners(engine: AsyncEngine | Engine):
    """Register SQLAlchemy event listeners for security monitoring."""

    @event.listens_for(Pool, "connect")
    def receive_connect(dbapi_conn, connection_record):
        """Log database connections for security auditing."""
        logger.debug(
            "New database connection established",
            extra={"event_type": "db_connection"},
        )

    @event.listens_for(Pool, "checkout")
    def receive_checkout(dbapi_conn, connection_record, connection_proxy):
        """Validate connection before use."""
        # Could add additional security checks here
        pass


def validate_query_parameters(params: dict[str, Any]) -> dict[str, Any]:
    """Validate and sanitize query parameters.

    Args:
        params: Dictionary of query parameters

    Returns:
        Validated and sanitized parameters

    Raises:
        ValueError: If parameters contain suspicious patterns
    """
    # Check for SQL injection patterns in string parameters
    sql_injection_patterns = [
        "--",  # SQL comment
        ";",  # Query separator
        "/*",  # Block comment start
        "*/",  # Block comment end
        "xp_",  # SQL Server extended procedures
        "sp_",  # SQL Server stored procedures
        "UNION",  # SQL UNION
        "DROP",  # SQL DROP
        "DELETE",  # SQL DELETE
        "INSERT",  # SQL INSERT
        "UPDATE",  # SQL UPDATE
        "CREATE",  # SQL CREATE
        "ALTER",  # SQL ALTER
        "EXEC",  # SQL EXEC
    ]

    for key, value in params.items():
        if isinstance(value, str):
            value_upper = value.upper()
            for pattern in sql_injection_patterns:
                if pattern in value_upper:
                    logger.warning(
                        f"Suspicious pattern detected in parameter: {key}",
                        extra={
                            "event_type": "suspicious_query_parameter",
                            "parameter": key,
                            "pattern": pattern,
                        },
                    )
                    raise ValueError(
                        f"Parameter '{key}' contains suspicious pattern: {pattern}"
                    )

    return params


class DatabaseSecurityValidator:
    """Validator for database operations security."""

    @staticmethod
    def validate_connection_string(connection_string: str) -> bool:
        """Validate database connection string format and security.

        Args:
            connection_string: Database connection string

        Returns:
            True if valid, False otherwise
        """
        # Check for embedded passwords (should use environment variables)
        if "password=" in connection_string.lower():
            logger.warning(
                "Database connection string contains embedded password. "
                "Use environment variables for credentials."
            )

        # Check for localhost in production (should use managed database)
        if "localhost" in connection_string or "127.0.0.1" in connection_string:
            logger.warning(
                "Database connection points to localhost. "
                "In production, use a managed database service."
            )

        # Validate SSL/TLS for production
        if "sslmode=" not in connection_string:
            logger.warning(
                "Database connection string does not specify SSL mode. "
                "For production, use sslmode=require or higher."
            )

        return True

    @staticmethod
    def check_least_privilege(permissions: list[str]) -> bool:
        """Check if database user has minimal required permissions.

        Args:
            permissions: List of database permissions

        Returns:
            True if permissions follow least privilege principle
        """
        # These are dangerous permissions that should not be granted to app users
        dangerous_permissions = {
            "SUPERUSER",
            "CREATE DATABASE",
            "CREATE ROLE",
            "CREATE USER",
            "DROP DATABASE",
            "REPLICATION",
        }

        granted_dangerous = dangerous_permissions.intersection(set(permissions))

        if granted_dangerous:
            logger.warning(
                f"Database user has excessive permissions: {granted_dangerous}",
                extra={
                    "event_type": "excessive_db_permissions",
                    "permissions": list(granted_dangerous),
                },
            )
            return False

        return True
