"""
Presentation layer rules (``02-backend-architecture.mdc`` § Presentation).

Under ``api.api``, route and controller modules must not import persistence,
infrastructure, the bootstrap graph, Redis clients, or ``application.runtime``;
they validate with Pydantic, call application use cases / facades, and map
responses. Composition (Depends, DB session, Redis, container) lives in
``api.wiring``.
"""

from __future__ import annotations

import ast
import pathlib

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[5]
_API_API_ROOT = _REPO_ROOT / "apps" / "api" / "src" / "api" / "api"

# Relative to ``api/api/``. Intentionally empty: add paths only while migrating legacy routes.
_PRESENTATION_VIOLATION_ALLOWLIST: frozenset[str] = frozenset()


def _forbidden_import_roots() -> frozenset[str]:
    return frozenset(
        {
            "sqlalchemy",
            "infrastructure",
            "api.database",
            "redis",
            "api.bootstrap",
        }
    )


def _forbidden_module_prefixes() -> tuple[str, ...]:
    """Subpackages of ``application`` that are not part of the public presentation surface."""
    return ("application.runtime",)


def _violations_in_tree(tree: ast.AST) -> list[str]:
    out: list[str] = []
    roots = _forbidden_import_roots()
    prefixes = _forbidden_module_prefixes()

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            mod = node.module
            if any(mod == p or mod.startswith(f"{p}.") for p in prefixes):
                out.append(f"from {mod}")
                continue
            root = mod.split(".", 1)[0]
            if root in roots:
                out.append(f"from {mod}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name
                if any(name == p or name.startswith(f"{p}.") for p in prefixes):
                    out.append(f"import {name}")
                    continue
                root = name.split(".", 1)[0]
                if root in roots:
                    out.append(f"import {name}")
    return out


def test_presentation_package_avoids_direct_persistence_except_allowlist() -> None:
    assert _API_API_ROOT.is_dir(), f"missing {_API_API_ROOT}"

    scanned = list(_API_API_ROOT.rglob("*.py"))
    unexpected: list[str] = []

    for py_file in scanned:
        rel = py_file.relative_to(_API_API_ROOT).as_posix()
        if rel.startswith("wiring"):
            continue
        if rel in _PRESENTATION_VIOLATION_ALLOWLIST:
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        bad = _violations_in_tree(tree)
        if bad:
            unexpected.append(f"{rel}: " + ", ".join(bad))

    if unexpected:
        msg = (
            "Presentation modules under api.api violate import rules "
            "(see 02-backend-architecture.mdc — Presentation). "
            "Use api.wiring for composition; import application use cases / "
            "application.use_cases.http_workflows, not runtime or bootstrap.\n"
            + "\n".join(unexpected)
        )
        raise AssertionError(msg)


def test_presentation_allowlist_is_exact() -> None:
    """Fails if a listed file was fixed but not removed from the allowlist (keeps debt visible)."""
    assert _API_API_ROOT.is_dir()
    for rel in _PRESENTATION_VIOLATION_ALLOWLIST:
        path = _API_API_ROOT / rel
        assert path.is_file(), f"allowlist stale: missing {rel}"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        bad = _violations_in_tree(tree)
        assert bad, f"allowlist stale: {rel} no longer needs exception ({bad!r})"
