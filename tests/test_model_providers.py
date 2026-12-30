"""The model backends: commercial API, development CLI, and none at all."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from sanad.agents.llm import AnthropicApi, ClaudeCli, ModelError, NoModel, make_model


class FakeClient:
    def __init__(self, response=None, error=None):
        self.calls, self._response, self._error = [], response, error
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        if self._error:
            raise self._error
        return self._response


def reply(text="ok", stop="end_turn"):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="thinking", thinking=""),
                                                       SimpleNamespace(type="text", text=text)])


def test_api_backend_sends_system_prompt_model_and_fallbacks():
    c = FakeClient(reply('{"facts": []}'))
    assert AnthropicApi(client=c).ask("read only", "page text") == '{"facts": []}'
    call = c.calls[0]
    assert call["model"] == "claude-opus-5-5" and call["system"] == "read only"
    assert call["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in call["betas"]
    assert call["messages"] == [{"role": "user", "content": "page text"}]


def test_a_refusal_is_an_error_not_an_empty_answer():
    with pytest.raises(ModelError, match="declined"):
        AnthropicApi(client=FakeClient(reply("", stop="refusal"))).ask("s", "p")


def test_sdk_errors_become_model_errors():
    with pytest.raises(ModelError, match="RuntimeError"):
        AnthropicApi(client=FakeClient(error=RuntimeError("rate limited"))).ask("s", "p")


def test_no_text_is_an_error():
    with pytest.raises(ModelError, match="no text"):
        AnthropicApi(client=FakeClient(reply("  "))).ask("s", "p")


def test_provider_choice():
    assert isinstance(make_model("claude-code"), ClaudeCli)
    assert isinstance(make_model("anthropic-api"), AnthropicApi)
    assert isinstance(make_model("none"), NoModel)
    with pytest.raises(ModelError, match="unknown model provider"):
        make_model("gpt")


def test_no_model_refuses_clearly():
    with pytest.raises(ModelError, match="SANAD_MODEL_PROVIDER=none"):
        NoModel().ask("s", "p")
