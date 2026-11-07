"""The one seam between SANAD and a language model.

The model is reached through the Claude Code CLI in headless mode, which runs on
the operator's existing subscription rather than a metered API key. Everything the
agent layer asks of a model goes through `Model.ask`, so tests drive whole agents
with `FakeModel` and no network.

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
