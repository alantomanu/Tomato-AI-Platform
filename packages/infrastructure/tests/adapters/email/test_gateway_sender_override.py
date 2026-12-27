"""Tests for runtime sender override on EmailGatewayImpl."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from infrastructure.adapters.email.gateway import EmailGatewayImpl


@pytest.mark.asyncio
async def test_send_email_uses_runtime_from_over_db_config() -> None:
    template = SimpleNamespace(
        subject="Hello {{ name }}",
        body_html="<p>{{ name }}</p>",
        body_text="Hi {{ name }}",
        version=1,
    )
    config = SimpleNamespace(
        from_email="noreply@platform.example.com",
        from_name="DB Name",
        reply_to=None,
        bcc_list=None,
        cc_list=None,
    )

    template_repo = MagicMock()
    template_repo.get_by_key = AsyncMock(return_value=template)

    config_repo = MagicMock()
    config_repo.get_by_client_id = AsyncMock(return_value=config)

    provider = MagicMock()
    provider.send = AsyncMock(return_value={"success": True, "message_id": "x"})

    gateway = EmailGatewayImpl(
        template_repository=template_repo,
        config_repository=config_repo,
        provider_adapter=provider,
        runtime_from_email="verified@thapovan-inc.com",
        runtime_from_name="Env Name",
    )

    await gateway.send_email(
        recipient="user@example.com",
        template_key="auth.magic_link",
        payload={"variables": {"name": "Test"}},
    )

    sent = provider.send.await_args.args[0]
    assert sent["from_email"] == "verified@thapovan-inc.com"
    assert sent["from_name"] == "Env Name"
