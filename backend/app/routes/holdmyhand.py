"""HoldMyHand lessons, sessions, sync, coaching, exports and the Gantt Studio."""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Body, File, HTTPException, Query, UploadFile
from fastapi.responses import Response

from .. import hm_interactive
from .. import holdmyhand as hm
from ..db import get_db
from ..python_runner import run_code

router = APIRouter()


@router.get("/api/holdmyhand/catalog")
def holdmyhand_catalog() -> dict[str, Any]:
    with get_db() as conn:
        return hm.catalog(conn)


@router.get("/api/holdmyhand/lessons/{lesson_id}")
def holdmyhand_lesson(lesson_id: str) -> dict[str, Any]:
    with get_db() as conn:
        lesson = hm.get_lesson(conn, lesson_id)
        if not lesson:
            raise HTTPException(404, "Lesson not found")
        return lesson


@router.post("/api/holdmyhand/sessions")
def holdmyhand_create_session(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        try:
            session = hm.create_session(conn, body)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        return {"session": session}


@router.get("/api/holdmyhand/sessions")
def holdmyhand_list_sessions(lesson_id: str | None = None, limit: int = Query(40, ge=1, le=200)) -> dict[str, Any]:
    with get_db() as conn:
        return {"sessions": hm.list_sessions(conn, lesson_id=lesson_id, limit=limit)}


@router.get("/api/holdmyhand/sessions/{session_id}")
def holdmyhand_get_session(session_id: str) -> dict[str, Any]:
    with get_db() as conn:
        try:
            return {"session": hm.get_session(conn, session_id)}
        except KeyError:
            raise HTTPException(404, "Session not found")


@router.patch("/api/holdmyhand/sessions/{session_id}")
def holdmyhand_update_session(session_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        try:
            return hm.update_session(conn, session_id, body)
        except KeyError:
            raise HTTPException(404, "Session not found")
        except PermissionError as exc:
            raise HTTPException(409, str(exc))
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@router.delete("/api/holdmyhand/sessions/{session_id}")
def holdmyhand_delete_session(session_id: str) -> dict[str, Any]:
    with get_db() as conn:
        try:
            hm.delete_session(conn, session_id)
        except Exception:
            pass
        return {"deleted": session_id}


@router.post("/api/holdmyhand/sessions/{session_id}/submit")
def holdmyhand_submit_session(session_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    with get_db() as conn:
        try:
            return hm.submit_session(conn, session_id, body)
        except KeyError:
            raise HTTPException(404, "Session not found")
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@router.get("/api/holdmyhand/sessions/{session_id}/export")
def holdmyhand_export_session(session_id: str, type: str = "revision") -> Response:
    if type not in ("revision", "clean"):
        raise HTTPException(400, "type must be revision or clean")
    with get_db() as conn:
        try:
            pdf = hm.export_session_pdf(conn, session_id, type)
            session = hm.get_session(conn, session_id)
        except KeyError:
            raise HTTPException(404, "Session not found")
        except ValueError as exc:
            raise HTTPException(400, str(exc))
    filename = f"atlas-holdmyhand-{session.get('lesson_id', 'lesson')}-{type}.pdf"
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/api/holdmyhand/sessions/{session_id}/annotations")
def holdmyhand_list_annotations(session_id: str) -> dict[str, Any]:
    with get_db() as conn:
        try:
            return {"annotations": hm.list_annotations(conn, session_id)}
        except KeyError:
            raise HTTPException(404, "Session not found")


@router.put("/api/holdmyhand/sessions/{session_id}/annotations")
def holdmyhand_save_annotations(session_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    annotations = body.get("annotations")
    if not isinstance(annotations, list):
        raise HTTPException(400, "annotations must be a list")
    with get_db() as conn:
        try:
            saved = hm.save_annotations(conn, session_id, annotations)
        except KeyError:
            raise HTTPException(404, "Session not found")
        except PermissionError as exc:
            raise HTTPException(409, str(exc))
        return {"annotations": saved}


@router.post("/api/holdmyhand/mark-viewed")
def holdmyhand_mark_viewed(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    lesson_id = str(body.get("lesson_id") or "")
    if not lesson_id:
        raise HTTPException(400, "lesson_id required")
    with get_db() as conn:
        hm.mark_viewed(conn, lesson_id, str(body.get("activity_id") or ""))
        return hm.get_progress_for(conn, lesson_id)


@router.get("/api/holdmyhand/progress")
def holdmyhand_progress(lesson_id: str | None = None) -> dict[str, Any]:
    with get_db() as conn:
        return hm.get_progress_for(conn, lesson_id)


@router.post("/api/holdmyhand/check")
def holdmyhand_check(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """Instant deterministic feedback for Guided practice; never records an attempt."""
    lesson_id = str(body.get("lesson_id") or "")
    activity_id = str(body.get("activity_id") or "")
    with get_db() as conn:
        lesson = hm.get_lesson(conn, lesson_id)
        if not lesson:
            raise HTTPException(404, "Lesson not found")
        activity = next((a for a in lesson["activities"] if a["id"] == activity_id), None)
        if not activity:
            raise HTTPException(404, "Activity not found")
        state = body.get("state") if isinstance(body.get("state"), dict) else {}
        answer = body.get("answer")
        if answer is not None:
            state = {**state, "answers": {**(state.get("answers") or {}), activity_id: answer}}
        mode = str(body.get("mode") or "guided")
        if mode == "exam" and not body.get("submitted"):
            raise HTTPException(403, "Checks and coaching are withheld in Exam mode until submission.")
        result = hm.evaluate_activity(lesson, activity, state, mode)
        result["recorded"] = False
        result["kind"] = "instant_check"
        return result


@router.post("/api/holdmyhand/coach")
def holdmyhand_coach(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        try:
            return hm.coach(conn, body)
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@router.post("/api/holdmyhand/sync")
def holdmyhand_sync(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    with get_db() as conn:
        return hm.sync(conn, body)


@router.get("/api/holdmyhand/sync")
def holdmyhand_sync_snapshot(device_id: str = "") -> dict[str, Any]:
    with get_db() as conn:
        return hm.sync_snapshot(conn, device_id)


@router.get("/api/holdmyhand/conflicts")
def holdmyhand_conflicts() -> dict[str, Any]:
    with get_db() as conn:
        return {"conflicts": hm.list_conflicts(conn)}


@router.post("/api/holdmyhand/conflicts/{conflict_id}/resolve")
def holdmyhand_resolve_conflict(conflict_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    resolution = str(body.get("resolution") or "")
    with get_db() as conn:
        try:
            return hm.resolve_conflict(conn, conflict_id, resolution)
        except KeyError:
            raise HTTPException(404, "Conflict not found")
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@router.post("/api/holdmyhand/python/run")
def holdmyhand_python_run(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    code = str(body.get("code", ""))
    stdin_text = str(body.get("stdin", "") or "")
    return run_code(code, stdin_text)


def _interactive_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except hm_interactive.InteractiveError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail())


@router.get("/api/holdmyhand/python/interactive/capability")
def holdmyhand_python_interactive_capability() -> dict[str, Any]:
    return hm_interactive.capability()


@router.post("/api/holdmyhand/python/interactive")
def holdmyhand_python_interactive_start(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    return _interactive_call(hm_interactive.start_run, body)


@router.get("/api/holdmyhand/python/interactive/{run_id}")
def holdmyhand_python_interactive_poll(run_id: str, owner: str = "local", after: int = 0, wait_ms: int = 8000) -> dict[str, Any]:
    return _interactive_call(hm_interactive.poll_run, run_id, owner, after, wait_ms)


@router.post("/api/holdmyhand/python/interactive/{run_id}/input")
def holdmyhand_python_interactive_input(run_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    return _interactive_call(hm_interactive.send_input, run_id, body)


@router.post("/api/holdmyhand/python/interactive/{run_id}/stop")
def holdmyhand_python_interactive_stop(run_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _interactive_call(hm_interactive.stop_run, run_id, body)


@router.post("/api/holdmyhand/gantt/compute")
def holdmyhand_gantt_compute(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    try:
        return hm.compute_gantt(body)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/api/holdmyhand/gantt/export")
def holdmyhand_gantt_export(kind: str = "gantt", body: dict[str, Any] = Body(...)) -> Response:
    if kind not in ("gantt", "resources", "cost"):
        raise HTTPException(400, "kind must be gantt, resources or cost")
    try:
        computed = hm.compute_gantt(body)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    pdf = hm.export_gantt(computed, kind)
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="atlas-{kind}.pdf"'})


@router.post("/api/holdmyhand/gantt/import")
async def holdmyhand_gantt_import(file: UploadFile = File(...)) -> dict[str, Any]:
    from ..gantt_io import import_gantt_file
    data = await file.read()
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(400, "Project file too large (max 25 MB)")
    try:
        project = import_gantt_file(data, file.filename or "imported")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(400, f"Could not import project file ({type(exc).__name__}: {exc})")
    try:
        computed = hm.compute_gantt(project)
    except ValueError as exc:
        raise HTTPException(400, f"Imported project has invalid scheduling data: {exc}")
    return {"project": project, "computed": computed, "format": (project.get("imported") or {}).get("format", "Project")}


@router.post("/api/holdmyhand/gantt/export-xml")
def holdmyhand_gantt_export_xml(body: dict[str, Any] = Body(...)) -> Response:
    from ..gantt_io import export_project_xml
    try:
        computed = hm.compute_gantt(body)
        project = body.get("project") if isinstance(body.get("project"), dict) else body
        xml_bytes = export_project_xml(project, computed)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    filename = re.sub(r"[^a-z0-9_-]+", "-", str(computed.get("name") or "atlas-project").lower()).strip("-")[:50] or "atlas-project"
    return Response(content=xml_bytes, media_type="application/xml", headers={"Content-Disposition": f'attachment; filename="{filename}.xml"'})


@router.post("/api/holdmyhand/downloads")
def holdmyhand_register_download(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    with get_db() as conn:
        try:
            return hm.register_download(conn, body)
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@router.get("/api/holdmyhand/downloads")
def holdmyhand_downloads() -> dict[str, Any]:
    with get_db() as conn:
        return {"downloads": hm.list_downloads(conn)}
