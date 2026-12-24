"""Shared Atlas learning preferences and weekly study planning helpers.

Device-only layout/accessibility overrides live in browser storage on each device.
The values here are the learner's shared ("My Atlas") choices and are safe to sync.
"""
from __future__ import annotations

import copy
import json
import sqlite3
from datetime import date
from typing import Any

from .db import get_setting, set_setting

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
WEEKDAY_LABELS = {
    "mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday",
    "fri": "Friday", "sat": "Saturday", "sun": "Sunday",
}
MAX_DAILY_MINUTES = 600

DEFAULT_PREFERENCES: dict[str, dict[str, Any]] = {
    "profile": {
        "preferred_unit": "unit4",
    },
    "study_schedule": {
        "default_minutes": 60,
        "weekdays": {},
        "rest_days": [],
        "flexible": False,
    },
    "exam_practice": {
        "timer_enabled": False,
        "duration_mode": "custom",
        "custom_minutes": 60,
        "extra_time_percent": 0,
        "reminders": True,
        "sound": False,
        "allow_pause": True,
        "hide_clock": False,
        "warnings": [5, 1],
    },
    "holdmyhand": {
        "starting_mode": "watch",
        "explanation_depth": "standard",
        "demo_speed": 1.0,
        "manual_stepping": False,
        "hint_frequency": "on_request",
        "paper_annotations": True,
        "examiner_comparisons": True,
    },
    "paper": {
        "page_fit": "width",
        "paper_position": "left",
        "pen_colour": "#c0392b",
        "highlighter_colour": "#ffe066",
        "show_teacher_layer": True,
        "show_learner_layer": True,
        "font_scale": 1.0,
        "print_layers": ["teacher", "learner", "answers"],
    },
    "gantt": {
        "ribbon_collapsed": False,
        "row_density": "compact",
        "timescale": "weeks_days",
        "visible_columns": ["mode", "name", "duration", "start", "finish", "predecessors", "resources", "cost"],
        "editor_font_size": 12,
        "flowchart_grid": 10,
        "stay_under_budget": True,
    },
    "appearance": {
        "theme": "system",
        "text_scale": 1.0,
        "contrast": "normal",
        "reduced_motion": False,
        "reduced_transparency": False,
        "larger_touch_targets": False,
    },
    "ai_privacy": {
        "online_coaching": True,
    },
    "offline": {
        "download_quality": "full",
        "auto_sync": True,
        "sync_on_reconnect": True,
    },
    "exports": {
        "export_type": "revision",
        "page_size": "A4",
        "orientation": "portrait",
        "include_annotations": True,
        "include_worked": True,
        "include_feedback": True,
    },
}

SECTIONS = list(DEFAULT_PREFERENCES.keys())
SECTION_ALIASES = {
    "profile": "profile",
    "study_plan": "study_schedule",
    "schedule": "study_schedule",
    "study_schedule": "study_schedule",
    "exam_practice": "exam_practice",
    "timer": "exam_practice",
    "holdmyhand": "holdmyhand",
    "paper": "paper",
    "annotations": "paper",
    "gantt": "gantt",
    "editors": "gantt",
    "appearance": "appearance",
    "ai": "ai_privacy",
    "ai_privacy": "ai_privacy",
    "offline": "offline",
    "exports": "exports",
}


def _deep_copy(obj: Any) -> Any:
    return copy.deepcopy(obj)


def _merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    out = _deep_copy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = _deep_copy(value)
    return out


def _bool(value: Any, field: str) -> bool:
    if isinstance(value, bool):
        return value
    raise ValueError(f"{field} must be true or false")


def _int(value: Any, field: str, lo: int, hi: int) -> int:
    try:
        n = int(value)
    except Exception:
        raise ValueError(f"{field} must be a whole number")
    if isinstance(value, bool) or n < lo or n > hi:
        raise ValueError(f"{field} must be between {lo} and {hi}")
    return n


def _float(value: Any, field: str, lo: float, hi: float) -> float:
    try:
        n = float(value)
    except Exception:
        raise ValueError(f"{field} must be a number")
    if n < lo or n > hi:
        raise ValueError(f"{field} must be between {lo:g} and {hi:g}")
    return round(n, 2)


def _choice(value: Any, field: str, choices: tuple[str, ...]) -> str:
    if value not in choices:
        raise ValueError(f"{field} must be one of {', '.join(choices)}")
    return str(value)


def _colour(value: Any, field: str) -> str:
    text = str(value or "").strip()
    if len(text) not in (4, 7) or not text.startswith("#"):
        raise ValueError(f"{field} must be a hex colour such as #c0392b")
    try:
        int(text[1:], 16)
    except ValueError:
        raise ValueError(f"{field} must be a hex colour such as #c0392b")
    return text.lower()


def _section_defaults(section: str) -> dict[str, Any]:
    return _deep_copy(DEFAULT_PREFERENCES[section])


def validate_section(section: str, patch: Any, current: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate a partial section update and return only the normalised keys."""
    if not isinstance(patch, dict):
        raise ValueError(f"{section} preferences must be an object")
    merged = _merge(current or _section_defaults(section), patch)
    if section == "profile":
        return {"preferred_unit": _choice(merged.get("preferred_unit"), "preferred_unit", ("unit3", "unit4"))}
    if section == "study_schedule":
        default = _int(merged.get("default_minutes"), "default_minutes", 5, MAX_DAILY_MINUTES)
        weekdays: dict[str, int] = {}
        raw_weekdays = merged.get("weekdays") or {}
        if not isinstance(raw_weekdays, dict):
            raise ValueError("weekdays must be an object")
        for day, value in raw_weekdays.items():
            if day not in WEEKDAYS:
                raise ValueError(f"Unknown weekday {day}")
            if value is None or value == "":
                continue
            weekdays[day] = _int(value, f"{day} target", 5, MAX_DAILY_MINUTES)
        rest_raw = merged.get("rest_days") or []
        if not isinstance(rest_raw, list):
            raise ValueError("rest_days must be a list")
        rest: list[str] = []
        for day in rest_raw:
            if day not in WEEKDAYS:
                raise ValueError(f"Unknown rest day {day}")
            if day not in rest:
                rest.append(day)
        return {
            "default_minutes": default,
            "weekdays": weekdays,
            "rest_days": rest,
            "flexible": _bool(merged.get("flexible", False), "flexible"),
        }
    if section == "exam_practice":
        warnings_raw = merged.get("warnings", [5, 1])
        if not isinstance(warnings_raw, list):
            raise ValueError("warnings must be a list of minute values")
        warnings = sorted({_int(w, "warning minute", 1, 120) for w in warnings_raw}, reverse=True)
        return {
            "timer_enabled": _bool(merged.get("timer_enabled"), "timer_enabled"),
            "duration_mode": _choice(merged.get("duration_mode"), "duration_mode", ("custom", "official")),
            "custom_minutes": _int(merged.get("custom_minutes"), "custom_minutes", 5, MAX_DAILY_MINUTES),
            "extra_time_percent": _int(merged.get("extra_time_percent"), "extra_time_percent", 0, 100),
            "reminders": _bool(merged.get("reminders"), "reminders"),
            "sound": _bool(merged.get("sound"), "sound"),
            "allow_pause": _bool(merged.get("allow_pause"), "allow_pause"),
            "hide_clock": _bool(merged.get("hide_clock"), "hide_clock"),
            "warnings": warnings,
        }
    if section == "holdmyhand":
        return {
            "starting_mode": _choice(merged.get("starting_mode"), "starting_mode", ("watch", "guided", "exam")),
            "explanation_depth": _choice(
                merged.get("explanation_depth"), "explanation_depth",
                ("concise", "standard", "detailed", "extremely_detailed"),
            ),
            "demo_speed": _float(merged.get("demo_speed"), "demo_speed", 0.5, 2.0),
            "manual_stepping": _bool(merged.get("manual_stepping"), "manual_stepping"),
            "hint_frequency": _choice(
                merged.get("hint_frequency"), "hint_frequency",
                ("on_request", "after_mistake", "frequent", "off"),
            ),
            "paper_annotations": _bool(merged.get("paper_annotations"), "paper_annotations"),
            "examiner_comparisons": _bool(merged.get("examiner_comparisons"), "examiner_comparisons"),
        }
    if section == "paper":
        layers_raw = merged.get("print_layers") or []
        if not isinstance(layers_raw, list):
            raise ValueError("print_layers must be a list")
        layers = []
        for layer in layers_raw:
            if layer not in ("teacher", "learner", "answers"):
                raise ValueError("print_layers may contain teacher, learner or answers")
            if layer not in layers:
                layers.append(layer)
        return {
            "page_fit": _choice(merged.get("page_fit"), "page_fit", ("width", "page")),
            "paper_position": _choice(merged.get("paper_position"), "paper_position", ("left", "right")),
            "pen_colour": _colour(merged.get("pen_colour"), "pen_colour"),
            "highlighter_colour": _colour(merged.get("highlighter_colour"), "highlighter_colour"),
            "show_teacher_layer": _bool(merged.get("show_teacher_layer"), "show_teacher_layer"),
            "show_learner_layer": _bool(merged.get("show_learner_layer"), "show_learner_layer"),
            "font_scale": _float(merged.get("font_scale"), "font_scale", 0.8, 1.6),
            "print_layers": layers,
        }
    if section == "gantt":
        cols_raw = merged.get("visible_columns") or []
        if not isinstance(cols_raw, list):
            raise ValueError("visible_columns must be a list")
        allowed = {"mode", "name", "duration", "start", "finish", "predecessors", "resources", "cost", "work"}
        cols = []
        for col in cols_raw:
            if col not in allowed:
                raise ValueError(f"Unknown Gantt column {col}")
            if col not in cols:
                cols.append(col)
        return {
            "ribbon_collapsed": _bool(merged.get("ribbon_collapsed"), "ribbon_collapsed"),
            "row_density": _choice(merged.get("row_density"), "row_density", ("compact", "comfortable")),
            "timescale": _choice(merged.get("timescale"), "timescale", ("weeks_days", "months_weeks")),
            "visible_columns": cols or _section_defaults("gantt")["visible_columns"],
            "editor_font_size": _int(merged.get("editor_font_size"), "editor_font_size", 10, 20),
            "flowchart_grid": _int(merged.get("flowchart_grid"), "flowchart_grid", 5, 25),
            "stay_under_budget": _bool(merged.get("stay_under_budget"), "stay_under_budget"),
        }
    if section == "appearance":
        return {
            "theme": _choice(merged.get("theme"), "theme", ("light", "dark", "system")),
            "text_scale": _float(merged.get("text_scale"), "text_scale", 0.85, 1.5),
            "contrast": _choice(merged.get("contrast"), "contrast", ("normal", "high")),
            "reduced_motion": _bool(merged.get("reduced_motion"), "reduced_motion"),
            "reduced_transparency": _bool(merged.get("reduced_transparency"), "reduced_transparency"),
            "larger_touch_targets": _bool(merged.get("larger_touch_targets"), "larger_touch_targets"),
        }
    if section == "ai_privacy":
        return {"online_coaching": _bool(merged.get("online_coaching"), "online_coaching")}
    if section == "offline":
        return {
            "download_quality": _choice(merged.get("download_quality"), "download_quality", ("full", "compact")),
            "auto_sync": _bool(merged.get("auto_sync"), "auto_sync"),
            "sync_on_reconnect": _bool(merged.get("sync_on_reconnect"), "sync_on_reconnect"),
        }
    if section == "exports":
        return {
            "export_type": _choice(merged.get("export_type"), "export_type", ("revision", "clean")),
            "page_size": _choice(merged.get("page_size"), "page_size", ("A4", "Letter")),
            "orientation": _choice(merged.get("orientation"), "orientation", ("portrait", "landscape")),
            "include_annotations": _bool(merged.get("include_annotations"), "include_annotations"),
            "include_worked": _bool(merged.get("include_worked"), "include_worked"),
            "include_feedback": _bool(merged.get("include_feedback"), "include_feedback"),
        }
    raise ValueError(f"Unknown settings section {section}")


def normalise_section(section: str) -> str:
    key = SECTION_ALIASES.get(section)
    if not key:
        raise ValueError(f"Unknown settings section {section}")
    return key


def get_preferences(conn: sqlite3.Connection) -> dict[str, Any]:
    stored = get_setting(conn, "atlas_preferences", {}) or {}
    if not isinstance(stored, dict):
        stored = {}
    prefs = _deep_copy(DEFAULT_PREFERENCES)
    for section in SECTIONS:
        raw = stored.get(section)
        if isinstance(raw, dict):
            try:
                prefs[section] = validate_section(section, raw, prefs[section])
            except ValueError:
                # Corrupt or stale stored preferences fall back to safe defaults.
                prefs[section] = _section_defaults(section)
    # Preserve legacy top-level settings on upgrade.
    legacy_minutes = get_setting(conn, "daily_minutes", None)
    if "study_schedule" not in stored and legacy_minutes is not None:
        try:
            prefs["study_schedule"]["default_minutes"] = max(5, min(MAX_DAILY_MINUTES, int(legacy_minutes)))
        except Exception:
            pass
    legacy_theme = get_setting(conn, "theme", None)
    if "appearance" not in stored and legacy_theme in ("light", "dark", "system"):
        prefs["appearance"]["theme"] = legacy_theme
    return prefs


def save_preferences(conn: sqlite3.Connection, prefs: dict[str, Any]) -> dict[str, Any]:
    set_setting(conn, "atlas_preferences", prefs)
    # Keep legacy keys in sync for older clients, tests and the theme provider.
    set_setting(conn, "daily_minutes", prefs["study_schedule"]["default_minutes"])
    set_setting(conn, "theme", prefs["appearance"]["theme"])
    return prefs


def update_preferences(conn: sqlite3.Connection, patch: Any) -> dict[str, Any]:
    if not isinstance(patch, dict):
        raise ValueError("preferences must be an object")
    prefs = get_preferences(conn)
    for raw_section, raw_patch in patch.items():
        section = normalise_section(str(raw_section))
        prefs[section] = validate_section(section, raw_patch, prefs[section])
    return save_preferences(conn, prefs)


def update_section(conn: sqlite3.Connection, section_name: str, patch: Any) -> dict[str, Any]:
    section = normalise_section(section_name)
    prefs = get_preferences(conn)
    prefs[section] = validate_section(section, patch, prefs[section])
    return save_preferences(conn, prefs)


def reset_section(conn: sqlite3.Connection, section_name: str) -> dict[str, Any]:
    section = normalise_section(section_name)
    prefs = get_preferences(conn)
    prefs[section] = _section_defaults(section)
    return save_preferences(conn, prefs)


def set_legacy_daily_minutes(conn: sqlite3.Connection, minutes: Any) -> int:
    value = _int(minutes, "daily_minutes", 5, MAX_DAILY_MINUTES)
    prefs = get_preferences(conn)
    prefs["study_schedule"]["default_minutes"] = value
    save_preferences(conn, prefs)
    return value


def set_legacy_theme(conn: sqlite3.Connection, theme: Any) -> str:
    value = _choice(theme, "theme", ("light", "dark", "system"))
    prefs = get_preferences(conn)
    prefs["appearance"]["theme"] = value
    save_preferences(conn, prefs)
    return value


def daily_target_for_date(conn: sqlite3.Connection, day: date | str) -> dict[str, Any]:
    """Resolve the learner's target for one local date.

    Rest days are explicit (not missing values). A rest day produces no planned tasks,
    while a one-day pause is stored separately in `paused_dates` and never alters this schedule.
    """
    if isinstance(day, str):
        day = date.fromisoformat(day)
    prefs = get_preferences(conn)["study_schedule"]
    key = WEEKDAYS[day.weekday()]
    if key in prefs["rest_days"]:
        return {"weekday": key, "minutes": 0, "rest_day": True, "source": "rest_day", "schedule": prefs}
    weekdays = prefs.get("weekdays") or {}
    if key in weekdays:
        return {"weekday": key, "minutes": int(weekdays[key]), "rest_day": False, "source": "weekday", "schedule": prefs}
    return {"weekday": key, "minutes": int(prefs["default_minutes"]), "rest_day": False, "source": "default", "schedule": prefs}


def public_preferences(conn: sqlite3.Connection) -> dict[str, Any]:
    prefs = get_preferences(conn)
    return {
        "preferences": prefs,
        "sections": SECTIONS,
        "weekdays": WEEKDAY_LABELS,
        "max_daily_minutes": MAX_DAILY_MINUTES,
    }


def json_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)
