from types import SimpleNamespace

import pytest

from connectors.api_guard import ApiGuard
from connectors.providers import ProviderUnavailable, available_providers, get_provider


def test_gemini_provider_is_discovered():
    assert "gemini" in available_providers()


def test_gemini_provider_needs_key():
    with pytest.raises(ProviderUnavailable):
        get_provider("gemini")


class _StubModels:
    def __init__(self, finish="STOP"):
        self.finish = finish
        self.calls = []

    def generate_content(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(
            text="## Report",
            candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name=self.finish))],
            usage_metadata=SimpleNamespace(prompt_token_count=120, candidates_token_count=30,
                                           thoughts_token_count=10),
        )


@pytest.fixture
def gemini(tmp_path, monkeypatch):
    """A GeminiProvider whose client never leaves the process."""
    pytest.importorskip("google.genai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("API_MIN_SECONDS_BETWEEN_CALLS", "0")
    monkeypatch.setattr(ApiGuard, "USAGE_FILE", tmp_path / "usage.json")
    p = get_provider("gemini", model="gemini-test")
    p.client = SimpleNamespace(models=_StubModels())
    return p


def test_gemini_complete_maps_response(gemini):
    r = gemini.complete(system="sys", user="data", effort="high", max_output_tokens=1000)
    assert (r.text, r.input_tokens, r.output_tokens, r.model) == ("## Report", 120, 40, "gemini-test")
    assert not r.truncated
    cfg = gemini.client.models.calls[0]["config"]
    assert cfg.system_instruction == "sys"
    assert cfg.thinking_config.thinking_budget == 4096
    assert cfg.max_output_tokens == 1000 + 4096   # thinking does not eat the report's budget
    assert ApiGuard().remaining_today() == ApiGuard().max_calls_per_day - 1


def test_gemini_truncation_and_block(gemini):
    gemini.client.models.finish = "MAX_TOKENS"
    assert gemini.complete(system="s", user="u", effort="low", max_output_tokens=10).truncated
    gemini.client.models.finish = "SAFETY"
    with pytest.raises(RuntimeError):
        gemini.complete(system="s", user="u", effort="low", max_output_tokens=10)
