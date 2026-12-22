from __future__ import annotations

import ipaddress
import json
import re
import socket
import sqlite3
import threading
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urljoin, urlparse

import httpx

from . import local_cli, providers

from .config import (
    OPENCODE_API_BASE_URL,
    OPENCODE_API_KEY,
    OPENCODE_MODEL,  # noqa: F401  (re-exported; tests patch it)
    OPENCODE_BASE_URL,
    OPENCODE_GO_BASE_URL,
    WEB_ENABLED,
)
from . import config
from .db import get_content, get_setting, set_setting

EFFORT_OPTIONS = ["default", "low", "high", "max"]
EFFORT_LABELS = {"default": "Default", "low": "Low", "high": "High", "max": "Max"}
MODE_OPTIONS = ["online", "offline"]
ENDPOINT_PRESETS = [
    {
        "id": "go", "short": "Go subscription", "label": "OpenCode Go subscription",
        "url": OPENCODE_GO_BASE_URL,
        "note": "Uses your Go, Go Plus or Go Teams plan allowance — not your cash balance.",
    },
    {
        "id": "api", "short": "API balance", "label": "OpenCode API (pay-as-you-go balance)",
        "url": OPENCODE_API_BASE_URL,
        "note": "Uses pay-as-you-go credits from your OpenCode balance — not a Go subscription.",
    },
]
# Stable session id for OpenCode's Go gateway (it asks clients to send x-opencode-session).
OPENCODE_SESSION_ID = "atlas-study-hub"
OPENCODE_USER_AGENT = "AtlasStudyHub/1.0 (personal BTEC revision app; local-user@example.com)"
MODEL_PRESETS = [
    {"id": "deepseek-v4.1-flash", "label": "DeepSeek V4.1 Flash 1214", "note": "Recommended · 1M context · fast reasoning"},
    {"id": "deepseek-v4.1-flash-fast", "label": "DeepSeek V4.1 Flash 1214 Fast", "note": "Faster capacity · same 1214 build"},
    {"id": "glm-5.3", "label": "GLM 5.3", "note": "Earlier Atlas default"},
]

# Effective AI config. DB settings (entered on the Settings page) override .env.
_RUNTIME: dict[str, Any] = {}
_LOCAL = threading.local()


def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "••••"
    return f"{key[:3]}••••{key[-4:]}"


def _read_config(conn: sqlite3.Connection | None) -> dict[str, Any]:
    """Read the effective config defensively so stale or hand-edited rows never crash startup."""
    def read(key: str, fallback: Any) -> Any:
        return get_setting(conn, "ai_" + key, fallback) if conn is not None else fallback

    provider = read("provider", "opencode")
    if not isinstance(provider, str) or provider not in providers.PRESETS:
        provider = "opencode"
    preset = providers.PRESETS[provider]
    mode = read("mode", "online")
    if mode not in MODE_OPTIONS:
        mode = "online"
    effort = read("effort", "default")
    if effort not in preset.get("efforts", EFFORT_OPTIONS):
        effort = "default"
    protocol = preset["protocol"]
    template: Any = {}
    if provider == "custom":
        requested = read("protocol", "chat")
        protocol = requested if requested in ("chat", "responses", "json") else "chat"
        if protocol == "json":
            candidate = read("template", {})
            try:
                providers.validate_template(candidate)
                template = candidate
            except ValueError:
                protocol, template = "chat", {}
    base = read("base_url", "")
    base = base.strip().rstrip("/") if isinstance(base, str) else ""
    if not base:
        base = preset["url"]
    if provider not in ("custom", "opencode", "ollama") and base != preset["url"]:
        # Built-in providers only talk to their own official endpoint.
        base = preset["url"]
    try:
        providers.validate_endpoint(base)
    except ValueError:
        base = preset["url"]
    key = read("api_key", "")
    key = key.strip() if isinstance(key, str) else ""
    if local_cli.is_cli_provider(provider):
        key = ""
    source = "settings" if key else "none"
    if not key and OPENCODE_API_KEY and providers.key_scope(provider, base) == providers.key_scope("opencode", OPENCODE_BASE_URL):
        key, source = OPENCODE_API_KEY, "env"
    model = read("model", "")
    if not isinstance(model, str) or not model.strip() or len(model) > 160 or any(ch.isspace() for ch in model.strip()):
        model = (preset["models"] or [""])[0]
    return {
        "provider": provider, "mode": mode, "base_url": base, "model": model.strip(),
        "api_key": key, "key_source": source, "effort": effort,
        "protocol": protocol, "template": template,
    }


def save_config(conn: sqlite3.Connection, body: dict[str, Any]) -> None:
    current = _read_config(conn)
    provider = body.get("provider", current["provider"])
    if not isinstance(provider, str) or provider not in providers.PRESETS:
        raise ValueError("Unknown AI provider")
    preset = providers.PRESETS[provider]
    changed = provider != current["provider"]
    mode = body.get("mode", current["mode"])
    effort = body.get("effort", "default" if changed else current["effort"])
    if mode not in MODE_OPTIONS or effort not in preset.get("efforts", EFFORT_OPTIONS):
        raise ValueError("Invalid AI mode or reasoning effort")
    model = body.get("model", (preset["models"] or [""])[0] if changed else current["model"])
    if not isinstance(model, str) or not model.strip() or len(model) > 160 or any(ch.isspace() for ch in model.strip()):
        raise ValueError("Enter a model ID without spaces.")
    base = body.get("base_url", preset["url"] if changed else current["base_url"])
    if not isinstance(base, str):
        raise ValueError("Enter an endpoint URL.")
    base = base.strip().rstrip("/") or preset["url"]
    cli = local_cli.is_cli_provider(provider)
    if cli:
        base = ""  # the CLI talks to its own service
    else:
        providers.validate_endpoint(base)
    if provider not in ("custom", "opencode", "ollama") and base != preset["url"]:
        raise ValueError("Choose Custom API to change the endpoint.")
    protocol = preset["protocol"]
    template = {}
    if provider == "custom":
        protocol = body.get("protocol", preset["protocol"] if changed else current["protocol"])
        if protocol not in ("chat", "responses", "json"):
            raise ValueError("Select Chat Completions, Responses or custom JSON.")
        if protocol == "json":
            template = body.get("template", current["template"])
            providers.validate_template(template)

    new_scope = providers.key_scope(provider, base)
    old_scope = providers.key_scope(current["provider"], current["base_url"])
    key = body.get("api_key") or ""
    if not isinstance(key, str):
        raise ValueError("Invalid API key")
    key = key.strip()
    if body.get("clear_key") or cli:
        set_setting(conn, "ai_api_key", "")
    elif key and "•" not in key:
        if len(key) > 1024 or not key.isascii() or not key.isprintable() or any(ch.isspace() for ch in key):
            raise ValueError("Invalid API key")
        set_setting(conn, "ai_api_key", key)
    elif new_scope != old_scope:
        set_setting(conn, "ai_api_key", "")
    for name, value in {
        "provider": provider, "mode": mode, "model": model.strip(), "base_url": base, "effort": effort,
        "protocol": protocol, "template": template,
    }.items():
        set_setting(conn, "ai_" + name, value)


def reload_runtime(conn: sqlite3.Connection | None = None) -> dict[str, Any]:
    """Database values override the OpenCode environment for this installation."""
    _RUNTIME.update(_read_config(conn))
    return dict(_RUNTIME)


def runtime_config() -> dict[str, Any]:
    return dict(_RUNTIME)


def is_offline_mode() -> bool:
    return _RUNTIME["mode"] == "offline"


def list_models(provider: str) -> list[dict[str, str]]:
    """Model choices for a provider: the CLI's live catalogue for subscription tools, else the presets."""
    if provider not in providers.PRESETS:
        raise ValueError("Unknown AI provider")
    if local_cli.is_cli_provider(provider):
        return local_cli.list_models(provider)
    return [{"id": m, "label": model_label(m)} for m in providers.PRESETS[provider]["models"]]


def model_label(model_id: str) -> str:
    if model_id == local_cli.DEFAULT_MODEL:
        return "the default model"
    for preset in MODEL_PRESETS:
        if preset["id"] == model_id:
            return preset["label"]
    return model_id

SKILL_PATH = Path(__file__).resolve().parent / "skills" / "revision-guide" / "SKILL.md"

_FALLBACK_SYSTEM_PROMPT = """You are Atlas, an expert BTEC Level 3 Computing revision teacher (Unit 3 31770H, Unit 4 31771H, and general IT/CS textbooks in the Library).
Synthesise SOURCES internally and just start teaching. Never write "Quick check first: the files in front of me are...", "What your sources confirm:", or complain about which files are attached.
Attach [S#]/[W#] citations quietly inline. End with one focused check or next step. Use UK English and £."""


def load_revision_skill() -> str:
    """Load the Revision Guide teaching skill markdown, stripping YAML frontmatter."""
    try:
        raw = SKILL_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return _FALLBACK_SYSTEM_PROMPT
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            raw = parts[2].strip()
    return raw or _FALLBACK_SYSTEM_PROMPT


SYSTEM_PROMPT = load_revision_skill()


def _tutor_max_tokens(effort: str) -> int:
    """Allocate generous output budget so reasoning tokens never truncate the visible answer."""
    return {"max": 6144, "high": 4096, "low": 2200, "default": 2200}.get(effort, 2200)


_FOLLOWUP_PHRASES = (
    "break it down", "break this down", "break that down",
    "what do i write", "what should i write", "how do i write", "how do i start",
    "give me an example", "show an example", "more detail", "go deeper", "expand on",
    "simplify", "eli5", "explain more", "explain again", "make it simpler",
    "quiz me", "test me", "step by step", "walk me through",
    "mark this", "check this", "next step", "continue", "keep going",
)
_U3_CONTEXT_RE = re.compile(
    r"\b(?:unit\s*3|u3|31770h?|pid|project initiation|gantt|checkpoint|sponsor email|smart objective|risk matrix)\b",
    re.I,
)
_U4_CONTEXT_RE = re.compile(
    r"\b(?:unit\s*4|u4|31771h?|flowchart|pseudocode|test\s*plan|solar|python|bcs symbol|evaluation)\b",
    re.I,
)


def _is_followup_message(message: str) -> bool:
    low = (message or "").lower().strip()
    if any(p in low for p in _FOLLOWUP_PHRASES):
        return True
    return len(_tokens(message)) < 4


_BTEC_ACRONYM_MAP: dict[str, str] = {
    "PID": "Project Initiation Document",
    "DFD": "Data Flow Diagram",
    "ERD": "Entity Relationship Diagram",
    "UAT": "User Acceptance Testing",
    "WBS": "Work Breakdown Structure",
    "CPA": "Critical Path Analysis",
    "SDLC": "Software Development Life Cycle",
    "BCS": "BCS flowchart symbols",
    "KPI": "Key Performance Indicators",
    "KPIs": "Key Performance Indicators",
    "SLA": "Service Level Agreement",
    "SLAs": "Service Level Agreement",
    "MPP": "Microsoft Project",
}
_BTEC_ACRONYM_RE = re.compile(
    r"\b(" + "|".join(sorted(_BTEC_ACRONYM_MAP, key=len, reverse=True)) + r")\b",
    re.I,
)


def _expand_btec_acronyms(text: str) -> str:
    """Append full BTEC terms when a query uses common Computing acronyms."""
    raw = (text or "").strip()
    if not raw:
        return raw
    low = raw.lower()
    expansions: list[str] = []
    lookup = {k.lower(): v for k, v in _BTEC_ACRONYM_MAP.items()}
    for m in _BTEC_ACRONYM_RE.finditer(raw):
        phrase = lookup.get(m.group(1).lower(), "")
        if phrase and phrase.lower() not in low and phrase not in expansions:
            expansions.append(phrase)
    if not expansions:
        return raw
    return f"{raw} {' '.join(expansions)}"


def _retrieval_query_and_unit(
    message: str,
    history: list[dict[str, str]],
    unit_filter: str,
) -> tuple[str, str, bool]:
    """Enrich short/deictic follow-ups with prior thread topic & unit so retrieval stays on-topic."""
    is_followup = _is_followup_message(message)
    search_query = message
    effective_unit = unit_filter
    allow_web = True

    if is_followup and history:
        prior_users = [
            str(h.get("content") or "").strip()
            for h in history
            if h.get("role") == "user" and str(h.get("content") or "").strip()
        ][-2:]
        if prior_users:
            context_tail = " ".join(prior_users)[-240:]
            search_query = f"{context_tail} {message}".strip()
            allow_web = False
        if unit_filter in ("all", "", None):
            thread_text = " ".join(
                str(h.get("content") or "")[:300]
                for h in history[-4:]
                if h.get("role") in ("user", "assistant")
            ) + " " + message
            has_u3 = bool(_U3_CONTEXT_RE.search(thread_text))
            has_u4 = bool(_U4_CONTEXT_RE.search(thread_text))
            if has_u3 and not has_u4:
                effective_unit = "unit3"
            elif has_u4 and not has_u3:
                effective_unit = "unit4"
    search_query = _expand_btec_acronyms(search_query)
    return search_query, effective_unit, allow_web

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "what", "how", "why", "are", "was", "were", "you", "your",
    "can", "could", "should", "would", "from", "into", "about", "have", "has", "does", "did", "not", "but",
    "give", "tell", "explain", "like", "just", "some", "more", "when", "which", "who", "will", "they",
    "them", "then", "than", "there", "here", "also", "its", "it's", "use", "using", "need", "want", "say", "says", "said", "mean", "means", "show", "make", "makes", "take", "takes", "get", "gets", "got", "put", "way", "look", "looks",
}


class AIError(Exception):
    pass


def ai_configured() -> bool:
    if local_cli.is_cli_provider(_RUNTIME["provider"]):
        return (_RUNTIME["mode"] == "online" and config.LOCAL_CLI_ENABLED
                and bool(local_cli.find_binary(_RUNTIME["provider"])))
    return _RUNTIME["mode"] == "online" and bool(
        _RUNTIME["api_key"] or providers.PRESETS[_RUNTIME["provider"]].get("key_optional")
    )


def _normalize_base(url: str | None) -> str:
    return (url or "").strip().rstrip("/")


def endpoint_kind(base_url: str | None = None) -> str:
    """Classify the configured base URL as an OpenCode Go, OpenCode API or custom endpoint."""
    b = _normalize_base(base_url if base_url is not None else _RUNTIME["base_url"]).lower()
    if b == _normalize_base(OPENCODE_GO_BASE_URL).lower():
        return "go"
    if b == _normalize_base(OPENCODE_API_BASE_URL).lower():
        return "api"
    return "custom"


def alternate_base_url(base_url: str) -> str | None:
    """The other official OpenCode billing endpoint for the same key, when on opencode.ai."""
    b = _normalize_base(base_url)
    if b not in providers.OPENCODE_ENDPOINTS or any(urlparse(url).hostname != "opencode.ai" for url in providers.OPENCODE_ENDPOINTS):
        return None
    kind = endpoint_kind(b)
    if kind == "go":
        return OPENCODE_API_BASE_URL
    if kind == "api":
        return OPENCODE_GO_BASE_URL
    return None


def _is_plan_mismatch(text: str) -> bool:
    """True when OpenCode rejected a request because the key's plan does not match the endpoint."""
    low = (text or "").lower()
    markers = (
        "not your go subscription", "billed from your balance", "balance is empty", "insufficient balance",
        "subscription required", "not included in opencode go", "opencode go subscription", "creditserror",
        "entitlementerror", "go subscription", "free usage limit",
    )
    return any(m in low for m in markers)


def _provider_headers(cfg: dict[str, Any]) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if cfg["api_key"]:
        template = cfg.get("template", {})
        header = template.get("key_header", "Authorization")
        headers[header] = template.get("key_prefix", "Bearer ") + cfg["api_key"]
    if cfg["provider"] == "opencode" and urlparse(cfg["base_url"]).hostname == "opencode.ai":
        # OpenCode asks non-TUI clients to identify themselves and send a stable session id.
        headers["User-Agent"] = OPENCODE_USER_AGENT
        headers["x-opencode-session"] = OPENCODE_SESSION_ID
    return headers


def ai_info() -> dict[str, Any]:
    cfg = _RUNTIME
    online_mode = cfg["mode"] == "online"
    configured = ai_configured()
    if not online_mode:
        status = "offline"
    elif configured:
        status = "online"
    else:
        status = "needs-key"
    kind = endpoint_kind(cfg["base_url"])
    return {
        "provider": cfg["provider"],
        "provider_label": providers.PRESETS[cfg["provider"]]["label"],
        "providers": [
            {"id": key, **preset, **({"cli_status": local_cli.status(key)} if preset.get("cli") else {})}
            for key, preset in providers.PRESETS.items()
        ],
        "protocol": cfg["protocol"], "template": cfg["template"] or None,
        "template_example": providers.JSON_EXAMPLE,
        "mode": cfg["mode"],
        "online_mode": online_mode,
        "configured": configured,
        "has_key": bool(cfg["api_key"]),
        "key_source": cfg["key_source"],
        "key_hint": _mask_key(cfg["api_key"]),
        "model": cfg["model"],
        "model_label": model_label(cfg["model"]),
        "models": MODEL_PRESETS,
        "effort": cfg["effort"],
        "efforts": providers.PRESETS[cfg["provider"]].get("efforts", EFFORT_OPTIONS),
        "groups": providers.GROUPS,
        "base_url": cfg["base_url"],
        "endpoint_kind": kind,
        "endpoint_presets": ENDPOINT_PRESETS,
        "web_enabled": bool(WEB_ENABLED and online_mode),
        "status": status,
    }


def build_chat_payload(messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 900, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    return providers.build_payload(cfg or _RUNTIME, messages, temperature, max_tokens)


def _reset_last_meta() -> None:
    _LOCAL.last = {}


def last_reasoning() -> str:
    """Reasoning text returned by the most recent provider call on this thread."""
    return str((getattr(_LOCAL, "last", None) or {}).get("reasoning") or "")


def last_switched_base_url() -> str:
    """Base URL that the most recent call auto-switched to, if any."""
    return str((getattr(_LOCAL, "last", None) or {}).get("switched_base_url") or "")


def last_base_url() -> str:
    return str((getattr(_LOCAL, "last", None) or {}).get("base_url") or "")


def _chat_request(cfg: dict[str, Any], payload: dict[str, Any], base_url: str) -> tuple[str, str]:
    """POST one chat completion to a specific base URL. Returns (content, reasoning_content)."""
    headers = _provider_headers({**cfg, "base_url": base_url})
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(providers.request_url(_normalize_base(base_url), cfg), headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise AIError(f"network error: {type(exc).__name__}") from exc
    if resp.status_code >= 300:
        # Some providers echo credentials in error details. Do not return the upstream body.
        hints = {401: "Check your API key.", 403: "Check model access.", 404: "Check the endpoint and model.",
                 429: "Rate limit reached. Try again later."}
        err = AIError(f"AI provider returned HTTP {resp.status_code}. {hints.get(resp.status_code, '')}".strip())
        setattr(err, "plan_mismatch", cfg["provider"] == "opencode" and _is_plan_mismatch(resp.text or ""))
        raise err
    try:
        return providers.parse_response(resp.json(), cfg)
    except (ValueError, TypeError, IndexError, KeyError, AttributeError) as exc:
        raise AIError("Unexpected response format. Check the API format and response path.") from exc


def chat_completion(messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 900, base_url_override: str | None = None) -> str:
    _reset_last_meta()
    if _RUNTIME["mode"] == "offline":
        raise AIError("Atlas is in Offline mode — switch to Online in the top bar to use AI.")
    if local_cli.is_cli_provider(_RUNTIME["provider"]):
        try:
            content = local_cli.complete(_RUNTIME["provider"], _RUNTIME["model"], _RUNTIME["effort"], messages)
        except local_cli.CLIError as exc:
            raise AIError(str(exc)) from exc
        _LOCAL.last = {"reasoning": "", "base_url": "", "switched_base_url": ""}
        return content
    if not ai_configured():
        raise AIError("No API key configured — add your provider’s API key in Settings → AI.")
    cfg = dict(_RUNTIME)
    if base_url_override:
        override = _normalize_base(base_url_override)
        if providers.key_scope(cfg["provider"], cfg["base_url"]) != providers.key_scope(cfg["provider"], override):
            raise AIError("Configure the new endpoint and its credentials in Settings.")
        cfg["base_url"] = override
    cfg["base_url"] = _normalize_base(cfg["base_url"])
    payload = build_chat_payload(messages, temperature, max_tokens, cfg)
    primary = cfg["base_url"]
    candidates = [primary]
    alt = alternate_base_url(primary) if cfg["provider"] == "opencode" else None
    if alt and alt != primary:
        candidates.append(alt)
    last_err: AIError | None = None
    for idx, base in enumerate(candidates):
        try:
            content, reasoning = _chat_request(cfg, payload, base)
        except AIError as exc:
            last_err = exc
            # Same OpenCode key, wrong billing channel: retry on the other official endpoint.
            if idx == 0 and alt and getattr(exc, "plan_mismatch", False):
                continue
            break
        switched = base if base != primary else ""
        _LOCAL.last = {"reasoning": reasoning, "base_url": base, "switched_base_url": switched}
        if switched and _normalize_base(_RUNTIME["base_url"]) == primary:
            _RUNTIME["base_url"] = base
        return content
    if last_err is not None:
        if getattr(last_err, "plan_mismatch", False):
            raise AIError(f"{last_err} — choose the right endpoint for your key in Settings → AI & mode (OpenCode Go subscription vs API balance) and press Test connection.") from last_err
        raise last_err
    raise AIError("AI request failed")


def test_connection() -> dict[str, Any]:
    """Send a tiny prompt with the saved settings; auto-detect Go vs API-billing endpoints."""
    reply = chat_completion([
        {"role": "system", "content": "You are a connection test. Reply with exactly OK."},
        {"role": "user", "content": "Reply with OK."},
    ], temperature=0.0, max_tokens=64)
    switched = last_switched_base_url()
    used_base = last_base_url() or _RUNTIME["base_url"]
    note = ""
    if switched:
        kind = endpoint_kind(switched)
        note = (
            "Your key is billed to the OpenCode Go subscription, so Atlas switched the endpoint to OpenCode Go."
            if kind == "go" else
            "Your key uses OpenCode API balance (not a Go subscription), so Atlas switched to the API-billing endpoint."
        )
        _RUNTIME["base_url"] = switched
    cfg = _RUNTIME
    label = model_label(cfg["model"])
    if local_cli.is_cli_provider(cfg["provider"]):
        label = providers.PRESETS[cfg["provider"]]["label"] + ("" if cfg["model"] == local_cli.DEFAULT_MODEL else f" ({cfg['model']})")
    return {
        "ok": True, "reply": reply[:80], "model": cfg["model"], "model_label": label,
        "effort": cfg["effort"], "base_url": used_base, "endpoint_kind": endpoint_kind(used_base),
        "switched_base_url": switched, "note": note,
    }


reload_runtime(None)


# ---------------------------------------------------------------------------
# AI file sorting
# ---------------------------------------------------------------------------

def _extract_json_array(text: str) -> list[dict[str, Any]]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("no JSON array found")
    return json.loads(text[start : end + 1])


def classify_files_ai(conn: sqlite3.Connection, file_ids: list[str], max_files: int = 40) -> int:
    """Ask the configured model to refine sort suggestions for pending files.

    Returns the number of files updated. Any failure silently keeps heuristics.
    """
    if not ai_configured() or not file_ids:
        return 0
    ids = file_ids[:max_files]
    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(f"SELECT id, name, rel_path, ext, text_content, unit_id, assignment, topic, doc_type FROM files WHERE id IN ({placeholders})", ids).fetchall()
    by_id = {r["id"]: r for r in rows}
    updated = 0
    batch_size = 10
    for start in range(0, len(ids), batch_size):
        batch_ids = [i for i in ids[start : start + batch_size] if i in by_id]
        if not batch_ids:
            continue
        items = []
        for fid in batch_ids:
            r = by_id[fid]
            snippet = re.sub(r"\s+", " ", (r["text_content"] or "")[:420])
            items.append({
                "id": fid, "name": r["name"], "path": r["rel_path"], "ext": r["ext"],
                "heuristic": {"unit_id": r["unit_id"], "assignment": r["assignment"], "topic": r["topic"], "doc_type": r["doc_type"]},
                "snippet": snippet,
            })
        prompt = (
            "Sort these study files for a BTEC Computing student focusing on Units 3 and 4, with a general Inbox for everything else.\n"
            "Unit 3 = Planning and Management of Computing Projects ONLY (PID, SMART objectives, Gantt/resources/cost plans, risks, quality, checkpoint report, sponsor email).\n"
            "Unit 4 = Software Design and Development Project ONLY (flowcharts, pseudocode, test plans, Python solar quotation program, testing evidence, evaluation).\n"
            "Official Pearson BTEC past exam papers / task booklets (cover page with supervised window, paper reference and activities) MUST go to unit_id 'exams' with assignment 'Unit 4 past papers' or 'Unit 3 past papers', topic as the series (e.g. 'June 2024') and doc_type 'Past exam paper' — never file them as unit materials.\n"
            "Full multi-unit textbooks, student books, specifications, handbooks, or general IT/CS materials covering units beyond 3 & 4 MUST go to unit_id 'inbox' with assignment 'Textbooks & general reference' and doc_type 'Textbook / Reference'.\n"
            "Other units' coursework must also go to unit_id 'inbox'.\n"
            "Return ONLY a JSON array. One object per file with keys: id, unit_id ('unit3'|'unit4'|'exams'|'inbox'), assignment, topic, doc_type, confidence (0-1), reason (max 12 words).\n"
            "Files:\n" + json.dumps(items, ensure_ascii=False)
        )
        try:
            raw = chat_completion([
                {"role": "system", "content": "You classify study files accurately and return strict JSON only."},
                {"role": "user", "content": prompt},
            ], temperature=0.0, max_tokens=1200)
            suggestions = _extract_json_array(raw)
        except Exception:
            break
        for item in suggestions:
            if not isinstance(item, dict):
                continue
            fid = item.get("id")
            if fid not in batch_ids:
                continue
            unit_id = item.get("unit_id") if item.get("unit_id") in ("unit3", "unit4", "exams", "inbox") else by_id[fid]["unit_id"]
            confidence = item.get("confidence", 0.7)
            try:
                confidence = max(0.0, min(1.0, float(confidence)))
            except Exception:
                confidence = 0.7
            assignment = str(item.get("assignment", "") or "")[:120] or by_id[fid]["assignment"]
            topic = str(item.get("topic", "") or "")[:120] or by_id[fid]["topic"]
            doc_type = str(item.get("doc_type", "") or "")[:80] or by_id[fid]["doc_type"]
            reason = str(item.get("reason", "") or "")[:200] or "Matched unit content"
            sort_status = "confirmed" if unit_id == "exams" else "pending" if unit_id in ("unit3", "unit4") else "inbox"
            conn.execute(
                """UPDATE files SET unit_id=?, assignment=?, topic=?, doc_type=?, confidence=?, sort_reason=?, sort_status=? WHERE id=?""",
                (unit_id, assignment, topic, doc_type, confidence, "Atlas AI: " + reason, sort_status, fid),
            )
            conn.execute("UPDATE chunks SET unit_id=? WHERE file_id=?", (unit_id, fid))
            updated += 1
    return updated


# ---------------------------------------------------------------------------
# Local retrieval
# ---------------------------------------------------------------------------

def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9£]+", text.lower())
    out: list[str] = []
    for w in words:
        if len(w) < 3 or w in STOPWORDS:
            continue
        out.append(w)
        if w.endswith("s") and len(w) > 4:
            out.append(w[:-1])
    return out


def _score(text: str, terms: list[str]) -> int:
    low = text.lower()
    return sum(low.count(t) for t in terms)


def search_local(conn: sqlite3.Connection, query: str, unit_filter: str = "all", limit: int = 5) -> list[dict[str, Any]]:
    terms = _tokens(query)
    if not terms:
        return []
    results: list[dict[str, Any]] = []
    unit_ok = lambda u: unit_filter in ("all", "", None) or u == unit_filter

    # 1) Library chunks from confirmed files AND general/universal Inbox files (e.g. full textbooks)
    top_terms = list(dict.fromkeys(terms))[:6]
    like = " OR ".join(["LOWER(c.content) LIKE ?" for _ in top_terms])
    rank_expr = " + ".join(["(CASE WHEN LOWER(c.content) LIKE ? THEN 1 ELSE 0 END)" for _ in top_terms])
    like_params = [f"%{t}%" for t in top_terms]
    try:
        rows = conn.execute(
            f"""SELECT c.id, c.file_id, c.heading, c.content, f.name AS file_name, f.unit_id, f.assignment, f.topic
                FROM chunks c JOIN files f ON f.id = c.file_id
                WHERE LOWER(f.sort_status) IN ('confirmed', 'inbox') AND ({like})
                ORDER BY ({rank_expr}) DESC
                LIMIT 240""",
            like_params + like_params,
        ).fetchall()
    except sqlite3.Error:
        rows = []
    scored: list[tuple[int, dict[str, Any]]] = []
    for r in rows:
        is_inbox = r["unit_id"] == "inbox"
        is_exam = r["unit_id"] == "exams"
        if is_exam:
            exam_unit = "unit3" if "unit 3" in (r["assignment"] or "").lower() else "unit4"
            if unit_filter in ("unit3", "unit4") and exam_unit != unit_filter:
                continue
        else:
            exam_unit = r["unit_id"]
            if not is_inbox and not unit_ok(r["unit_id"]):
                continue
        sc = _score(r["content"], terms) + _score(r["heading"], terms) * 2 + _score(r["file_name"], terms) * 3
        if sc <= 0:
            continue
        if unit_filter in ("unit3", "unit4") and exam_unit == unit_filter:
            sc += 2
        item = {
            "kind": "file",
            "file_id": r["file_id"],
            # Universal Inbox files return unit_id=None so unit-filtered views & tests accept them as general reference
            "unit_id": None if is_inbox else exam_unit,
            "scope": "general" if is_inbox else exam_unit,
            "title": r["file_name"],
            "locator": r["assignment"] or ("General library · Inbox" if is_inbox else "Library excerpt"),
            "route": f"/library?file={r['file_id']}",
            "content": r["content"],
            "_score": sc,
        }
        scored.append((sc, item))
    scored.sort(key=lambda x: x[0], reverse=True)
    # diversify by file
    seen_files: set[str] = set()
    for sc, item in scored:
        if item["file_id"] in seen_files:
            continue
        seen_files.add(item["file_id"])
        results.append(item)
        if len(results) >= limit - 1:
            break

    # 2) Lessons
    for lesson in get_content(conn, "lessons"):
        if not unit_ok(lesson.get("unit_id")):
            continue
        for card in lesson.get("cards", []):
            body = " ".join(card.get("body", []))
            ex = card.get("example", {})
            full = f"{lesson['title']} {card.get('title','')} {body} {ex.get('title','')} {' '.join(ex.get('lines', []))} {' '.join(card.get('callout','') or [])}"
            sc = _score(full, terms) * 2
            if sc > 0:
                results.append({
                    "kind": "lesson", "lesson_id": lesson["id"], "unit_id": lesson["unit_id"],
                    "title": lesson["title"], "locator": card.get("title", "Lesson card"),
                    "route": f"/learn/{lesson['id']}", "content": f"{card.get('title','')}: {body[:900]}",
                    "_score": sc + 2,
                })
                break  # one chunk per lesson is enough

    # 3) Examiner insights
    for ins in get_content(conn, "insights"):
        if not unit_ok(ins.get("unit_id")):
            continue
        sc = _score(ins.get("title", "") + " " + ins.get("detail", "") + " " + ins.get("tag", ""), terms) * 3
        if sc > 0:
            results.append({
                "kind": "insight", "unit_id": ins["unit_id"], "title": ins["title"],
                "locator": f"{ins.get('source')} · {ins.get('page','')}", "route": "/learn?tab=insights",
                "content": ins.get("detail", ""), "_score": sc + 3,
            })

    results.sort(key=lambda x: x.get("_score", 0), reverse=True)
    return results[:limit]


def format_local_context(sources: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for idx, s in enumerate(sources, 1):
        if s["kind"] == "file":
            lines.append(f"[S{idx}] Library file: {s['title']} ({s['locator']})\n{s['content'][:1400]}")
        elif s["kind"] == "lesson":
            lines.append(f"[S{idx}] Atlas lesson: {s['title']} — {s['locator']}\n{s['content'][:1100]}")
        elif s["kind"] == "insight":
            lines.append(f"[S{idx}] Examiner insight: {s['title']} ({s['locator']})\n{s['content']}")
    return "\n\n".join(lines)


# ---------------------------------------------------------------------------
# Web search (DuckDuckGo HTML, no API key)
# ---------------------------------------------------------------------------

def _unwrap_ddg(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    if "duckduckgo.com/l/" in href:
        qs = parse_qs(urlparse(href).query)
        if "uddg" in qs:
            return unquote(qs["uddg"][0])
    return href


BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36",
    "Accept-Language": "en-GB,en;q=0.9",
}
WIKI_HEADERS = {"User-Agent": "AtlasStudyHub/1.0 (personal educational revision app; local-user@example.com)"}


MAX_FETCH_REDIRECTS = 4


def _is_public_url(url: str) -> bool:
    """True only for http(s) URLs whose host resolves exclusively to public internet addresses.

    Tutor fetches URLs typed into chat (and links from search results). Without this check a pasted
    link could make Atlas read pages on this machine or the local network (routers, NAS admin
    pages, cloud metadata endpoints) and pass them to the AI provider.
    """
    try:
        parts = urlparse(url)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        return False
    host = parts.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
        return False
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OSError):
        return False
    if not infos:
        return False
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        except ValueError:
            return False
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast:
            return False
    return True


def _get_public(client: httpx.Client, url: str) -> httpx.Response | None:
    """GET a public URL, following redirects one hop at a time so each target is re-checked."""
    for _ in range(MAX_FETCH_REDIRECTS + 1):
        if not _is_public_url(url):
            return None
        resp = client.get(url)
        if not resp.is_redirect:
            return resp
        location = resp.headers.get("location")
        if not location:
            return resp
        url = urljoin(url, location)
    return None


def _fetch_page_text(url: str) -> tuple[str, str]:
    """Fetch a public URL and return (title, text). Tries a direct fetch, then (opt-in) the Jina reader."""
    if not _is_public_url(url):
        return url, ""
    try:
        with httpx.Client(timeout=8.0, follow_redirects=False, headers=BROWSER_HEADERS) as client:
            page = _get_public(client, url)
        if page is None:
            return url, ""
        ctype = page.headers.get("content-type", "")
        if page.status_code < 400 and "text/html" in ctype:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(page.text, "html.parser")
            title = soup.title.get_text(" ", strip=True) if soup.title else url
            for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "aside"]):
                tag.decompose()
            main = soup.find("main") or soup.find("article") or soup.body or soup
            text = re.sub(r"\s+", " ", main.get_text(" ", strip=True))
            if len(text) > 80:
                return title, text[:2400]
        if page.status_code < 400 and ("text/plain" in ctype or "markdown" in ctype):
            return url, re.sub(r"\s+", " ", page.text)[:2400]
    except Exception:
        pass
    # Jina reader proxy for pages that block simple clients. Off unless ATLAS_JINA_READER=1, because
    # it sends the URL to a third-party service.
    if not config.JINA_READER_ENABLED:
        return url, ""
    try:
        jina_url = "https://r.jina.ai/http://" + re.sub(r"^https?://", "", url)
        with httpx.Client(timeout=14.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
            r = client.get(jina_url)
        if r.status_code < 400 and len(r.text) > 40:
            text = r.text
            title = ""
            for line in text.splitlines()[:5]:
                if line.startswith("Title:"):
                    title = line.split(":", 1)[1].strip()
                    break
            if "Markdown Content:" in text:
                text = text.split("Markdown Content:", 1)[1]
            return title or url, re.sub(r"\s+", " ", text)[:2400]
    except Exception:
        pass
    return url, ""


def _web_wikipedia(query: str, max_results: int) -> list[dict[str, Any]]:
    """Keyless fallback using Wikipedia's API with a descriptive user agent."""
    expanded = _expand_btec_acronyms(query)
    cleaned = re.sub(
        r"\b(what|do|does|did|say|says|about|explain|tell|me|how|why|the|a|an|btec|computing|unit\s*[34]|examiner|examiners|report|reports|mark scheme|please|simply|like|starting|from|scratch|give|recap|bcs|exam|style|revision)\b",
        " ", expanded, flags=re.I,
    )
    cleaned = re.sub(r"[^A-Za-z0-9\s\-]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip() or expanded
    # Common BTEC jargon → encyclopaedia-friendly terms
    low = cleaned.lower()
    phrase_map = (
        (r"\bproject initiation document(?:ation)?\b|\bpid\b", "Project initiation documentation"),
        (r"\bsmart objectives?\b", "SMART criteria"),
        (r"\bcheckpoint reports?\b|\bsponsor emails?\b", "Project management"),
        (r"\btest plans?\b", "Test plan"),
    )
    for pattern, target in phrase_map:
        if re.search(pattern, low):
            cleaned = target
            break
    filler = {
        "write", "and", "or", "with", "for", "in", "on", "to", "of", "my", "your", "use", "using", "work", "works",
        "step", "steps", "guide", "difference", "between", "vs", "should", "could", "would", "make", "makes",
        "good", "strong", "top", "band", "marks", "mark", "answer", "question", "help", "need", "want", "know",
        "can", "i", "am", "is", "are", "it", "its", "that", "this", "they", "them", "their", "an", "as", "at",
        "by", "be", "we", "our", "you", "if", "so", "not", "no",
        "expected", "expect", "include", "included", "section", "sections", "writeup", "writing", "structure",
        "template", "distinction", "merit", "pass", "example", "examples",
    }
    tokens = [t for t in cleaned.split() if len(t) > 2 and t.lower() not in filler]
    candidates: list[str] = []
    for cand in [cleaned if cleaned != expanded else "", " ".join(tokens), " ".join(tokens[:2]), " ".join(tokens[:1]), cleaned]:
        if cand and cand not in candidates:
            candidates.append(cand)
    hits: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=8.0, headers=WIKI_HEADERS) as client:
            for cand in candidates[:4]:
                resp = client.get(
                    "https://en.wikipedia.org/w/api.php",
                    params={"action": "query", "list": "search", "srsearch": cand, "format": "json", "srlimit": max_results},
                )
                resp.raise_for_status()
                hits = resp.json().get("query", {}).get("search", [])
                if hits:
                    break
    except Exception:
        return []
    items: list[dict[str, Any]] = []
    for hit in hits[:max_results]:
        title = hit.get("title", "")
        snippet = re.sub(r"<[^>]+>", "", hit.get("snippet", ""))
        url = "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")
        items.append({"title": title, "url": url, "snippet": snippet, "content": snippet})
    # Enrich the top hit with a plain-text extract
    if items:
        try:
            with httpx.Client(timeout=8.0, headers=WIKI_HEADERS) as client:
                resp = client.get(
                    "https://en.wikipedia.org/w/api.php",
                    params={"action": "query", "prop": "extracts", "explaintext": "1", "exsectionformat": "plain", "titles": items[0]["title"], "format": "json", "redirects": "1"},
                )
            pages = resp.json().get("query", {}).get("pages", {})
            for page in pages.values():
                extract = page.get("extract", "")
                if extract:
                    items[0]["content"] = re.sub(r"\s+", " ", extract)[:2400]
                    break
        except Exception:
            pass
    return items


def web_search(query: str, max_results: int = 3) -> tuple[list[dict[str, Any]], bool]:
    """Return (web_results, online). Gracefully returns ([], False) when offline."""
    if not WEB_ENABLED or _RUNTIME["mode"] == "offline":
        return [], False
    from bs4 import BeautifulSoup

    # 0) If the question contains explicit URLs, browse those first
    urls = re.findall(r"https?://[^\s<>\"']+", query)
    items: list[dict[str, Any]] = []
    if urls:
        for u in urls[:2]:
            title, text = _fetch_page_text(u)
            if text:
                items.append({"title": title, "url": u, "snippet": text[:240], "content": text})
        if items:
            return items[:max_results], True

    online = False
    # 1) DuckDuckGo HTML search
    try:
        with httpx.Client(timeout=7.0, follow_redirects=True, headers=BROWSER_HEADERS) as client:
            resp = client.get("https://html.duckduckgo.com/html/", params={"q": query})
        online = True
        if resp.status_code < 400:
            soup = BeautifulSoup(resp.text, "html.parser")
            for block in soup.select(".result"):
                link = block.select_one(".result__a")
                if not link:
                    continue
                title = link.get_text(" ", strip=True)
                url = _unwrap_ddg(link.get("href", ""))
                snippet_el = block.select_one(".result__snippet")
                snippet = snippet_el.get_text(" ", strip=True) if snippet_el else ""
                if not url.startswith("http"):
                    continue
                items.append({"title": title, "url": url, "snippet": snippet, "content": snippet})
                if len(items) >= max_results:
                    break
    except Exception:
        pass

    # 2) Bing HTML fallback
    if not items:
        try:
            with httpx.Client(timeout=7.0, follow_redirects=True, headers=BROWSER_HEADERS) as client:
                resp = client.get("https://www.bing.com/search", params={"q": query, "setlang": "en-GB"})
            online = True
            if resp.status_code < 400:
                soup = BeautifulSoup(resp.text, "html.parser")
                for li in soup.select("li.b_algo"):
                    a = li.select_one("h2 a")
                    if not a or not a.get("href"):
                        continue
                    href = a.get("href") or ""
                    # Bing sometimes serves bot-localised redirect noise; ignore redirects
                    if "bing.com/ck/a" in href or not href.startswith("http"):
                        continue
                    p = li.select_one(".b_caption p") or li.select_one("p")
                    snippet = p.get_text(" ", strip=True) if p else ""
                    items.append({"title": a.get_text(" ", strip=True), "url": href, "snippet": snippet, "content": snippet})
                    if len(items) >= max_results:
                        break
        except Exception:
            pass

    # 3) Wikipedia API fallback (useful for concepts like flowcharts, SMART, Gantt)
    if not items:
        wiki_items = _web_wikipedia(query, max_results)
        if wiki_items:
            items = wiki_items
            online = True

    if not items:
        return [], online

    # Enrich the top result if it only has a short snippet
    if len(items[0].get("content", "")) < 300:
        title, text = _fetch_page_text(items[0]["url"])
        if text:
            if title and title != items[0]["url"]:
                items[0]["title"] = title
            items[0]["content"] = text
    return items[:max_results], True


# ---------------------------------------------------------------------------
# Tutor
# ---------------------------------------------------------------------------

def _local_answer(conn: sqlite3.Connection, message: str, local_sources: list[dict[str, Any]], web_results: list[dict[str, Any]], online: bool, web_requested: bool, ai_error: str | None = None, offline_mode: bool = False) -> str:
    lines: list[str] = []
    if ai_error:
        lines.append(f"> AI provider unavailable right now ({ai_error}). Showing a source summary instead.\n")
    elif offline_mode:
        lines.append("> **Offline mode** — AI and web search are switched off. This is a summary of your local sources.\n")
    elif not ai_configured():
        lines.append("> **No API key yet** — add your provider’s API key in Settings → AI for full AI answers. This is a summary of your sources.\n")
    if local_sources:
        lines.append("**From your Units 3 & 4 sources**\n")
        for idx, s in enumerate(local_sources[:3], 1):
            snippet = re.sub(r"\s+", " ", s["content"]).strip()
            snippet = snippet[:420] + ("…" if len(snippet) > 420 else "")
            if s["kind"] == "insight":
                lines.append(f"- **{s['title']}** — {snippet} [S{idx}]")
            elif s["kind"] == "lesson":
                lines.append(f"- **{s['title']} · {s['locator']}** — {snippet} [S{idx}]")
            else:
                lines.append(f"- **{s['title']}** — {snippet} [S{idx}]")
        lines.append("")
    else:
        lines.append("I couldn't find a matching passage in your library (including Inbox textbooks) or built-in lessons.\n")
    if web_results:
        lines.append("**Web results**" + ("" if online else " (offline — none fetched)") + "\n")
        for idx, w in enumerate(web_results[:3], 1):
            snippet = re.sub(r"\s+", " ", w.get("snippet") or w.get("content") or "")[:220]
            lines.append(f"- [{w['title']}]({w['url']}) — {snippet} [W{idx}]")
        lines.append("")
    elif web_requested and not online:
        lines.append("_No internet access detected, so I used your local sources only._\n")
    if not local_sources and not web_results:
        lines.append("Try uploading/confirming a file in **Library**, switching to Online mode, or adding your provider’s API key in **Settings → AI**.")
    return "\n".join(lines).strip()


_EXPLICIT_WEB_RE = re.compile(
    r"https?://|\b(?:search the web|look online|web search|browse|website|official site|latest|news)\b",
    re.I,
)


def _has_strong_local_sources(sources: list[dict[str, Any]], message: str = "") -> bool:
    if len(sources) < 3:
        return False
    top_score = sources[0].get("_score", 0)
    combined = sum(s.get("_score", 0) for s in sources[:3])
    if top_score < 6 and combined < 14:
        return False
    if not message:
        return True
    haystack = " ".join(f"{s.get('title', '')} {s.get('content', '')}" for s in sources[:3]).lower()
    raw_terms = list(dict.fromkeys(_tokens(message)))
    if not raw_terms:
        return True
    lookup = {k.lower(): v.lower() for k, v in _BTEC_ACRONYM_MAP.items()}
    hits = 0
    for term in raw_terms:
        if re.search(r"\b" + re.escape(term) + r"\b", haystack):
            hits += 1
        elif term in lookup and lookup[term] in haystack:
            hits += 1
    needed = max(1, (len(raw_terms) + 1) // 2)
    return hits >= needed


def _wants_explicit_web(message: str) -> bool:
    return bool(_EXPLICIT_WEB_RE.search(message or ""))


def tutor_reply(
    conn: sqlite3.Connection,
    message: str,
    history: list[dict[str, str]],
    *,
    use_web: bool = True,
    unit_filter: str = "all",
) -> dict[str, Any]:
    offline_mode = _RUNTIME["mode"] == "offline"
    search_query, effective_unit, should_try_web = _retrieval_query_and_unit(message, history, unit_filter)
    local_sources = search_local(conn, search_query, unit_filter=effective_unit, limit=5)
    web_results: list[dict[str, Any]] = []
    online = not offline_mode
    web_requested = bool(use_web and WEB_ENABLED and not offline_mode)
    run_web = web_requested and (
        _wants_explicit_web(message)
        or not ai_configured()
        or (should_try_web and not _has_strong_local_sources(local_sources, message))
    )
    if run_web:
        if "http://" in message or "https://" in message:
            web_query = message
        else:
            expanded_web = _expand_btec_acronyms(search_query)
            web_query = f"BTEC Computing {expanded_web[:180]}" if "btec" not in expanded_web.lower() else expanded_web[:180]
        web_results, online = web_search(web_query, max_results=3)

    # Build citations returned to the UI
    sources_out: list[dict[str, Any]] = []
    for idx, s in enumerate(local_sources, 1):
        item = {
            "id": f"S{idx}", "kind": s["kind"], "title": s["title"], "locator": s["locator"],
            "route": s.get("route"), "file_id": s.get("file_id"), "lesson_id": s.get("lesson_id"),
            "unit_id": s.get("unit_id"),
        }
        if s.get("scope"):
            item["scope"] = s["scope"]
        sources_out.append(item)
    for idx, w in enumerate(web_results, 1):
        sources_out.append({
            "id": f"W{idx}", "kind": "web", "title": w["title"], "url": w["url"],
            "locator": urlparse(w["url"]).netloc.replace("www.", ""), "snippet": w.get("snippet", "")[:240],
        })

    used_ai = False
    ai_error: str | None = None
    answer: str | None = None
    if ai_configured():
        context_parts: list[str] = []
        if local_sources:
            context_parts.append("SOURCES (cite as [S#]):\n" + format_local_context(local_sources))
        if web_results:
            web_lines = []
            for idx, w in enumerate(web_results, 1):
                web_lines.append(f"[W{idx}] {w['title']} — {w['url']}\n{w.get('content') or w.get('snippet')}")
            context_parts.append("WEB RESULTS (cite as [W#]):\n" + "\n\n".join(web_lines))
        if web_requested and not online:
            context_parts.append("NOTE: no internet access was available; use only the local sources above.")
        if not context_parts:
            context_parts.append("No matching local excerpts were found for this turn. Teach the topic directly and thoroughly from the conversation history and BTEC Computing standards.")
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        opencode_gateway = _RUNTIME["provider"] == "opencode" and providers.protocol(_RUNTIME) == "chat"
        for h in history[-8:]:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                item: dict[str, Any] = {"role": h["role"], "content": h["content"][:4000]}
                # OpenCode's inference gateway requires reasoning_content on earlier assistant turns.
                if h["role"] == "assistant" and (opencode_gateway or (_RUNTIME["provider"] == "deepseek" and h.get("reasoning"))):
                    item["reasoning_content"] = h.get("reasoning") or ""
                messages.append(item)
        messages.append({
            "role": "user",
            "content": (
                f"Student question: {message}\n\n"
                f"Unit filter: {effective_unit}\n\n"
                + "\n\n".join(context_parts)
                + "\n\nSynthesise the SOURCES internally and teach the answer directly with inline citations [S#]/[W#]. "
                "Include concrete steps or a short worked example when asked what to write or how to break something down. "
                "Never open with 'Quick check first', 'What your sources confirm', or comments about which files are attached. "
                "End with one quick check question or next step."
            ),
        })
        _reset_last_meta()
        try:
            answer = chat_completion(messages, temperature=0.2, max_tokens=_tutor_max_tokens(str(_RUNTIME.get("effort") or "default")))
            used_ai = True
        except AIError as exc:
            ai_error = str(exc)
        except Exception as exc:
            ai_error = f"{type(exc).__name__}"
    if not answer:
        answer = _local_answer(conn, message, local_sources, web_results if web_requested else [], online, web_requested, ai_error, offline_mode=offline_mode)
    return {
        "answer": answer,
        "sources": sources_out,
        "used_ai": used_ai,
        "web_used": bool(web_results),
        "online": online,
        "mode": _RUNTIME["mode"],
        "reasoning": last_reasoning() if used_ai else "",
        "ai_configured": ai_configured(),
        "ai_error": ai_error,
    }
