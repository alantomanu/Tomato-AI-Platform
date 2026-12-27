#!/usr/bin/env python3
"""
Configuration validation script.

This script validates configuration for all services to ensure
they can start successfully with the current environment variables.

Usage:
    python scripts/validate-config.py
    python scripts/validate-config.py --service api
    python scripts/validate-config.py --environment dev
"""

import argparse
import sys
from pathlib import Path

# Add packages to path
sys.path.insert(0, str(Path(__file__).parent.parent / "packages" / "config" / "src"))

from py_config import ConfigError, load_config


def validate_base_config() -> bool:
    """Validate base configuration."""
    print("\n" + "=" * 60)
    print("Validating Base Configuration")
    print("=" * 60)

    try:
        from py_config import BaseServiceConfig

        config = load_config(BaseServiceConfig)
        print("✅ Base configuration is valid")
        print(f"   Service: {config.service_name}")
        print(f"   Environment: {config.environment}")
        print(f"   Database: {config.database_url.split('@')[1] if '@' in config.database_url else '[configured]'}")
        print(f"   Redis: {config.redis_url.split('@')[1] if '@' in config.redis_url else '[configured]'}")
        return True

    except ConfigError as error:
        print("❌ Base configuration validation failed:")
        print(f"   {error.getFormattedMessage() if hasattr(error, 'getFormattedMessage') else str(error)}")
        return False


def validate_api_config() -> bool:
    """Validate apps/api configuration."""
    print("\n" + "=" * 60)
    print("Validating API (apps/api) Configuration")
    print("=" * 60)

    try:
        sys.path.insert(
            0, str(Path(__file__).parent.parent / "apps" / "api" / "src")
        )
        from api.config.settings import load_settings
        from api.config.startup_requirements import validate_api_serving_requirements

        config = load_settings()
        validate_api_serving_requirements(config)
        print("✅ API configuration is valid")
        print(f"   Service: {config.service_name}")
        print(f"   Environment: {config.environment}")
        print(f"   API Prefix: {config.api_prefix}")
        print(f"   Docs Enabled: {config.should_enable_docs()}")
        print(f"   CORS Origins: {len(config.cors.allowed_origins)} origins")
        print(f"   Features: {sum(1 for f in vars(config.features).values() if f)} enabled")
        return True

    except ConfigError as error:
        print("❌ API configuration validation failed:")
        print(f"   {error}")
        return False
    except ImportError as error:
        print("⚠️  API not available for validation")
        print(f"   {error}")
        return True  # Don't fail if service not available


def validate_worker_config() -> bool:
    """Validate apps/worker configuration."""
    print("\n" + "=" * 60)
    print("Validating Worker (apps/worker) Configuration")
    print("=" * 60)

    try:
        sys.path.insert(
            0, str(Path(__file__).parent.parent / "apps" / "worker" / "src")
        )
        from dotenv import load_dotenv
        from worker.config.settings import load_settings
        from worker.config.startup_requirements import validate_worker_serving_requirements

        load_dotenv(Path(__file__).parent.parent / "apps" / "worker" / ".env", override=False)
        config = load_settings()
        validate_worker_serving_requirements(config)
        print("✅ Worker configuration is valid")
        print(f"   Service: {config.service_name}")
        print(f"   Environment: {config.environment}")
        print(f"   Worker Concurrency: {config.worker_concurrency}")
        print(f"   Outbox Enabled: {config.messaging.enable_outbox}")
        print(f"   Outbox Batch Size: {config.messaging.outbox_batch_size}")
        return True

    except ConfigError as error:
        print("❌ Worker configuration validation failed:")
        print(f"   {error}")
        return False
    except ImportError as error:
        print("⚠️  Worker not available for validation")
        print(f"   {error}")
        return True  # Don't fail if service not available


def main():
    """Main validation function."""
    parser = argparse.ArgumentParser(description="Validate service configuration")
    parser.add_argument(
        "--service",
        choices=["base", "api", "worker", "backend-api", "background-jobs", "all"],
        default="all",
        help="Service to validate (default: all). backend-api/background-jobs are legacy aliases.",
    )
    parser.add_argument(
        "--environment",
        choices=["dev", "qa", "staging", "prod"],
        help="Environment to validate (optional, uses current env)",
    )

    args = parser.parse_args()

    # Set environment if specified
    if args.environment:
        import os

        os.environ["ENVIRONMENT"] = args.environment
        print(f"\nValidating configuration for environment: {args.environment}")

    # Run validations
    results: dict[str, bool] = {}

    if args.service in ["base", "all"]:
        results["base"] = validate_base_config()

    if args.service in ["api", "backend-api", "all"]:
        results["api"] = validate_api_config()

    if args.service in ["worker", "background-jobs", "all"]:
        results["worker"] = validate_worker_config()

    # Print summary
    print("\n" + "=" * 60)
    print("Validation Summary")
    print("=" * 60)

    all_passed = all(results.values())
    failed = [service for service, passed in results.items() if not passed]

    if all_passed:
        print("✅ All configuration validations passed!")
        return 0
    else:
        print(f"❌ Configuration validation failed for: {', '.join(failed)}")
        print("\nPlease check your environment variables and try again.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
