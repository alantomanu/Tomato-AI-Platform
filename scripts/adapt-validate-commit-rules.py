#!/usr/bin/env python3
"""Adapt validate-commit-rules.sh from Praxis for full-stack-developer-platform-boilerplate."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "scripts" / "validate-commit-rules.sh"

REPLACEMENTS: list[tuple[str, str]] = [
    ("apps/platform-web/*|apps/praxis-web/*", "apps/admin-web/*|apps/client-web/*"),
    ("apps/platform-web/*.tsx|apps/platform-web/*.jsx|apps/praxis-web/*.tsx|apps/praxis-web/*.jsx",
     "apps/admin-web/*.tsx|apps/admin-web/*.jsx|apps/client-web/*.tsx|apps/client-web/*.jsx"),
    ("@praxis/design-tokens", "@fsdp/design-tokens"),
    ("@praxis/web-config", "@fsdp/web-config"),
    ("apps/platform-web/*|apps/praxis-web/*|packages/user-portal-core/*|packages/operator-portal-core/*|packages/web-config/*",
     "apps/admin-web/*|apps/client-web/*|packages/web-config/*"),
    ("apps/platform-web/src/*|apps/praxis-web/src/*", "apps/admin-web/src/*|apps/client-web/src/*"),
    ("apps/api/src/api/api/errors/*|apps/api/src/api/api/v1/routes/*|apps/platform-api/src/platform_api/api/errors/*|apps/platform-api/src/platform_api/api/v1/routes/*",
     "apps/api/src/api/api/errors/*|apps/api/src/api/api/v1/routes/*"),
    ("apps/praxis-web/src/*.tsx) I18N_PORTAL_SCAN=\"${I18N_PORTAL_SCAN} praxis-web\" ;;",
     "apps/admin-web/src/*.tsx) I18N_PORTAL_SCAN=\"${I18N_PORTAL_SCAN} admin-web\" ;;"),
    ("apps/platform-web/src/*.tsx) I18N_PORTAL_SCAN=\"${I18N_PORTAL_SCAN} platform-web\" ;;",
     "apps/client-web/src/*.tsx) I18N_PORTAL_SCAN=\"${I18N_PORTAL_SCAN} client-web\" ;;"),
    ("apps/platform-api/src/platform_api/bootstrap/app_factory.py|", ""),
    ("apps/platform-api/src/platform_api/security/database.py", ""),
    ("apps/praxis-web/*", "apps/admin-web/*"),
    ("apps/platform-web/*", "apps/client-web/*"),
    ("@praxis/praxis-web", "@fsdp/admin-web"),
    ("@praxis/platform-web", "@fsdp/admin-web"),
    ("packages/user-portal-core/*|", ""),
    ("packages/operator-portal-core/*|", ""),
    ("packages/operator-portal-core/*)", "packages/ui/*)"),
    ("packages/user-portal-core/*)", "packages/ui/*)"),
    ("export API_SERVICE_NAME=praxis-api", "export API_SERVICE_NAME=api"),
    ("export API_DATABASE_URL=postgresql+asyncpg://faculty_user:faculty_password@localhost:5432/faculty_readiness",
     "export API_DATABASE_URL=postgresql+asyncpg://faculty_user:faculty_password@localhost:5432/fsdp"),
]

# Remove Praxis-only blocks (line-based markers)
REMOVE_BLOCKS = [
    ("# --- Rule 31: generation errors in praxis-web must use display sanitizer ---",
     "# --- Targeted lint (changed files only) ---"),
    ("# --- Rule 40: study guide product flow requires full-stack Playwright coverage ---",
     "if [[ \"$FAIL\" -ne 0 ]]; then"),
]


def remove_block(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i == -1:
        return text
    j = text.find(end, i + len(start))
    if j == -1:
        return text
    return text[:i] + text[j:]


def main() -> None:
    text = TARGET.read_text(encoding="utf-8")
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    for start, end in REMOVE_BLOCKS:
        text = remove_block(text, start, end)

    # Skip i18n heuristics until message bundle exists
    i18n_guard = (
        'I18N_MESSAGES_READY=0\n'
        '[[ -f packages/web-config/messages/en.json ]] && I18N_MESSAGES_READY=1\n\n'
    )
    marker = "# --- Rule 32: web-config message locale parity when messages change ---"
    if marker in text and "I18N_MESSAGES_READY" not in text:
        text = text.replace(marker, i18n_guard + marker)

    text = text.replace(
        'if [[ "$I18N_MESSAGES_TOUCHED" -eq 1 ]]',
        'if [[ "$I18N_MESSAGES_READY" -eq 1 && "$I18N_MESSAGES_TOUCHED" -eq 1 ]]',
    )
    text = text.replace(
        "# --- Rule 32: obvious hardcoded UI literals in changed portal TSX (heuristic) ---",
        'if [[ "$I18N_MESSAGES_READY" -eq 1 ]]; then\n# --- Rule 32: obvious hardcoded UI literals in changed portal TSX (heuristic) ---',
    )
    portal_scan = "# --- Rule 32: full-portal scan when portal TSX changes (strict checker) ---"
    if portal_scan in text:
        text = text.replace(
            portal_scan,
            portal_scan + "\n# (continued inside I18N_MESSAGES_READY guard)",
        )
    # Close i18n guard before rule 31 API errors
    rule31 = "# --- Rule 31: no str(exc) / wire detail on changed API error and route files ---"
    if 'if [[ "$I18N_MESSAGES_READY" -eq 1 ]]; then' in text and rule31 in text:
        text = text.replace(rule31, "fi\n\n" + rule31)

    # Relax rule 31 detail=str(exc) for boilerplate (still uses detail per 06) — only block str(exc)
    text = text.replace(
        'fail "HTTP detail=str(exc) in $f — use error_code + context only (rule 31)"',
        'fail "HTTP detail=str(exc) in $f — use safe ErrorMessages.get / error_code (rules 06, 31)"',
    )

    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")

    TARGET.write_text(text, encoding="utf-8")
    print(f"Adapted {TARGET}")


if __name__ == "__main__":
    main()
