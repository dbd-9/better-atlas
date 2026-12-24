"""Validation for HoldMyHand lesson packs.

Checks stable ids, requirement/annotation links, deterministic frame coverage
and teaching order (no required edge may appear only after END). Used by tests
and available for diagnosing authored or generated packs.
"""
from __future__ import annotations

from typing import Any

PAUSE_FOR = {"prediction", "input", "retry", "output"}
FLOW_TYPES = {"start", "end", "input", "output", "process", "decision", "terminator"}
GANTT_STAGES = [
    "brief", "calendar", "task", "effort", "resource", "duration",
    "assignment_cost", "dependency", "schedule", "milestone", "summary", "conflict", "report",
]


def _in01(v: Any) -> bool:
    return isinstance(v, (int, float)) and 0 <= float(v) <= 1.0001


def validate_lesson(lesson: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    lid = lesson.get("id", "?")
    def err(msg: str) -> None:
        errors.append(f"{lid}: {msg}")

    if not lesson.get("lesson_version"):
        err("missing lesson_version")
    if not lesson.get("pack_version"):
        err("missing pack_version")
    if not lesson.get("family_id"):
        err("missing family_id")
    acts = lesson.get("activities") or []
    act_ids = [a.get("id") for a in acts]
    if len(set(act_ids)) != len(act_ids):
        err("duplicate activity ids")
    act_set = set(act_ids)

    reqs = lesson.get("requirements") or []
    req_ids = [r.get("id") for r in reqs]
    if len(set(req_ids)) != len(req_ids):
        err("duplicate requirement ids")
    req_set = set(req_ids)
    for r in reqs:
        rid = r.get("id") or "?"
        if not str(rid).startswith("req-"):
            err(f"requirement {rid} id should start with req-")
        if not r.get("title") or not r.get("quote"):
            err(f"requirement {rid} needs title and quote")
        if not isinstance(r.get("page"), int) or int(r["page"]) < 1:
            err(f"requirement {rid} needs a one-based page")
        for aid in r.get("activity_ids") or []:
            if aid not in act_set:
                err(f"requirement {rid} references unknown activity {aid}")
        if not r.get("activity_ids"):
            err(f"requirement {rid} has no activity_ids")
        for ann_id in r.get("annotation_ids") or []:
            if ann_id not in {a.get("id") for a in lesson.get("annotations") or []}:
                err(f"requirement {rid} references missing annotation {ann_id}")

    anns = lesson.get("annotations") or []
    ann_ids = [a.get("id") for a in anns]
    if len(set(ann_ids)) != len(ann_ids):
        err("duplicate annotation ids")
    ann_set = set(ann_ids)
    for a in anns:
        aid = a.get("id") or "?"
        if not isinstance(a.get("page"), int) or int(a["page"]) < 1:
            err(f"annotation {aid} needs a one-based page")
        if not a.get("quote") or not a.get("label"):
            err(f"annotation {aid} needs quote and label")
        rect = a.get("rect") or {}
        for key in ("x", "y", "w", "h"):
            if key not in rect:
                err(f"annotation {aid} rect missing {key}")
        if not (_in01(rect.get("x")) and _in01(rect.get("y")) and _in01(rect.get("w")) and _in01(rect.get("h"))):
            err(f"annotation {aid} rect is not normalized")
        elif float(rect["x"]) + float(rect["w"]) > 1.001 or float(rect["y"]) + float(rect["h"]) > 1.001:
            err(f"annotation {aid} rect exceeds the page")
        for r in a.get("rects") or []:
            if not all(_in01(r.get(k)) for k in ("x", "y", "w", "h")) or r["x"] + r["w"] > 1.001 or r["y"] + r["h"] > 1.001:
                err(f"annotation {aid} has an out-of-page line rect")
        if a.get("activity_id") not in act_set:
            err(f"annotation {aid} activity_id {a.get('activity_id')} unknown")
        for aid2 in a.get("activity_ids") or []:
            if aid2 not in act_set:
                err(f"annotation {aid2 and aid} references unknown activity {aid2}")
        if a.get("activity_id") and a.get("activity_ids") and a["activity_id"] not in a["activity_ids"]:
            err(f"annotation {aid} activity_ids omits its primary activity_id")
        for rid in a.get("requirement_ids") or []:
            if rid not in req_set:
                err(f"annotation {aid} references unknown requirement {rid}")
        if lesson.get("source_kind") == "original" and not (a.get("requirement_ids") or []):
            err(f"annotation {aid} has no requirement_ids")
        anchor = a.get("anchor")
        if lesson.get("source_kind") == "original":
            if not isinstance(anchor, dict) or not anchor.get("quote"):
                err(f"annotation {aid} needs a text anchor quote")
            elif anchor.get("page") not in (None, a.get("page")):
                err(f"annotation {aid} anchor page disagrees with annotation page")

    for r in reqs:
        if lesson.get("source_kind") == "original":
            for ann_id in r.get("annotation_ids") or []:
                if ann_id not in ann_set:
                    err(f"requirement {r['id']} annotation {ann_id} missing")

    for act in acts:
        aid = act.get("id") or "?"
        tool = act.get("tool")
        steps = act.get("steps") or []
        if not steps:
            err(f"activity {aid} has no steps")
            continue
        step_ids = [s.get("id") for s in steps]
        if len(set(step_ids)) != len(step_ids):
            err(f"activity {aid} has duplicate step ids")
        goals = [str(s.get("goal") or "").strip() for s in steps]
        if any(not g for g in goals):
            err(f"activity {aid} has a step without a goal")
        if len(set(goals)) != len(goals):
            err(f"activity {aid} repeats an identical goal")
        for s in steps:
            sid = s.get("id") or "?"
            import re as _re
            if not _re.match(r"^[a-z][a-z0-9]*-[a-z]+-\d+$", str(sid)):
                err(f"step {sid} id is not namespaced as <prefix>-<tool>-<number>")
            ev = s.get("evidence") or {}
            if ev.get("page") in (None, "") or not ev.get("quote"):
                err(f"step {sid} evidence needs a page and quote")
            if not s.get("title") or not s.get("why"):
                err(f"step {sid} needs title and why")
            for key in ("starting_point", "demonstration", "prediction", "result", "depth", "hints", "error_recovery"):
                if key not in s:
                    err(f"step {sid} missing legacy field {key}")
            if s.get("pause_for") and s["pause_for"] not in PAUSE_FOR:
                err(f"step {sid} has invalid pause_for {s['pause_for']}")
            for rid in s.get("requirement_ids") or []:
                if rid not in req_set:
                    err(f"step {sid} references unknown requirement {rid}")
            frame = s.get("frame")
            if not isinstance(frame, dict):
                err(f"step {sid} has no frame")
        if lesson.get("source_kind") == "original":
            for s in steps:
                for rid in s.get("requirement_ids") or []:
                    req = next((r for r in reqs if r["id"] == rid), None)
                    if req and aid in (req.get("activity_ids") or []) and not (req.get("annotation_ids") or []):
                        err(f"step {s['id']} uses {rid} but it has no annotation on {aid}")
                    if req and aid not in (req.get("activity_ids") or []):
                        err(f"step {s['id']} uses {rid} which does not list activity {aid}")

        # Frame validation per tool.
        worked = act.get("worked") or {}
        prev_nodes: set[str] = set()
        prev_edges: set[str] = set()
        prev_py = 0
        prev_pseudo = 0
        prev_rows = 0
        seen_sections: list[str] = []
        seen_stages: list[str] = []
        if tool == "flowchart":
            flow = worked.get("flowchart") or {}
            node_ids = {str(n.get("id")) for n in flow.get("nodes") or []}
            edge_ids = {str(e.get("id")) for e in flow.get("edges") or []}
            all_edges = set(edge_ids)
            end_ids = {str(n.get("id")) for n in flow.get("nodes") or [] if str(n.get("type")).lower() in ("end", "terminator") and "end" in str(n.get("label", "")).lower()}
            if not end_ids:
                end_ids = {str(n.get("id")) for n in flow.get("nodes") or [] if str(n.get("type")).lower() == "end"}
            for n in flow.get("nodes") or []:
                if str(n.get("type")).lower() not in FLOW_TYPES:
                    err(f"activity {aid} node {n.get('id')} has invalid type")
            for e in flow.get("edges") or []:
                if str(e.get("from")) not in node_ids or str(e.get("to")) not in node_ids:
                    err(f"activity {aid} edge {e.get('id')} points to a missing node")
            for s in steps:
                sid = s.get("id"); frame = s.get("frame") or {}
                nodes = set(map(str, frame.get("node_ids") or []))
                edges = set(map(str, frame.get("edge_ids") or []))
                active = set(map(str, frame.get("active_ids") or []))
                unknown_n = nodes - node_ids
                unknown_e = edges - edge_ids
                if unknown_n:
                    err(f"step {sid} frame references unknown nodes {sorted(unknown_n)}")
                if unknown_e:
                    err(f"step {sid} frame references unknown edges {sorted(unknown_e)}")
                if not prev_nodes <= nodes:
                    err(f"step {sid} frame node_ids are not cumulative")
                if not prev_edges <= edges:
                    err(f"step {sid} frame edge_ids are not cumulative")
                if not active <= (nodes | edges):
                    err(f"step {sid} active_ids include hidden ids {sorted(active - (nodes | edges))}")
                active_nodes = active & node_ids
                if not active_nodes <= nodes:
                    err(f"step {sid} active node is not in visible node_ids")
                for eid in sorted(edges - prev_edges):
                    edge = next((e for e in flow.get("edges") or [] if str(e.get("id")) == eid), None)
                    if edge and (str(edge.get("from")) not in nodes or str(edge.get("to")) not in nodes):
                        err(f"step {sid} draws edge {eid} before its branch or destination is visible")
                prev_nodes, prev_edges = nodes, edges
            if prev_nodes != node_ids:
                err(f"activity {aid} final frame does not include every node ({sorted(node_ids - prev_nodes)})")
            if prev_edges != edge_ids:
                err(f"activity {aid} final frame does not include every edge ({sorted(edge_ids - prev_edges)})")
        elif tool == "pseudocode":
            lines = worked.get("pseudocode") or []
            n = len(lines)
            for s in steps:
                sid = s.get("id"); frame = s.get("frame") or {}
                rng = frame.get("pseudocode_lines")
                if not (isinstance(rng, list) and len(rng) == 2 and 1 <= rng[0] <= rng[1] <= n):
                    err(f"step {sid} pseudocode_lines out of range {rng} for {n} lines")
                until = frame.get("pseudocode_until")
                if not isinstance(until, int) or not (1 <= until <= n):
                    err(f"step {sid} pseudocode_until out of range {until}")
                elif rng and rng[1] > until:
                    err(f"step {sid} reveals lines after pseudocode_until")
                if isinstance(until, int) and until < prev_pseudo:
                    err(f"step {sid} pseudocode_until is not monotonic")
                if isinstance(until, int):
                    prev_pseudo = until
            if prev_pseudo != n:
                err(f"activity {aid} final frame reveals {prev_pseudo} of {n} pseudocode lines")
        elif tool == "python":
            py = worked.get("python") or {}
            lines = str(py.get("code") or "").splitlines()
            n = len(lines)
            for s in steps:
                sid = s.get("id"); frame = s.get("frame") or {}
                rng = frame.get("python_lines")
                if not (isinstance(rng, list) and len(rng) == 2 and 1 <= rng[0] <= rng[1] <= n):
                    err(f"step {sid} python_lines out of range {rng} for {n} lines")
                until = frame.get("python_until")
                if not isinstance(until, int) or not (1 <= until <= n):
                    err(f"step {sid} python_until out of range {until}")
                elif rng and rng[1] > until:
                    err(f"step {sid} reveals lines after python_until")
                if isinstance(until, int) and until < prev_py:
                    err(f"step {sid} python_until is not monotonic")
                if isinstance(until, int):
                    prev_py = until
            if prev_py != n:
                err(f"activity {aid} final frame reveals {prev_py} of {n} Python lines")
        elif tool == "testplan":
            rows = worked.get("rows") or []
            for s in steps:
                sid = s.get("id"); ts = (s.get("frame") or {}).get("tool_state") or {}
                vis = ts.get("rows_visible")
                if not isinstance(vis, int) or vis < 0 or vis > len(rows):
                    err(f"step {sid} rows_visible out of range {vis}")
                elif vis < prev_rows:
                    err(f"step {sid} rows_visible is not monotonic")
                else:
                    prev_rows = vis
                if not ts.get("focus"):
                    err(f"step {sid} test plan frame needs a focus")
            if prev_rows != len(rows):
                err(f"activity {aid} final frame shows {prev_rows} of {len(rows)} test rows")
        elif tool == "evaluation":
            for s in steps:
                sid = s.get("id"); ts = (s.get("frame") or {}).get("tool_state") or {}
                sec = ts.get("section")
                if not sec:
                    err(f"step {sid} evaluation frame needs a section")
                elif sec in seen_sections:
                    err(f"step {sid} repeats evaluation section {sec}")
                else:
                    seen_sections.append(sec)
            if set(seen_sections) != {"requirements", "quality", "conventions", "changes", "limitations"}:
                err(f"activity {aid} evaluation sections incomplete: {seen_sections}")
        elif tool == "gantt":
            for s in steps:
                sid = s.get("id"); ts = (s.get("frame") or {}).get("tool_state") or {}
                stage = ts.get("stage")
                if stage not in GANTT_STAGES:
                    err(f"step {sid} gantt frame has unknown stage {stage}")
                elif stage in seen_stages:
                    err(f"step {sid} repeats gantt stage {stage}")
                else:
                    seen_stages.append(stage)
            if seen_stages and seen_stages != [st for st in GANTT_STAGES if st in seen_stages]:
                err(f"activity {aid} gantt stages are out of order: {seen_stages}")
            if seen_stages and seen_stages != GANTT_STAGES:
                err(f"activity {aid} gantt stages incomplete: missing {sorted(set(GANTT_STAGES) - set(seen_stages))}")
        else:
            for s in steps:
                ts = (s.get("frame") or {}).get("tool_state") or {}
                if not ts.get("section"):
                    err(f"step {s.get('id')} {tool} frame needs a tool_state section")
    return errors
