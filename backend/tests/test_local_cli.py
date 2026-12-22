from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from app import ai, config, local_cli
from app.db import get_db
from tests.test_setup import fresh  # noqa: F401  (isolated database and AI runtime fixture)

MESSAGES = [
    {"role": "system", "content": "You are Atlas."},
    {"role": "user", "content": "What is a Gantt chart?"},
]

# A stand-in for each CLI: records argv, stdin and selected env vars, then answers in that tool's format.
FAKE = r'''
import json, os, sys
from pathlib import Path
record = {"argv": sys.argv[1:], "cwd": os.getcwd(), "stdin": "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read(),
          "env": {k: os.environ.get(k) for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENCODE_CONFIG_CONTENT", "CLAUDECODE")}}
Path(os.environ["FAKE_RECORD"]).write_text(json.dumps(record))
kind, mode = os.environ["FAKE_KIND"], os.environ.get("FAKE_MODE", "ok")
if mode == "auth":
    print("Error: not logged in. Please run login.", file=sys.stderr); sys.exit(1)
if mode == "crash":
    print("boom " + "x" * 40, file=sys.stderr); sys.exit(3)
if kind == "claude":
    print(json.dumps({"type": "result", "is_error": False, "result": "A Gantt chart shows tasks over time."}))
elif kind == "codex":
    out = sys.argv[sys.argv.index("-o") + 1]
    Path(out).write_text("A Gantt chart shows tasks over time.\n")
elif kind == "opencode":
    print(json.dumps({"type": "step_start", "part": {"type": "step-start"}}))
    print(json.dumps({"type": "text", "part": {"type": "text", "text": "A Gantt chart shows tasks over time."}}))
elif kind == "agy":
    print(json.dumps({"status": "SUCCESS", "response": "A Gantt chart shows tasks over time."}))
'''

KINDS = {"claude-cli": "claude", "codex-cli": "codex", "opencode-cli": "opencode", "antigravity-cli": "agy"}


@pytest.fixture
def fake_cli(tmp_path, monkeypatch):
    script = tmp_path / "fake_cli.py"
    script.write_text(FAKE)
    launcher = tmp_path / "fake-cli"
    launcher.write_text(f"#!/bin/sh\nexec {sys.executable} {script} \"$@\"\n")
    launcher.chmod(0o755)
    record = tmp_path / "record.json"
    monkeypatch.setenv("FAKE_RECORD", str(record))
    monkeypatch.setattr(local_cli, "find_binary", lambda provider: str(launcher))
    monkeypatch.setattr(config, "LOCAL_CLI_ENABLED", True)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-should-not-be-passed")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-be-passed")

    def run(provider, **kwargs):
        monkeypatch.setenv("FAKE_KIND", KINDS[provider])
        reply = local_cli.complete(provider, kwargs.get("model", "default"), kwargs.get("effort", "default"), MESSAGES)
        return reply, json.loads(record.read_text())
    return run


@pytest.mark.parametrize("provider", list(KINDS))
def test_each_cli_answers_with_tools_disabled(fake_cli, provider):
    reply, rec = fake_cli(provider)
    assert reply == "A Gantt chart shows tasks over time."
    argv = rec["argv"]
    assert Path(rec["cwd"]).name.startswith("atlas_cli_")  # empty throwaway folder
    if provider == "claude-cli":
        assert argv[argv.index("--tools") + 1] == "" and "--strict-mcp-config" in argv
        assert argv[argv.index("--system-prompt") + 1] == "You are Atlas."
        assert rec["stdin"] == "What is a Gantt chart?"
        assert rec["env"]["ANTHROPIC_API_KEY"] is None  # must use the subscription, not API billing
    if provider == "codex-cli":
        assert "--ignore-user-config" in argv and argv[argv.index("--sandbox") + 1] == "read-only"
        assert "You are Atlas." in rec["stdin"] and rec["env"]["OPENAI_API_KEY"] is None
    if provider == "opencode-cli":
        assert "--standalone" in argv  # a private server that honours the lockdown config
        lockdown = json.loads(rec["env"]["OPENCODE_CONFIG_CONTENT"])
        assert lockdown["tools"] == {"*": False} and lockdown["permission"] == {"*": "deny"}
    if provider == "antigravity-cli":
        assert argv[argv.index("--mode") + 1] == "plan" and "--sandbox" in argv


def test_model_and_effort_flags(fake_cli):
    _, rec = fake_cli("claude-cli", model="opus", effort="max")
    assert rec["argv"][rec["argv"].index("--model") + 1] == "opus"
    assert rec["argv"][rec["argv"].index("--effort") + 1] == "max"
    _, rec = fake_cli("codex-cli", effort="max")
    assert 'model_reasoning_effort="xhigh"' in rec["argv"] and "-m" not in rec["argv"]


def test_history_is_flattened_into_one_prompt(fake_cli, monkeypatch):
    monkeypatch.setenv("FAKE_KIND", "claude")
    history = MESSAGES + [{"role": "assistant", "content": "Tasks over time."}, {"role": "user", "content": "And a milestone?"}]
    local_cli.complete("claude-cli", "default", "default", history)
    rec = json.loads(Path(__import__("os").environ["FAKE_RECORD"]).read_text())
    assert "Atlas: Tasks over time." in rec["stdin"] and rec["stdin"].rstrip().endswith("Reply to the student's last message.")


def test_errors_are_short_and_helpful(fake_cli, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "auth")
    with pytest.raises(local_cli.CLIError, match="codex login"):
        fake_cli("codex-cli")
    monkeypatch.setenv("FAKE_MODE", "crash")
    with pytest.raises(local_cli.CLIError, match="exited with code 3") as err:
        fake_cli("claude-cli")
    assert "x" * 40 not in str(err.value)  # long token-like strings are never echoed


def test_missing_or_disabled_cli(monkeypatch):
    monkeypatch.setattr(config, "LOCAL_CLI_ENABLED", True)
    monkeypatch.setattr(local_cli, "find_binary", lambda provider: None)
    with pytest.raises(local_cli.CLIError, match="agy login"):
        local_cli.complete("antigravity-cli", "default", "default", MESSAGES)
    monkeypatch.setattr(config, "LOCAL_CLI_ENABLED", False)
    with pytest.raises(local_cli.CLIError, match="ATLAS_ALLOW_LOCAL_CLI"):
        local_cli.complete("claude-cli", "default", "default", MESSAGES)


def test_selecting_a_subscription_provider_needs_no_key(fresh, monkeypatch):
    with get_db() as conn:
        ai.save_config(conn, {"mode": "online", "provider": "openai", "model": "gpt-6-luna", "api_key": "fake-key-for-tests"})
        ai.reload_runtime(conn)
    assert ai.runtime_config()["api_key"] == "fake-key-for-tests"
    res = fresh.put("/api/settings/ai", json={"mode": "online", "provider": "codex-cli", "model": "default", "base_url": ""})
    assert res.status_code == 200, res.text
    info = res.json()["ai"]
    assert info["provider"] == "codex-cli" and info["has_key"] is False and info["base_url"] == ""
    entry = next(p for p in info["providers"] if p["id"] == "codex-cli")
    assert entry["cli"] is True and entry["cli_status"]["login"] == "codex login"

    monkeypatch.setattr(config, "LOCAL_CLI_ENABLED", True)
    monkeypatch.setattr(local_cli, "find_binary", lambda provider: "/usr/bin/true")
    monkeypatch.setattr(local_cli, "complete", lambda provider, model, effort, messages: "OK")
    assert ai.ai_configured()
    result = fresh.post("/api/settings/ai/test").json()
    assert result["ok"] and result["model_label"].startswith("Codex")


def test_model_lists_and_groups(fresh, monkeypatch):
    info = fresh.get("/api/health").json()["ai"]
    groups = {g["id"] for g in info["groups"]}
    assert all(p["group"] in groups and p["method"] for p in info["providers"])
    claude = fresh.get("/api/settings/ai/models", params={"provider": "claude-cli"}).json()["models"]
    assert [m["id"] for m in claude] == ["default", "fable", "opus", "sonnet", "haiku"]
    assert fresh.get("/api/settings/ai/models", params={"provider": "nope"}).status_code == 404

    # Live catalogues: Codex JSON and OpenCode provider/model lines; failures fall back to the built-in list.
    monkeypatch.setattr(local_cli, "find_binary", lambda provider: "/bin/fake")
    local_cli._MODEL_CACHE.clear()
    monkeypatch.setattr(local_cli, "_run_quiet", lambda provider, argv: json.dumps({"models": [
        {"slug": "gpt-x", "display_name": "GPT-X", "visibility": "list"},
        {"slug": "hidden", "display_name": "Hidden", "visibility": "hide"},
    ]}) if provider == "codex-cli" else "google/gemini-x\nopencode/free-model\nnot a model line\n")
    codex = local_cli.list_models("codex-cli")
    assert [m["id"] for m in codex] == ["default", "gpt-x"] and codex[1]["label"] == "GPT-X"
    oc = local_cli.list_models("opencode-cli")
    assert {"id": "google/gemini-x", "label": "gemini-x", "group": "google"} in oc and len(oc) == 3

    def broken(provider, argv):
        raise local_cli.CLIError("no")
    local_cli._MODEL_CACHE.clear()
    monkeypatch.setattr(local_cli, "_run_quiet", broken)
    assert [m["id"] for m in local_cli.list_models("codex-cli")] == ["default"]


def test_effort_levels_follow_the_connection(fresh):
    ok = fresh.put("/api/settings/ai", json={"mode": "online", "provider": "claude-cli", "model": "opus", "effort": "xhigh", "base_url": ""})
    assert ok.status_code == 200 and ok.json()["ai"]["effort"] == "xhigh"
    bad = fresh.put("/api/settings/ai", json={"mode": "online", "provider": "codex-cli", "model": "default", "effort": "max", "base_url": ""})
    assert bad.status_code == 400
    api = fresh.put("/api/settings/ai", json={"mode": "online", "provider": "deepseek", "model": "deepseek-flash", "effort": "medium"})
    assert api.status_code == 400  # API presets keep their own levels
