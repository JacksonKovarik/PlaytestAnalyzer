import pytest

from connectors.providers import ProviderUnavailable, available_providers, get_provider


def test_anthropic_provider_is_discovered():
    assert "anthropic" in available_providers()


def test_anthropic_provider_needs_key():
    with pytest.raises(ProviderUnavailable):
        get_provider("anthropic")
