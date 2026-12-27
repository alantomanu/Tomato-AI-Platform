"""
Test architecture compliance.

Ensures the application layer follows clean architecture rules.
"""

import ast
import pathlib

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
_BACKEND_API_SERVICES = _REPO_ROOT / "apps" / "api" / "src" / "api" / "services"


def test_no_framework_dependencies() -> None:
    """Ensure application layer has no framework dependencies."""
    forbidden_imports = {
        "fastapi",
        "redis",
        "sqlalchemy",
        "psycopg2",
        "openai",
        "anthropic",
        "celery",
    }

    app_dir = pathlib.Path(__file__).parent.parent / "src" / "application"
    runtime_dir = app_dir / "runtime"
    python_files = [
        f for f in app_dir.rglob("*.py") if not (runtime_dir.exists() and f.is_relative_to(runtime_dir))
    ]

    violations = []

    for py_file in python_files:
        content = py_file.read_text()
        tree = ast.parse(content)

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    module = alias.name.split(".")[0]
                    if module in forbidden_imports:
                        violations.append(f"{py_file.name}: imports {module}")

            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    module = node.module.split(".")[0]
                    if module in forbidden_imports:
                        violations.append(f"{py_file.name}: imports from {module}")

    if violations:
        msg = "Application layer has forbidden dependencies:\n" + "\n".join(violations)
        raise AssertionError(msg)


def test_use_cases_use_interfaces() -> None:
    """Ensure use cases depend on interfaces, not implementations."""
    forbidden_patterns = [
        "PostgresRepository",
        "RedisCache",
        "OpenAIService",
        "AnthropicService",
        "S3Storage",
    ]

    app_dir = pathlib.Path(__file__).parent.parent / "src" / "application"
    use_cases_dir = app_dir / "use_cases"

    if not use_cases_dir.exists():
        return

    python_files = list(use_cases_dir.rglob("*.py"))
    violations = []

    for py_file in python_files:
        content = py_file.read_text()
        for pattern in forbidden_patterns:
            if pattern in content:
                violations.append(f"{py_file.name}: references concrete type {pattern}")

    if violations:
        msg = "Use cases reference concrete implementations:\n" + "\n".join(violations)
        raise AssertionError(msg)


def test_interfaces_are_protocols() -> None:
    """Ensure interfaces use Protocol or ABC."""
    interfaces_file = (
        pathlib.Path(__file__).parent.parent
        / "src"
        / "application"
        / "interfaces"
        / "repositories.py"
    )

    if not interfaces_file.exists():
        return

    content = interfaces_file.read_text()

    assert "Protocol" in content or "ABC" in content, (
        "Interfaces should use Protocol or ABC"
    )


def test_dtos_are_dataclasses() -> None:
    """Ensure DTOs are immutable dataclasses."""
    dto_dir = pathlib.Path(__file__).parent.parent / "src" / "application" / "dto"

    if not dto_dir.exists():
        return

    python_files = [f for f in dto_dir.glob("*.py") if f.name != "__init__.py"]

    for py_file in python_files:
        content = py_file.read_text()
        tree = ast.parse(content)

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if "DTO" in node.name:
                    has_dataclass = any(
                        isinstance(dec, ast.Name) and dec.id == "dataclass"
                        or isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Name)
                        and dec.func.id == "dataclass"
                        for dec in node.decorator_list
                    )

                    assert has_dataclass, f"{node.name} in {py_file.name} should be a dataclass"


def test_backend_api_services_avoid_direct_cloud_pdf_sdk_imports() -> None:
    """
    Backend ``api.services`` must not import storage or PDF/AI SDKs directly.

    Syllabus S3, Azure Content Understanding, and PyMuPDF belong in ``packages/infrastructure``;
    this tree should depend on gateway packages (``file_storage``, ``ai_services``, ``shared``)
    and injected abstractions only.
    """
    forbidden_roots = (
        "boto3",
        "botocore",
        "fitz",
        "pymupdf",
        "azure",
    )

    if not _BACKEND_API_SERVICES.is_dir():
        return

    violations: list[str] = []
    for py_file in _BACKEND_API_SERVICES.rglob("*.py"):
        tree = ast.parse(py_file.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".", 1)[0]
                    if root in forbidden_roots:
                        rel = py_file.relative_to(_REPO_ROOT)
                        violations.append(f"{rel}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if not node.module:
                    continue
                root = node.module.split(".", 1)[0]
                if root in forbidden_roots:
                    rel = py_file.relative_to(_REPO_ROOT)
                    violations.append(f"{rel}: from {node.module}")

    if violations:
        msg = "api.services imports forbidden SDK / provider modules:\n" + "\n".join(violations)
        raise AssertionError(msg)


def test_backend_api_services_avoid_infrastructure_package_imports() -> None:
    """
    ``api.services`` must not import ``packages/infrastructure`` directly.

    Composition roots (FastAPI routes, bootstrap) wire concrete adapters from ``infrastructure.*``.
    """
    if not _BACKEND_API_SERVICES.is_dir():
        return

    violations: list[str] = []
    for py_file in _BACKEND_API_SERVICES.rglob("*.py"):
        tree = ast.parse(py_file.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".", 1)[0]
                    if root == "infrastructure":
                        rel = py_file.relative_to(_REPO_ROOT)
                        violations.append(f"{rel}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.module.split(".", 1)[0] == "infrastructure":
                    rel = py_file.relative_to(_REPO_ROOT)
                    violations.append(f"{rel}: from {node.module}")

    if violations:
        msg = "api.services imports infrastructure (forbidden):\n" + "\n".join(violations)
        raise AssertionError(msg)


def test_backend_api_services_must_not_import_api_infrastructure() -> None:
    """
    ``api.services`` must not depend on ``api.infrastructure.*`` (composition lives at routes
    and other API boundaries). Persistence and integrations belong in ``packages/infrastructure``.
    """
    if not _BACKEND_API_SERVICES.is_dir():
        return

    violations: list[str] = []
    for py_file in _BACKEND_API_SERVICES.rglob("*.py"):
        tree = ast.parse(py_file.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    name = alias.name
                    if name.startswith("api.infrastructure."):
                        rel = py_file.relative_to(_REPO_ROOT)
                        violations.append(f"{rel}: import {name}")
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if mod.startswith("api.infrastructure."):
                    rel = py_file.relative_to(_REPO_ROOT)
                    violations.append(f"{rel}: from {mod}")

    if violations:
        msg = "api.services imports api.infrastructure (forbidden):\n" + "\n".join(violations)
        raise AssertionError(msg)


def test_application_use_cases_and_services_avoid_infrastructure_imports() -> None:
    """
    Use cases and domain-facing services must depend on ports (domain), not concrete adapters.

    Transaction/composition code lives under ``application/runtime`` and may import
    ``infrastructure`` to wire use cases for workers and the API bootstrap.
    """
    app_root = pathlib.Path(__file__).parent.parent / "src" / "application"
    scanned = [app_root / "use_cases", app_root / "services"]
    violations: list[str] = []
    for sub in scanned:
        if not sub.is_dir():
            continue
        for py_file in sub.rglob("*.py"):
            tree = ast.parse(py_file.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".", 1)[0] == "infrastructure":
                            rel = py_file.relative_to(_REPO_ROOT)
                            violations.append(f"{rel}: import {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    if node.module.split(".", 1)[0] == "infrastructure":
                        rel = py_file.relative_to(_REPO_ROOT)
                        violations.append(f"{rel}: from {node.module}")

    if violations:
        msg = "application use_cases/services import infrastructure (forbidden):\n" + "\n".join(
            violations
        )
        raise AssertionError(msg)


def test_domain_package_must_not_depend_on_outer_layers() -> None:
    """Domain is innermost: no infrastructure, frameworks, or application imports."""
    domain_root = _REPO_ROOT / "packages" / "domain" / "src" / "domain"
    if not domain_root.is_dir():
        return

    forbidden_roots = frozenset(
        {"infrastructure", "application", "shared", "fastapi", "sqlalchemy", "redis"}
    )
    violations: list[str] = []
    for py_file in domain_root.rglob("*.py"):
        tree = ast.parse(py_file.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".", 1)[0]
                    if root in forbidden_roots:
                        rel = py_file.relative_to(_REPO_ROOT)
                        violations.append(f"{rel}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".", 1)[0]
                if root in forbidden_roots:
                    rel = py_file.relative_to(_REPO_ROOT)
                    violations.append(f"{rel}: from {node.module}")

    if violations:
        msg = "domain/ depends on outer layers or frameworks (forbidden):\n" + "\n".join(violations)
        raise AssertionError(msg)


def test_application_curriculum_package_avoids_sqlalchemy() -> None:
    """Curriculum helpers under ``packages/application`` stay persistence-agnostic."""
    curriculum_dir = pathlib.Path(__file__).parent.parent / "src" / "application" / "curriculum"
    if not curriculum_dir.is_dir():
        return
    for py_file in curriculum_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".", 1)[0] == "sqlalchemy":
                        raise AssertionError(f"{py_file.name}: curriculum helpers must not use SQLAlchemy")
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".", 1)[0] == "sqlalchemy":
                    raise AssertionError(f"{py_file.name}: curriculum helpers must not use SQLAlchemy")


def test_database_sqlalchemy_persistence_avoids_domain_errors() -> None:
    """
    SQLAlchemy *persistence* adapters under ``infrastructure.adapters.database`` are I/O only.

    Domain failures are raised in the application layer (use cases) so infrastructure does not
    depend on ``domain.errors`` for HTTP-shaped exceptions.
    """
    root = _REPO_ROOT / "packages" / "infrastructure" / "src" / "infrastructure" / "adapters" / "database"
    if not root.is_dir():
        return
    for path in sorted(root.glob("sqlalchemy_*_persistence.py")):
        text = path.read_text(encoding="utf-8")
        if "domain.errors" in text:
            rel = path.relative_to(_REPO_ROOT)
            raise AssertionError(
                f"{rel.as_posix()} must not import domain.errors; map failures in application use cases."
            )
