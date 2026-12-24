"""Provider presets and the small, declarative HTTP adapter used by all Atlas AI features."""
from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlsplit

from .config import OPENCODE_API_BASE_URL, OPENCODE_BASE_URL, OPENCODE_GO_BASE_URL, OPENCODE_MODEL
from .local_cli import CLI_PROVIDERS

API_EFFORTS = ["default", "low", "high", "max"]
# Companies shown in the first dropdown, in order; each preset says how it connects ("method").
GROUPS = [
    {"id": "openai", "label": "OpenAI"},
    {"id": "anthropic", "label": "Anthropic (Claude)"},
    {"id": "google", "label": "Google"},
    {"id": "opencode", "label": "OpenCode"},
    {"id": "deepseek", "label": "DeepSeek"},
    {"id": "zai", "label": "Z.ai (GLM)"},
    {"id": "ollama", "label": "Ollama (on this computer)"},
    {"id": "custom", "label": "Custom API"},
]
# Subscription tools come first in each group: they need no API key, only the official CLI signed in here.
PRESETS = {
    **{
        pid: {"label": spec["label"], "group": spec["group"], "method": spec["method"], "url": "", "protocol": "cli",
              "models": list(spec["models"]), "efforts": list(spec["efforts"]), "key_optional": True, "cli": True}
        for pid, spec in CLI_PROVIDERS.items()
    },
    "opencode": {
        "label": "OpenCode", "group": "opencode", "method": "OpenCode Go or API balance key",
        "url": OPENCODE_BASE_URL, "protocol": "auto", "efforts": API_EFFORTS,
        "models": list(dict.fromkeys([OPENCODE_MODEL, "deepseek-v4.1-flash", "deepseek-v4.1-flash-fast",
                                      "glm-5.3", "gpt-5.3-codex", "gpt-6.2-sol"])),
    },
    "openai": {
        "label": "OpenAI API", "group": "openai", "method": "API key (pay as you go)",
        "url": "https://api.openai.com/v1", "protocol": "responses", "efforts": API_EFFORTS,
        "models": ["gpt-6-luna", "gpt-6.2-sol", "gpt-5.3-codex"],
    },
    "deepseek": {
        "label": "DeepSeek", "group": "deepseek", "method": "API key",
        "url": "https://api.deepseek.com", "protocol": "chat", "efforts": API_EFFORTS,
        "models": ["deepseek-flash", "deepseek-v4-pro"],
    },
    "zai": {
        "label": "Z.ai / GLM", "group": "zai", "method": "API key",
        "url": "https://api.z.ai/api/paas/v4", "protocol": "chat", "efforts": API_EFFORTS,
        "models": ["glm-5.4", "glm-5.3"],
    },
    "gemini": {
        "label": "Google Gemini API", "group": "google", "method": "Gemini API key",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "protocol": "chat", "efforts": API_EFFORTS, "models": ["gemini-helium"],
    },
    "ollama": {
        "label": "Ollama (local)", "group": "ollama", "method": "Local server (no key)",
        "url": "http://localhost:11434/v1", "protocol": "chat", "efforts": API_EFFORTS,
        "models": ["qwen3:8b", "gpt-oss:20b"], "key_optional": True,
    },
    "custom": {
        "label": "Custom API", "group": "custom", "method": "Any compatible API",
        "url": "", "protocol": "chat", "efforts": API_EFFORTS, "models": [], "key_optional": True,
    },
}
OPENCODE_ENDPOINTS = {OPENCODE_API_BASE_URL, OPENCODE_GO_BASE_URL}
JSON_EXAMPLE = {
    "body": {"model": "$model", "messages": "$messages", "max_tokens": "$max_tokens", "temperature": "$temperature"},
    "response_path": "choices.0.message.content",
    "key_header": "Authorization", "key_prefix": "Bearer ",
}


def validate_endpoint(url: str) -> None:
    try:
        parsed = urlsplit(url)
        valid = parsed.scheme in {"http", "https"} and parsed.hostname and parsed.port != 0
    except ValueError:
        valid = False
    if not valid or len(url) > 500 or re.search(r"[\s\\?#@]", url):
        raise ValueError("Use an HTTP or HTTPS URL without credentials, query parameters or fragments.")


def validate_template(template: Any) -> None:
    if not isinstance(template, dict) or not isinstance(template.get("body"), dict):
        raise ValueError("Custom JSON needs a body object and a response_path.")
    if template.keys() - JSON_EXAMPLE.keys():
        raise ValueError("Use only body, response_path, key_header and key_prefix in the template.")
    if not re.fullmatch(r"[\w-]+(?:\.[\w-]+)*", str(template.get("response_path") or "")) or not isinstance(template.get("response_path"), str):
        raise ValueError("Enter a response path such as choices.0.message.content.")
    if template.get("key_header", "Authorization") not in ("Authorization", "X-API-Key", "api-key", "x-goog-api-key"):
        raise ValueError("Choose Authorization, X-API-Key, api-key or x-goog-api-key as the key header.")
    if template.get("key_prefix", "Bearer ") not in ("Bearer ", "Token ", ""):
        raise ValueError("Use Bearer or Token with a trailing space, or an empty prefix.")
    body = json.dumps(template["body"], allow_nan=False)
    if len(body) > 16000 or not re.search(r'"\$(messages|prompt)"', body):
        raise ValueError("Keep the body under 16 KB and include $messages or $prompt as a value.")
    if re.search(r'"(?:[^"]*(?:api[_-]?key|authorization|secret|password|access[_-]?token)|key|token)"\s*:', body, re.I):
        raise ValueError("Use the private API key field. The JSON template is visible in Settings.")


def key_scope(provider: str, base_url: str) -> tuple[str, str]:
    # The two official OpenCode billing paths are the only endpoints that share a key.
    if provider == "opencode" and base_url in OPENCODE_ENDPOINTS and urlsplit(base_url).hostname == "opencode.ai":
        return (provider, "opencode.ai")
    return (provider, base_url)


def protocol(cfg: dict[str, Any]) -> str:
    kind = cfg.get("protocol", "chat")
    if kind == "auto":
        return "responses" if cfg["model"].lower().startswith(("gpt-", "codex")) else "chat"
    return kind


def request_url(base: str, cfg: dict[str, Any]) -> str:
    suffix = {"chat": "/chat/completions", "responses": "/responses", "json": ""}[protocol(cfg)]
    return base if base.endswith(suffix) else base + suffix


def _render(node: Any, values: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        return {k: _render(v, values) for k, v in node.items()}
    if isinstance(node, list):
        return [_render(v, values) for v in node]
    return values.get(node, node) if isinstance(node, str) else node


def build_payload(cfg: dict[str, Any], messages: list[dict[str, str]], temperature: float,
                  max_tokens: int) -> dict[str, Any]:
    fmt = protocol(cfg)
    model, effort = cfg["model"], cfg["effort"]
    if fmt == "responses":
        payload: dict[str, Any] = {
            "model": model, "input": [{"role": m["role"], "content": m["content"]} for m in messages],
            "max_output_tokens": max(1024, max_tokens * 2), "store": False,
        }
        if effort != "default":
            payload["reasoning"] = {"effort": "xhigh" if effort == "max" else effort}
        return payload
    if fmt == "json":
        return _render(cfg["template"]["body"], {
            "$model": model, "$messages": messages, "$temperature": temperature, "$max_tokens": max_tokens,
            "$prompt": "\n\n".join(f"{m['role']}: {m['content']}" for m in messages),
        })
    payload = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if effort != "default":
        payload["reasoning_effort"] = effort
    return payload


class ProviderRefusal(Exception):
    """A provider explicitly declined, as distinct from a broken response."""


def _text(content: Any) -> str:
    if isinstance(content, dict) and content.get("refusal"):
        raise ProviderRefusal()
    if isinstance(content, list):
        if any(isinstance(p, dict) and p.get("type") == "refusal" for p in content):
            raise ProviderRefusal()
        content = "".join(str(p.get("text", "")) for p in content if isinstance(p, dict))
    return content.strip() if isinstance(content, str) else ""


def parse_response(data: Any, cfg: dict[str, Any]) -> tuple[str, str]:
    fmt = protocol(cfg)
    reasoning = ""
    if isinstance(data, dict) and (data.get("refusal") or data.get("finish_reason") == "content_filter"):
        raise ProviderRefusal()
    if fmt == "responses":
        if (data.get("incomplete_details") or {}).get("reason") == "content_filter":
            raise ProviderRefusal()
        messages = "\n".join(
            _text(item["content"]) for item in data.get("output", []) if item.get("type") == "message"
        )
        content = _text(data.get("output_text")) or messages
    elif fmt == "json":
        for key in cfg["template"]["response_path"].split("."):
            data = data[int(key)] if isinstance(data, list) else data[key]
        content = _text(data)
    else:
        choice = data["choices"][0]
        if choice.get("finish_reason") == "content_filter":
            raise ProviderRefusal()
        message = choice["message"]
        if message.get("refusal"):
            raise ProviderRefusal()
        content = _text(message.get("content"))
        reasoning = _text(message.get("reasoning_content") or message.get("reasoning"))
    # Some local models put private scratch work inside the answer string.
    content = re.sub(r"<think>.*?(?:</think>|$)", "", content, flags=re.I | re.S)
    if not content.strip():
        raise ValueError("empty content")
    return content.strip(), reasoning
