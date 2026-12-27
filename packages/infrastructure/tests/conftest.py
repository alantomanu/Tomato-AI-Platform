"""
Pytest configuration and fixtures for infrastructure tests.
"""

import pytest

from infrastructure.config.settings import InfrastructureSettings


@pytest.fixture
def test_settings() -> InfrastructureSettings:
    """Provide test settings."""
    return InfrastructureSettings.load()


@pytest.fixture
def mock_openai_response() -> dict:
    """Mock OpenAI API response."""
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1234567890,
        "model": "gpt-4o",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "This is a test response."},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }


@pytest.fixture
def sample_domain_event() -> dict:
    """Sample domain event for testing."""
    return {
        "eventId": "evt-12345",
        "eventType": "invitation.created",
        "aggregateId": "inv-123",
        "timestamp": "2024-01-01T00:00:00Z",
        "payload": {"invitationId": "inv-123", "tenantId": "tenant-456"},
    }
