import pytest

from connectors.api_guard import ApiGuard, ApiLimitError
from connectors.providers import ProviderUnavailable, available_providers, default_provider_name, get_provider


def test_fake_and_openai_registered():
    assert {"fake", "openai"} <= set(available_providers())


def test_default_provider_is_fake_without_keys():
    assert default_provider_name() == "fake"


def test_default_provider_prefers_configured_real_provider(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert default_provider_name() != "fake"


def test_real_provider_without_key_fails_clearly():
    with pytest.raises(ProviderUnavailable):
        get_provider("openai")


def test_fake_provider_is_deterministic():
    p = get_provider("fake")
    a = p.complete(system="s", user="u" * 400, effort="low", max_output_tokens=10)
    b = p.complete(system="s", user="u" * 400, effort="low", max_output_tokens=10)
    assert a.text == b.text and a.input_tokens == b.input_tokens == 100
    assert a.tokens_are_estimates


def test_api_guard_caps_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(ApiGuard, "USAGE_FILE", tmp_path / "usage.json")
    monkeypatch.setenv("API_MAX_CALLS_PER_DAY", "1")
    monkeypatch.setenv("API_MIN_SECONDS_BETWEEN_CALLS", "0")
    guard = ApiGuard()
    guard.check_and_record(10)
    with pytest.raises(ApiLimitError):
        guard.check_and_record(10)
    with pytest.raises(ApiLimitError):
        ApiGuard().check_and_record(10_000_000)
