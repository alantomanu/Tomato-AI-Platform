"""Device context service for session binding and anomaly detection."""

import hashlib
import secrets

from user_agents import parse


class DeviceContextData:
    """Data class for device context information."""

    def __init__(
        self,
        session_binding_id: str,
        normalized_user_agent: str | None = None,
        platform: str | None = None,
        client_hints: dict[str, str] | None = None,
        risk_score: float = 0.0,
        metadata: dict[str, str] | None = None,
    ) -> None:
        """Initialize device context data."""
        self.session_binding_id = session_binding_id
        self.normalized_user_agent = normalized_user_agent
        self.platform = platform
        self.client_hints = client_hints or {}
        self.risk_score = risk_score
        self.metadata = metadata or {}


class DeviceContextService:
    """
    Service for extracting and normalizing device/session context.

    This provides practical browser-compatible session binding and anomaly detection.
    NOT absolute proof of device identity, but a defense layer.

    Goals:
    - Bind sessions to normalized client context
    - Detect suspicious context changes
    - Support future stronger sender-constraining extensions
    """

    def generate_session_binding_id(self) -> str:
        """
        Generate a unique server-side session binding identifier.

        This is the primary binding anchor for the session.
        Stored in session record and validated on each request.

        Returns:
            Unique session binding ID
        """
        return secrets.token_urlsafe(32)

    def extract_from_request(
        self,
        user_agent: str | None = None,
        ip_address: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> DeviceContextData:
        """
        Extract and normalize device context from request metadata.

        Normalization reduces false positives from minor browser updates.

        Args:
            user_agent: User-Agent header
            ip_address: Client IP address (use carefully, may change on mobile)
            headers: Additional request headers (for client hints)

        Returns:
            Normalized device context data
        """
        headers = headers or {}

        # Generate session binding ID
        binding_id = self.generate_session_binding_id()

        # Normalize user agent to family level
        normalized_ua = None
        platform = None
        if user_agent:
            parsed = parse(user_agent)
            # Normalize to browser family and major version
            # e.g., "Chrome 120" instead of "Chrome 120.0.6099.129"
            browser_family = parsed.browser.family
            browser_major = parsed.browser.version_string.split('.')[0] if parsed.browser.version_string else "0"
            normalized_ua = f"{browser_family} {browser_major}"

            # Extract platform
            os_family = parsed.os.family
            platform = os_family if os_family else None

        # Extract client hints if available (modern browsers)
        client_hints = self._extract_client_hints(headers)

        # Calculate basic risk score (can be enhanced)
        risk_score = self._calculate_risk_score(
            user_agent=user_agent,
            ip_address=ip_address,
            client_hints=client_hints,
        )

        # Store additional metadata
        metadata = {}
        if ip_address:
            # Store IP hash instead of raw IP for privacy
            metadata["ip_hash"] = hashlib.sha256(ip_address.encode()).hexdigest()[:16]

        return DeviceContextData(
            session_binding_id=binding_id,
            normalized_user_agent=normalized_ua,
            platform=platform,
            client_hints=client_hints,
            risk_score=risk_score,
            metadata=metadata,
        )

    def validate_context_match(
        self,
        original_context: DeviceContextData,
        request_context: dict[str, str],
    ) -> tuple[bool, str | None]:
        """
        Validate that request context matches original session context.

        Returns validation result and optional mismatch reason.

        Args:
            original_context: Original device context from session creation
            request_context: Context extracted from current request

        Returns:
            Tuple of (is_valid, mismatch_reason)
        """
        # Session binding ID is mandatory match
        request_binding_id = request_context.get("session_binding_id")
        if request_binding_id != original_context.session_binding_id:
            return False, "session_binding_mismatch"

        # Normalized user agent should match (allows for minor updates)
        request_ua = request_context.get("normalized_user_agent")
        if original_context.normalized_user_agent and request_ua:
            if original_context.normalized_user_agent != request_ua:
                # Check if it's a minor version bump (acceptable)
                if not self._is_acceptable_ua_change(
                    original_context.normalized_user_agent,
                    request_ua,
                ):
                    return False, "user_agent_mismatch"

        # Platform should match
        request_platform = request_context.get("platform")
        if original_context.platform and request_platform:
            if original_context.platform != request_platform:
                return False, "platform_mismatch"

        # All checks passed
        return True, None

    def _extract_client_hints(self, headers: dict[str, str]) -> dict[str, str]:
        """
        Extract User-Agent Client Hints if available.

        Modern browsers support structured client hints headers.

        Args:
            headers: Request headers

        Returns:
            Client hints dictionary
        """
        hints = {}

        # Extract common client hints
        hint_headers = [
            "sec-ch-ua",
            "sec-ch-ua-mobile",
            "sec-ch-ua-platform",
            "sec-ch-ua-arch",
            "sec-ch-ua-model",
        ]

        for header in hint_headers:
            value = headers.get(header) or headers.get(header.upper())
            if value:
                hints[header] = value

        return hints

    def _calculate_risk_score(
        self,
        user_agent: str | None,
        ip_address: str | None,
        client_hints: dict[str, str],
    ) -> float:
        """
        Calculate basic risk score for context.

        This is a simple heuristic. Production systems would use more sophisticated
        risk scoring (e.g., IP reputation, device fingerprinting, behavioral analysis).

        Args:
            user_agent: User agent string
            ip_address: Client IP
            client_hints: Client hints data

        Returns:
            Risk score between 0.0 (low risk) and 1.0 (high risk)
        """
        risk_score = 0.0

        # Missing user agent is suspicious
        if not user_agent:
            risk_score += 0.3

        # Bot-like user agents
        if user_agent and any(bot in user_agent.lower() for bot in ["bot", "crawler", "spider"]):
            risk_score += 0.4

        # Lack of modern client hints might indicate older browser or automation
        if not client_hints:
            risk_score += 0.1

        # Clamp to valid range
        return min(risk_score, 1.0)

    def _is_acceptable_ua_change(self, original_ua: str, new_ua: str) -> bool:
        """
        Check if user agent change is acceptable (e.g., minor browser update).

        Args:
            original_ua: Original normalized UA
            new_ua: New normalized UA

        Returns:
            True if change is acceptable
        """
        # Extract browser family
        original_parts = original_ua.split()
        new_parts = new_ua.split()

        if len(original_parts) < 2 or len(new_parts) < 2:
            return False

        # Same browser family
        if original_parts[0] != new_parts[0]:
            return False

        # Allow minor version changes within reasonable range
        try:
            original_major = int(original_parts[1])
            new_major = int(new_parts[1])

            # Allow up to 2 major versions difference (e.g., Chrome 120 -> Chrome 122)
            version_diff = abs(new_major - original_major)
            return version_diff <= 2
        except (ValueError, IndexError):
            return False

    def build_login_environment_fingerprint(
        self,
        *,
        user_agent: str | None,
        ip_address: str | None,
        headers: dict[str, str],
    ) -> dict[str, str | None]:
        """
        Stable browser / network snapshot for magic-link request vs verify binding.

        Excludes ephemeral ``session_binding_id`` values; suitable for JSON persistence.
        """
        headers = headers or {}
        normalized_ua: str | None = None
        platform: str | None = None
        if user_agent:
            parsed = parse(user_agent)
            browser_family = parsed.browser.family
            browser_major = (
                parsed.browser.version_string.split(".")[0]
                if parsed.browser.version_string
                else "0"
            )
            normalized_ua = f"{browser_family} {browser_major}"
            os_family = parsed.os.family
            platform = os_family if os_family else None

        client_hints = self._extract_client_hints(headers)
        ch_platform = client_hints.get("sec-ch-ua-platform") or client_hints.get("Sec-CH-UA-Platform")
        ch_mobile = client_hints.get("sec-ch-ua-mobile") or client_hints.get("Sec-CH-UA-Mobile")

        ip_hash: str | None = None
        if ip_address:
            ip_hash = hashlib.sha256(ip_address.encode()).hexdigest()[:16]

        return {
            "normalized_user_agent": normalized_ua,
            "platform": platform,
            "sec_ch_ua_platform": (ch_platform or "").strip() or None,
            "sec_ch_ua_mobile": (ch_mobile or "").strip() or None,
            "ip_hash": ip_hash,
        }

    def magic_link_fingerprints_match(self, stored: dict, current: dict) -> bool:
        """Return True when ``current`` is consistent with the snapshot taken at link request."""
        if not stored:
            return True

        def _s(key: str) -> str | None:
            raw = stored.get(key)
            if raw is None:
                return None
            text = str(raw).strip()
            return text or None

        def _c(key: str) -> str | None:
            raw = current.get(key)
            if raw is None:
                return None
            text = str(raw).strip()
            return text or None

        su, cu = _s("normalized_user_agent"), _c("normalized_user_agent")
        if su:
            if not cu:
                return False
            if su != cu and not self._is_acceptable_ua_change(su, cu):
                return False

        sp, cp = _s("platform"), _c("platform")
        if sp:
            if not cp or sp != cp:
                return False

        for key in ("sec_ch_ua_platform", "sec_ch_ua_mobile"):
            sv, cv = _s(key), _c(key)
            if sv and sv != (cv or ""):
                return False

        sip, cip = _s("ip_hash"), _c("ip_hash")
        if sip:
            if not cip or sip != cip:
                return False

        return True

    def to_dict(self, context: DeviceContextData) -> dict[str, str]:
        """
        Convert device context to dictionary for storage.

        Args:
            context: Device context data

        Returns:
            Dictionary representation
        """
        return {
            "session_binding_id": context.session_binding_id,
            "normalized_user_agent": context.normalized_user_agent or "",
            "platform": context.platform or "",
            "client_hints": str(context.client_hints),
            "risk_score": str(context.risk_score),
            "metadata": str(context.metadata),
        }
