"""Trusted hosts must include the API's own public hostname, not only CORS origins."""

from api.bootstrap.app_factory import _trusted_hosts_for_middleware


def test_render_hostname_is_trusted_even_when_cors_is_admin_only(monkeypatch) -> None:
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "tomato-ai-platform-31o2.onrender.com")
    hosts = _trusted_hosts_for_middleware(
        ["tomato-ai-platform-2.onrender.com"],
        allow_docker_desktop_scrape_host=False,
    )
    assert "tomato-ai-platform-2.onrender.com" in hosts
    assert "tomato-ai-platform-31o2.onrender.com" in hosts
