"""The model client. The agent layer talks to a model through exactly this seam,
so a test can drive a whole agent without a network call."""

import json

import pytest

from sanad.agents.llm import ClaudeCli, FakeModel, ModelError


def runner_returning(payload, rc=0, err=""):
    calls = []

    def run(argv, stdin, timeout):
        calls.append({"argv": argv, "stdin": stdin, "timeout": timeout})
        return rc, payload, err

    run.calls = calls
    return run


def test_returns_the_result_field_of_the_cli_reply():
    run = runner_returning(json.dumps({"result": "19.6", "is_error": False}))
    assert ClaudeCli(runner=run).ask("be terse", "gross debt?") == "19.6"


def test_sends_the_prompt_on_stdin_rather_than_the_command_line():
    run = runner_returning(json.dumps({"result": "ok"}))
    ClaudeCli(runner=run).ask("sys", "a prompt with \"quotes\" and $dollars")
    assert run.calls[0]["stdin"] == 'a prompt with "quotes" and $dollars'


def test_passes_the_system_prompt_and_forbids_tool_use():
    run = runner_returning(json.dumps({"result": "ok"}))
    ClaudeCli(runner=run, model="claude-haiku-5-5").ask("you read filings", "go")
    argv = run.calls[0]["argv"]
    assert "--system-prompt" in argv
    assert "you read filings" in argv
    assert "claude-haiku-5-5" in argv
    assert "--allowed-tools" in argv


def test_raises_when_the_cli_exits_non_zero():
    run = runner_returning("", rc=1, err="not logged in")
    with pytest.raises(ModelError, match="not logged in"):
        ClaudeCli(runner=run).ask("s", "p")


def test_raises_when_the_cli_prints_something_that_is_not_json():
    run = runner_returning("Welcome to Claude Code!")
    with pytest.raises(ModelError, match="not JSON"):
        ClaudeCli(runner=run).ask("s", "p")


def test_raises_when_the_cli_reports_its_own_error():
    run = runner_returning(json.dumps({"result": "rate limited", "is_error": True}))
    with pytest.raises(ModelError, match="rate limited"):
        ClaudeCli(runner=run).ask("s", "p")


def test_fake_model_replays_scripted_replies_in_order():
    m = FakeModel(["first", "second"])
    assert m.ask("s", "p") == "first"
    assert m.ask("s", "p") == "second"


def test_fake_model_records_what_it_was_asked():
    m = FakeModel(["x"])
    m.ask("system text", "prompt text")
    assert m.asked[0] == ("system text", "prompt text")


def test_fake_model_raises_when_asked_more_often_than_scripted():
    m = FakeModel(["only one"])
    m.ask("s", "p")
    with pytest.raises(AssertionError):
        m.ask("s", "p")


def test_launches_the_resolved_binary_path_not_the_bare_name():
    """On Windows the installed entry point is claude.CMD, which CreateProcess
    will not find from the bare name."""
    run = runner_returning(json.dumps({"result": "ok"}))
    cli = ClaudeCli(runner=run, which=lambda n: r"C:\npm\claude.CMD")
    cli.ask("s", "p")
    assert run.calls[0]["argv"][0] == r"C:\npm\claude.CMD"


def test_raises_a_clear_error_when_no_claude_binary_is_installed():
    run = runner_returning(json.dumps({"result": "ok"}))
    cli = ClaudeCli(runner=run, which=lambda n: None)
    with pytest.raises(ModelError, match="not on PATH"):
        cli.ask("s", "p")
