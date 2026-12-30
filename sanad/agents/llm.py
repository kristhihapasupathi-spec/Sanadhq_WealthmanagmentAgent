"""The one seam between SANAD and a language model.

Two backends, chosen by `SANAD_MODEL_PROVIDER` (see `sanad.config`):

- ``claude-code`` (the default for development): headless Claude Code on the
  operator's own subscription. Fine for building and the demo, not for a paid service.
- ``anthropic-api``: Anthropic's API through the official SDK, under the commercial
  terms a paid deployment needs (LEGAL.md › The AI provider). Needs the `anthropic`
  package and a credential the SDK can find; nothing here reads or stores a key.
- ``none``: no model at all. Every read is refused with a clear message, and the
  rest of SANAD (calculations, rules, the app) works unchanged.

Everything the agent layer asks of a model goes through `Model.ask`, so tests drive
whole agents with `FakeModel` and no network.

Note what the model is *not* allowed to do here: tools are switched off. The model
reads text and returns text. Every number it reports is checked against the filing
by the evidence store, and all arithmetic happens in `fin.calc`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Callable, List, Optional, Protocol, Sequence, Tuple


class ModelError(Exception):
    """The model could not be reached, or did not answer usefully."""


class Model(Protocol):
    def ask(self, system: str, prompt: str) -> str: ...


def _subprocess_runner(argv: Sequence[str], stdin: str, timeout: int):
    p = subprocess.run(
        list(argv),
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return p.returncode, p.stdout, p.stderr


class ClaudeCli:
    """Headless Claude Code as the model backend.

    `runner` exists so tests can observe the command without executing it.
    """

    def __init__(
        self,
        model: str = "claude-opus-5-5",
        runner: Callable[[Sequence[str], str, int], Tuple[int, str, str]] = _subprocess_runner,
        timeout: int = 300,
        binary: str = "claude",
        which: Callable[[str], Optional[str]] = shutil.which,
    ) -> None:
        self.model = model
        self.timeout = timeout
        self.binary = binary
        self._run = runner
        self._which = which

    def _resolve(self) -> str:
        found = self._which(self.binary)
        if not found:
            raise ModelError(
                f"{self.binary!r} is not on PATH. Install Claude Code "
                f"(npm i -g @anthropic-ai/claude-code) or pass binary=<full path>."
            )
        return found

    def _argv(self, system: str) -> List[str]:
        return [
            self._resolve(),
            "-p",
            "--output-format", "json",
            "--model", self.model,
            "--system-prompt", system,
            "--allowed-tools", "",
            "--max-turns", "1",
        ]

    def ask(self, system: str, prompt: str) -> str:
        try:
            rc, out, err = self._run(self._argv(system), prompt, self.timeout)
        except subprocess.TimeoutExpired as e:
            raise ModelError(f"model timed out after {self.timeout}s") from e
        except FileNotFoundError as e:
            raise ModelError(
                f"{self.binary!r} is not on PATH; install Claude Code or pass binary="
            ) from e
        if rc != 0:
            raise ModelError(f"model exited {rc}: {(err or out).strip()[:500]}")
        try:
            payload = json.loads(out)
        except json.JSONDecodeError as e:
            raise ModelError(f"model output was not JSON: {out.strip()[:300]!r}") from e
        text = payload.get("result", "")
        if payload.get("is_error"):
            raise ModelError(f"model reported an error: {str(text).strip()[:500]}")
        return text


class AnthropicApi:
    """Anthropic's Messages API through the official SDK. `client` is injectable for tests."""

    def __init__(self, model: str = "claude-opus-5-5", client=None, max_tokens: int = 8000,
                 effort: str = "high") -> None:
        self.model, self.max_tokens, self.effort = model, max_tokens, effort
        self._client = client

    def _get_client(self):
        if self._client is None:
            try:
                import anthropic
            except ImportError as e:
                raise ModelError("the anthropic package is not installed: pip install anthropic") from e
            self._client = anthropic.Anthropic()
        return self._client

    def ask(self, system: str, prompt: str) -> str:
        try:
            response = self._get_client().beta.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                # Extraction is checked against the page afterwards, so depth matters more than speed.
                output_config={"effort": self.effort},
                # A policy decline is retried on a fallback model inside the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                messages=[{"role": "user", "content": prompt}],
            )
        except ModelError:
            raise
        except Exception as e:  # the SDK's own errors: auth, rate limit, network
            raise ModelError(f"model call failed: {type(e).__name__}: {str(e)[:300]}") from e
        if response.stop_reason == "refusal":
            raise ModelError("the model declined this request; nothing was read")
        text = "".join(getattr(b, "text", "") for b in response.content if getattr(b, "type", "") == "text")
        if not text.strip():
            raise ModelError(f"the model returned no text (stop reason {response.stop_reason})")
        return text


class NoModel:
    """No model: SANAD's reading step is switched off, and says so."""

    def ask(self, system: str, prompt: str) -> str:
        raise ModelError("no model is configured (SANAD_MODEL_PROVIDER=none): filings cannot be read, "
                         "but everything already read still works")


def make_model(provider: Optional[str] = None, model: Optional[str] = None, timeout: int = 300):
    """The configured backend. Unknown names are refused rather than defaulted."""
    from sanad import config
    provider = (provider or config.MODEL_PROVIDER).strip().lower()
    model = model or config.MODEL
    if provider == "claude-code":
        return ClaudeCli(model=model, timeout=timeout)
    if provider == "anthropic-api":
        return AnthropicApi(model=model)
    if provider == "none":
        return NoModel()
    raise ModelError(f"unknown model provider {provider!r}: use claude-code, anthropic-api or none")


class FakeModel:
    """Scripted replies, for tests. Runs out loudly rather than improvising."""

    def __init__(self, replies: Sequence[str]) -> None:
        self._replies = list(replies)
        self.asked: List[Tuple[str, str]] = []

    def ask(self, system: str, prompt: str) -> str:
        self.asked.append((system, prompt))
        assert self._replies, (
            f"FakeModel was asked {len(self.asked)} question(s) but only "
            f"{len(self.asked) - 1} reply/replies were scripted"
        )
        return self._replies.pop(0)
