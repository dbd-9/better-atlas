"""Use an AI subscription through its official command-line tool instead of an API key.

Codex (ChatGPT plan), Claude Code (Claude plan), OpenCode (whatever you signed into in OpenCode)
and Antigravity (Google plan) all have a non-interactive "print" mode that uses the login the
tool already holds on this computer. Atlas runs that mode as a plain text-in/text-out model:

* every run happens in an empty throwaway folder;
* the agent's own tools (shell, file edits, file reads, MCP servers, web) are switched off or
  refused, because Atlas prompts contain text from uploaded documents and web pages that could
  try to instruct the agent;
* Atlas never reads or copies the tool's credentials — the official tool talks to its service.

This is for your own use on your own computer. It is off unless Atlas is bound to loopback or
ATLAS_ALLOW_LOCAL_CLI=1 is set, so other devices on a network cannot spend your subscription.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from . import config

RUN_TIMEOUT_SECONDS = 240
DEFAULT_MODEL = "default"

ALL_EFFORTS = ["default", "low", "medium", "high", "xhigh", "max"]

CLI_PROVIDERS: dict[str, dict[str, Any]] = {
    "codex-cli": {
        "label": "Codex · ChatGPT plan",
        "group": "openai", "method": "ChatGPT plan (Codex app)",
        "binary": "codex",
        "models": [DEFAULT_MODEL],
        "efforts": ["default", "low", "medium", "high", "xhigh"],
        "install": "npm install -g @openai/codex",
        "login": "codex login",
        "account": "ChatGPT",
    },
    "claude-cli": {
        "label": "Claude Code · Claude plan",
        "group": "anthropic", "method": "Claude plan (Claude Code)",
        "binary": "claude",
        "models": [DEFAULT_MODEL, "fable", "opus", "sonnet", "haiku"],
        "model_labels": {"fable": "Fable (most capable)", "opus": "Opus", "sonnet": "Sonnet", "haiku": "Haiku (fastest)"},
        "efforts": ALL_EFFORTS,
        "install": "curl -fsSL https://claude.ai/install.sh | bash",
        "login": "claude  (then type /login)",
        "account": "Claude",
    },
    "opencode-cli": {
        "label": "OpenCode · your OpenCode sign-ins",
        "group": "opencode", "method": "Your OpenCode sign-ins (OpenCode app)",
        "binary": "opencode",
        "models": [DEFAULT_MODEL],
        "efforts": ["default"],
        "install": "curl -fsSL https://opencode.ai/install | bash",
        "login": "opencode auth login",
        "account": "OpenCode",
    },
    "antigravity-cli": {
        "label": "Antigravity · Google plan",
        "group": "google", "method": "Google AI plan (Antigravity)",
        "binary": "agy",
        "models": [DEFAULT_MODEL],
        "efforts": ALL_EFFORTS,
        "install": "curl -fsSL https://antigravity.google/cli/install.sh | bash",
        "login": "agy login",
        "account": "Google",
    },
}
MODEL_LIST_TIMEOUT = 20
MODEL_CACHE_SECONDS = 300
_MODEL_CACHE: dict[str, tuple[float, list[dict[str, str]]]] = {}

# Where installers put these tools when the server's PATH does not include them.
_EXTRA_DIRS = ("~/.local/bin", "~/.opencode/bin", "~/.bun/bin", "~/.npm-global/bin", "~/bin",
               "/opt/homebrew/bin", "/usr/local/bin")
# Variables that would switch a tool from the subscription login to pay-as-you-go API billing,
# or confuse a tool launched from inside another agent session.
_STRIP_ENV = {
    "claude-cli": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"),
    "codex-cli": ("OPENAI_API_KEY", "CODEX_API_KEY"),
    "opencode-cli": ("OPENCODE_CONFIG_CONTENT",),
    "antigravity-cli": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
}
# OpenCode: no tools at all, and every permission denied as a second line of defence.
_OPENCODE_LOCKDOWN = json.dumps({
    "tools": {"*": False},
    "permission": {"*": "deny"},
    "share": "disabled",
    "autoupdate": False,
})


class CLIError(Exception):
    pass


def is_cli_provider(provider: str) -> bool:
    return provider in CLI_PROVIDERS


def find_binary(provider: str) -> str | None:
    name = CLI_PROVIDERS[provider]["binary"]
    found = shutil.which(name)
    if found:
        return found
    extra = os.pathsep.join(str(Path(d).expanduser()) for d in _EXTRA_DIRS)
    return shutil.which(name, path=extra)


def status(provider: str) -> dict[str, Any]:
    spec = CLI_PROVIDERS[provider]
    path = find_binary(provider)
    return {
        "installed": bool(path), "path": path or "", "enabled": config.LOCAL_CLI_ENABLED,
        "install": spec["install"], "login": spec["login"], "account": spec["account"],
        "binary": spec["binary"],
    }


def _split(messages: list[dict[str, str]]) -> tuple[str, str]:
    """Return (system instructions, conversation) as plain text."""
    system = "\n\n".join(m["content"] for m in messages if m.get("role") == "system").strip()
    turns = [m for m in messages if m.get("role") != "system"]
    if len(turns) == 1:
        return system, turns[0]["content"]
    names = {"user": "Student", "assistant": "Atlas"}
    lines = [f"{names.get(m.get('role', 'user'), 'Student')}: {m['content']}" for m in turns]
    return system, "Conversation so far:\n\n" + "\n\n".join(lines) + "\n\nReply to the student's last message."


def _with_instructions(system: str, conversation: str) -> str:
    if not system:
        return conversation
    return (
        "Follow these instructions for your reply. You are being used as a plain text assistant: "
        "do not use tools, run commands or edit files.\n\n<instructions>\n" + system + "\n</instructions>\n\n" + conversation
    )


def _effort(effort: str, provider: str) -> str | None:
    if provider == "codex-cli" and effort == "max":
        effort = "xhigh"  # Codex's highest level
    if effort == "default" or effort not in CLI_PROVIDERS[provider]["efforts"]:
        return None
    return effort


def _static_models(provider: str) -> list[dict[str, str]]:
    spec = CLI_PROVIDERS[provider]
    labels = spec.get("model_labels", {})
    return [{"id": m, "label": "Plan default" if m == DEFAULT_MODEL else labels.get(m, m)} for m in spec["models"]]


def _run_quiet(provider: str, argv: list[str]) -> str:
    env = dict(os.environ)
    for name in _STRIP_ENV.get(provider, ()):
        env.pop(name, None)
    env["NO_COLOR"] = "1"
    with tempfile.TemporaryDirectory(prefix="atlas_cli_") as workdir:
        done = subprocess.run(argv, cwd=workdir, env=env, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=MODEL_LIST_TIMEOUT, stdin=subprocess.DEVNULL)
    if done.returncode != 0:
        raise CLIError(f"{argv[0]} could not list models")
    return done.stdout


_SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$")


def list_models(provider: str) -> list[dict[str, str]]:
    """Models the installed tool offers, newest catalogue first; falls back to the built-in list.

    Each entry is {"id", "label"} plus "group" when the tool spans several providers (OpenCode).
    """
    models = _static_models(provider)
    binary = find_binary(provider)
    if not binary or provider == "claude-cli":  # Claude Code takes aliases that always track the latest models
        return models
    cached = _MODEL_CACHE.get(provider)
    if cached and time.monotonic() - cached[0] < MODEL_CACHE_SECONDS:
        return cached[1]
    found: list[dict[str, str]] = []
    try:
        if provider == "codex-cli":
            catalogue = json.loads(_run_quiet(provider, [binary, "debug", "models"]))
            for item in catalogue.get("models", []):
                if item.get("visibility") == "list" and item.get("slug"):
                    found.append({"id": str(item["slug"]), "label": str(item.get("display_name") or item["slug"])})
        elif provider == "opencode-cli":
            for line in _run_quiet(provider, [binary, "models"]).splitlines():
                slug = line.strip()
                if "/" in slug and _SLUG.match(slug):
                    group, name = slug.split("/", 1)
                    found.append({"id": slug, "label": name, "group": group})
        elif provider == "antigravity-cli":
            for line in _run_quiet(provider, [binary, "models"]).splitlines():
                parts = line.strip().split()
                if parts and _SLUG.match(parts[0]) and any(ch.isdigit() for ch in parts[0]):
                    found.append({"id": parts[0], "label": parts[0]})
    except (CLIError, OSError, ValueError, subprocess.TimeoutExpired):
        found = []
    seen = {m["id"] for m in models}
    models += [m for m in found if not (m["id"] in seen or seen.add(m["id"]))]
    _MODEL_CACHE[provider] = (time.monotonic(), models)
    return models


def _command(provider: str, binary: str, model: str, effort: str, system: str, conversation: str,
             workdir: str) -> tuple[list[str], str | None, dict[str, str]]:
    """Build (argv, stdin text, extra env) for one non-interactive run with tools disabled."""
    level = _effort(effort, provider)
    use_model = model and model != DEFAULT_MODEL
    if provider == "claude-cli":
        argv = [binary, "-p", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
                "--output-format", "json", "--disable-slash-commands"]
        if system:
            argv += ["--system-prompt", system]
        if use_model:
            argv += ["--model", model]
        if level:
            argv += ["--effort", level]
        return argv, conversation, {}
    if provider == "codex-cli":
        argv = [binary, "exec", "--ignore-user-config", "--sandbox", "read-only", "--skip-git-repo-check",
                "--ephemeral", "--color", "never", "-C", workdir, "-o", str(Path(workdir) / ".atlas-reply.txt")]
        if use_model:
            argv += ["-m", model]
        if level:
            argv += ["-c", f'model_reasoning_effort="{level}"']
        argv.append("-")
        return argv, _with_instructions(system, conversation), {}
    if provider == "opencode-cli":
        argv = [binary, "run", "--standalone", "--format", "json"]
        if use_model:
            argv += ["-m", model]
        argv.append(_with_instructions(system, conversation))
        return argv, None, {"OPENCODE_CONFIG_CONTENT": _OPENCODE_LOCKDOWN}
    if provider == "antigravity-cli":
        # Headless Antigravity refuses actions that need approval; plan mode and the sandbox add
        # further limits. It has no switch that removes every tool, so the empty folder matters.
        argv = [binary, "-p", _with_instructions(system, conversation), "--output-format", "json",
                "--mode", "plan", "--sandbox", "--disable-slash-commands"]
        if use_model:
            argv += ["--model", model]
        if level:
            argv += ["--effort", level]
        return argv, None, {}
    raise CLIError("Unknown command-line provider.")


def _parse(provider: str, stdout: str, workdir: str) -> str:
    if provider == "claude-cli":
        data = json.loads(stdout)
        if data.get("is_error"):
            raise CLIError(str(data.get("result") or data.get("subtype") or "Claude Code reported an error."))
        return str(data.get("result") or "").strip()
    if provider == "codex-cli":
        reply = Path(workdir) / ".atlas-reply.txt"
        return reply.read_text(encoding="utf-8").strip() if reply.exists() else ""
    if provider == "opencode-cli":
        parts: list[str] = []
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            part = event.get("part") or {}
            if event.get("type") == "error" or part.get("type") == "error":
                raise CLIError(str(event.get("error") or part.get("error") or "OpenCode reported an error.")[:300])
            if part.get("type") == "text" and part.get("text"):
                parts.append(part["text"])
        return "\n".join(parts).strip()
    if provider == "antigravity-cli":
        data = json.loads(stdout)
        if data.get("status") not in (None, "SUCCESS"):
            raise CLIError(str(data.get("error") or f"Antigravity finished with status {data.get('status')}."))
        return str(data.get("response") or "").strip()
    raise CLIError("Unknown command-line provider.")


_AUTH_HINTS = ("login", "log in", "sign in", "signin", "unauthorized", "unauthenticated", "authentication", "not authenticated", "401")


def _short(text: str) -> str:
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    tail = lines[-1] if lines else ""
    # Never echo anything that looks like a token.
    return re.sub(r"[A-Za-z0-9_\-]{32,}", "…", tail)[:240]


def complete(provider: str, model: str, effort: str, messages: list[dict[str, str]],
             timeout: float = RUN_TIMEOUT_SECONDS) -> str:
    if not config.LOCAL_CLI_ENABLED:
        raise CLIError("Subscription tools are switched off because Atlas is reachable from other devices. "
                       "Set ATLAS_ALLOW_LOCAL_CLI=1 if every device on this network is yours.")
    spec = CLI_PROVIDERS[provider]
    binary = find_binary(provider)
    if not binary:
        raise CLIError(f"{spec['binary']} is not installed. Install it with: {spec['install']} — then sign in with: {spec['login']}")
    system, conversation = _split(messages)
    env = dict(os.environ)
    for name in _STRIP_ENV.get(provider, ()):
        env.pop(name, None)
    env["NO_COLOR"] = "1"
    with tempfile.TemporaryDirectory(prefix="atlas_cli_") as workdir:
        argv, stdin_text, extra_env = _command(provider, binary, model, effort, system, conversation, workdir)
        env.update(extra_env)
        try:
            proc = subprocess.Popen(
                argv, cwd=workdir, env=env, text=True, encoding="utf-8", errors="replace",
                stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=os.name != "nt",
            )
        except OSError as exc:
            raise CLIError(f"Could not start {spec['binary']} ({type(exc).__name__}).") from exc
        try:
            stdout, stderr = proc.communicate(input=stdin_text, timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                proc.kill()
            proc.communicate()
            raise CLIError(f"{spec['binary']} did not answer within {int(timeout)} seconds.") from None
        combined = f"{stdout}\n{stderr}".lower()
        if proc.returncode != 0:
            if any(hint in combined for hint in _AUTH_HINTS):
                raise CLIError(f"{spec['binary']} is not signed in to your {spec['account']} account. "
                               f"Run this in a terminal, then try again: {spec['login']}")
            detail = _short(stderr) or _short(stdout)
            raise CLIError(f"{spec['binary']} exited with code {proc.returncode}." + (f" {detail}" if detail else ""))
        try:
            reply = _parse(provider, stdout, workdir)
        except (ValueError, TypeError, AttributeError) as exc:
            raise CLIError(f"Could not read the reply from {spec['binary']}.") from exc
    if not reply:
        raise CLIError(f"{spec['binary']} returned an empty reply.")
    return reply
