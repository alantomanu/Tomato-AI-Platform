#!/usr/bin/env python3
"""Adapt cursor rules from Praxis/faculty-readiness for full-stack-developer-platform-boilerplate."""

from __future__ import annotations

from pathlib import Path

RULES = Path(__file__).resolve().parents[1] / ".cursor" / "rules"

REPLACEMENTS: list[tuple[str, str]] = [
    ("@praxis/web-config", "@fsdp/web-config"),
    ("@praxis/ui", "@fsdp/ui"),
    ("@praxis/operator-portal-core", "@fsdp/ui"),
    ("@praxis/user-portal-core", "@fsdp/ui"),
    ("@praxis/", "@fsdp/"),
    ("@praxis/praxis-web", "@fsdp/admin-web"),
    ("@praxis/platform-web", "@fsdp/admin-web"),
    ("apps/{praxis-web,praxis-web,platform-web}", "apps/{admin-web,client-web}"),
    ("apps/{praxis-web,platform-web}", "apps/{admin-web,client-web}"),
    ("apps/{api,platform-api}", "apps/api"),
    ("apps/platform-api", "apps/api"),
    ("platform-api", "api"),
    ("praxis-web, praxis-web, and platform-web", "admin-web and optional client-web"),
    ("praxis-web`, `praxis-web`, `platform-web`", "`admin-web` and optional `client-web`"),
    ("`praxis-web`, `praxis-web`, `platform-web`", "`admin-web`; add `client-web` under `apps/` when needed"),
    ("`praxis-web` (operators and faculty teaching), `praxis-web` (student learning), `platform-web` (platform engineering)", "`admin-web` (operators); add `client-web` (or audience-specific name) under `apps/` for end users"),
    ("apps/praxis-web", "apps/admin-web"),
    ("apps/platform-web", "apps/admin-web"),
    ("apps/praxis-web", "apps/client-web"),
    ("praxis-web-rbac", "admin-web"),
    ("docs/dev/LINEAR-WORKFLOW.md", "docs/linear-workflow.md"),
    ("docs/dev/E2E-TESTING.md", "docs/DEV.md"),
    ("docs/dev/TESTING-PYRAMID.md", "**08-testing-and-validation.mdc**"),
    ("docs/dev/RBAC_ENDPOINT_PERMISSIONS.md", "**07-auth-session-and-security.mdc**"),
    ("docs/dev/RBAC_PERMISSION_CATALOG.md", "**07-auth-session-and-security.mdc**"),
    ("docs/rules/SECURITY.md", "docs/security/SECURITY.md"),
    ("Faculty Readiness Platform", "Full stack developer platform boilerplate"),
    ("faculty-readiness-platform", "full-stack-developer-platform-boilerplate"),
    ("This repository contains multiple Next.js portals for **Praxis**.", "This repository is a full-stack monorepo; Next.js apps live under `apps/` (today: **admin-web**)."),
    ("confirm app (`praxis-web`, `praxis-web`, or `platform-web`)", "confirm app (`admin-web` vs a dedicated client app, e.g. **`client-web`**)"),
    ("Apps: **`praxis-web`** (operators and faculty teaching), **`praxis-web`** (student learning), **`platform-web`** (platform engineering)", "Apps: **`admin-web`** (operators); add **`client-web`** (or audience-specific name) under `apps/` for end users"),
    ("apps/{admin-web,user-app,platform-web}", "apps/{admin-web,client-web}"),
    ("apps/{admin-web,user-app}", "apps/{admin-web,client-web}"),
    ("apps/{api,worker,platform-api}", "apps/{api,worker}"),
    ("user-app", "client-web"),
    ("admin-web, user-app, platform-web", "admin-web and optional client-web (e.g. client-web)"),
    ("`admin-web`, `user-app`", "`admin-web` and client apps under `apps/`"),
    ("**`admin-web`**, **`user-app`**", "**`admin-web`** and any client app under **`apps/`**"),
    ("import { Button } from \"@praxis/ui\";", 'import { Button } from "@fsdp/ui";'),
    ("  <portal-name>/", "  admin-web/  # or client-web/"),
    ("**Unit assessment recording telemetry** (`recordingTelemetry.ts`) must keep using structured sanitization for every event.", ""),
    ("docs/architecture/AGENT-SKILL-FOUNDATION.md", "docs/architecture/AGENT-SKILL-FOUNDATION.md (add when introducing governed skill agents)"),
    ("pnpm --filter @praxis/praxis-web build", "pnpm --filter @fsdp/admin-web build"),
    ("pnpm --filter @praxis/platform-web build", "pnpm --filter @fsdp/admin-web build"),
    ("OperatorPageFrame", "AdminPageContainer"),
    ("UserPageContainer", "AdminPageContainer"),
    ("ButtonLink", "Link"),
    ("packages/operator-portal-core", "packages/ui"),
    ("packages/user-portal-core", "packages/ui"),
    ("packages/notifications/", "packages/notifications/ (add workspace member when first email template needs i18n)"),
    ("**26** — audit trail table structure", "**09** — audit logging patterns"),
    ("**26-platform-audit-trail-and-engineer-access.mdc**", "**09-observability-and-monitoring.mdc**"),
    ("**39-rbac-micro-permissions.mdc**", "**07-auth-session-and-security.mdc**"),
    ("**39** (RBAC fine-grained action permissions — one key per endpoint handler)", "**07** (server-side authz on every protected path)"),
    ("**39** (institution RBAC fine-grained action permissions — one catalog key per endpoint handler)", "**07** (server-side authz)"),
    ("**39** = institution RBAC fine-grained action permissions", "**07** = auth, sessions, and RBAC patterns"),
    ("**39**", "**07**"),
    ("(RBAC keys / handlers)", "(authz / **07**)"),
    ("RBAC: one permission per new snapshot handler (**07**)", "Authz: server-side scope on new snapshot handlers (**07**)"),
    ("| Platform engineering | `apps/platform-web` |", "| Admin (operators) | `apps/admin-web` |"),
    ("| Institution (admin / faculty teaching) | `apps/praxis-web` |", "| Admin (operators) | `apps/admin-web` |"),
    ("| Student learning | `apps/praxis-web` |", "| End users (when shipped) | `apps/client-web` |"),
    ("canonical: `apps/mcq-gen-service` gRPC stream", "gRPC between internal services when both ends are yours"),
    ("pnpm validate-commit", "pnpm build (and `bash scripts/validate-config-hardening.sh` when config changes)"),
    ("`scripts/validate-commit-rules.sh`", "`scripts/validate-config-hardening.sh`"),
    ("for praxis-web,", "for admin-web,"),
    ("for praxis-web", "for admin-web"),
    ("praxis-web,", "admin-web,"),
]

# Praxis-only rules — do not copy; strip lingering references after adapt
SKIP_RULE_NUMBERS = {"26", "39"}


def adapt_file(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    # Remove duplicate portal names in globs after replacement
    text = text.replace("admin-web,admin-web,admin-web", "admin-web,client-web")
    text = text.replace("admin-web, admin-web, admin-web", "admin-web, optional client-web")
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    path.write_text(text, encoding="utf-8")


def main() -> None:
    for path in RULES.glob("*.mdc"):
        adapt_file(path)
    readme = RULES / "README.md"
    if readme.exists():
        adapt_file(readme)
    print(f"Adapted rules under {RULES}")


if __name__ == "__main__":
    main()
