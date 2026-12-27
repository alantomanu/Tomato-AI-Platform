"""How the authenticated user is labeled for clients (no PII policy in UI)."""

from domain.platform_roles import normalize_stored_platform_roles


def effective_portal_role(
    jwt_role: str | None,
    assigned_roles: list[str] | None,
) -> str:
    """Portal role for APIs and JWT clients: ``super_admin`` > ``admin`` > ``member`` (from DB roles)."""
    merged = normalize_stored_platform_roles(assigned_roles)
    role_set = set(merged)
    if "super_admin" in role_set:
        return "super_admin"
    if "admin" in role_set:
        return "admin"
    if jwt_role and str(jwt_role).strip().lower() == "admin":
        return "admin"
    return "member"


def resolve_session_display_name(
    platform_user_name: str,
    assigned_roles: list[str],
    super_admin_public_name: str | None,
) -> str:
    """Prefer configured super-admin label when the account holds that platform role."""
    base = (platform_user_name or "").strip() or "Member"
    name = (super_admin_public_name or "").strip()
    if "super_admin" in assigned_roles and name:
        return name
    return base
