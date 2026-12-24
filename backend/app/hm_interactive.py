"""Bounded interactive Python sessions for HoldMyHand.

Keeps one isolated child process alive while it waits for learner input. Each
stdin answer is delivered once, prompts (including prompts written without a
newline) arrive promptly through an explicit protocol marker, and every run is
bounded by wall-clock time, idle time, output size and concurrency limits.

This is genuine execution only. It never simulates output and never falls back
to unrestricted execution: if a child cannot be started or a limit is hit, the
caller receives a typed error it can explain in one sentence.
"""
from __future__ import annotations

import codecs
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from typing import Any

MAX_CODE_CHARS = 80_000
MAX_OUTPUT_CHARS = 20_000
DEFAULT_RUNTIME_MS = 30_000
MAX_RUNTIME_MS = 60_000
DEFAULT_IDLE_MS = 120_000
MAX_IDLE_MS = 180_000
MAX_CONCURRENT = 6
MAX_PER_OWNER = 3
FINISHED_TTL_SECONDS = 300
MARKER = "\x1eATLAS_INPUT_REQUEST\x1e"

BOOTSTRAP = r'''
import builtins, json, sys
_MARK = "\x1eATLAS_INPUT_REQUEST\x1e"
def _atlas_input(prompt=""):
    # Marker on stdout keeps output-before-prompt ordering in one pipe.
    sys.stdout.write("\n" + _MARK + json.dumps(str(prompt)) + "\n")
    sys.stdout.flush()
    line = sys.stdin.readline()
    if line == "":
        raise EOFError("EOF when reading a line")
    return line.rstrip("\n").rstrip("\r")
builtins.input = _atlas_input
with open("main.py", encoding="utf-8") as _fh:
    _code = _fh.read()
_g = {"__name__": "__main__", "__file__": "main.py", "__builtins__": builtins}
exec(compile(_code, "main.py", "exec"), _g)
'''


class InteractiveError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status

    def detail(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


class InteractiveRun:
    def __init__(self, run_id: str, owner: str, proc: subprocess.Popen, tmpdir: str, runtime_ms: int, idle_ms: int):
        self.id = run_id
        self.owner = owner
        self.proc = proc
        self.tmpdir = tmpdir
        self.runtime_ms = runtime_ms
        self.idle_ms = idle_ms
        self.started = time.monotonic()
        self.last_activity = self.started
        self.finished_at: float | None = None
        self.events: list[dict[str, Any]] = []
        self.done = False
        self.awaiting_input = False
        self.inputs_supplied: list[str] = []
        self.prompt_count = 0
        self.output_chars = 0
        self.stderr_tail = ""
        self.killed_reason = ""
        self.error_emitted = False
        self.cond = threading.Condition()
        self.lock = threading.Lock()

    # -- event plumbing -----------------------------------------------------
    def push(self, event: dict[str, Any]) -> None:
        with self.cond:
            self.events.append(event)
            if event.get("type") == "input_request":
                self.awaiting_input = True
                self.prompt_count += 1
            elif event.get("type") in ("output", "error"):
                if event.get("type") == "error":
                    self.error_emitted = True
                self.awaiting_input = False
            elif event.get("type") == "completed":
                self.awaiting_input = False
                self.done = True
                self.finished_at = time.monotonic()
            self.cond.notify_all()

    def events_since(self, after: int) -> list[dict[str, Any]]:
        with self.cond:
            return list(self.events[max(0, after):])

    def wait_events(self, after: int, wait_ms: int, *, settle: bool = True) -> list[dict[str, Any]]:
        deadline = time.monotonic() + max(0, wait_ms) / 1000.0
        with self.cond:
            while True:
                if len(self.events) > after and (not settle or self.awaiting_input or self.done):
                    return list(self.events[after:])
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return list(self.events[after:])
                self.cond.wait(timeout=min(0.25, remaining))
                if self.done and len(self.events) >= after:
                    return list(self.events[after:])

    # -- process control ----------------------------------------------------
    def kill(self, reason: str) -> None:
        with self.lock:
            if self.killed_reason:
                return
            self.killed_reason = reason
        try:
            if os.name != "nt":
                os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
            else:
                self.proc.kill()
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass

    def _emit_output(self, text: str) -> bool:
        if not text:
            return True
        with self.cond:
            remaining = MAX_OUTPUT_CHARS - self.output_chars
        if remaining <= 0:
            self.push({"type": "error", "code": "output_limit", "message": "The program produced too much output. Reduce printing and run again."})
            self.kill("output_limit")
            return False
        if len(text) > remaining:
            text = text[:remaining]
        with self.cond:
            self.output_chars += len(text)
        self.push({"type": "output", "text": text})
        if self.output_chars >= MAX_OUTPUT_CHARS:
            self.push({"type": "error", "code": "output_limit", "message": "The program produced too much output. Reduce printing and run again."})
            self.kill("output_limit")
            return False
        return True

    def _handle_stdout_line(self, line: str, next_starts_marker: bool) -> bool:
        if line.startswith(MARKER):
            raw = line[len(MARKER):]
            try:
                prompt = json.loads(raw) if raw else ""
            except Exception:
                prompt = raw
            self.last_activity = time.monotonic()
            self.push({"type": "input_request", "prompt": str(prompt)})
            return True
        if line == "" and next_starts_marker:
            # The leading newline written before an input marker is not program output.
            return True
        return self._emit_output(line + "\n")

    def _stdout_reader(self) -> None:
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        buffer = ""
        try:
            fd = self.proc.stdout.fileno() if self.proc.stdout else -1
            while fd >= 0:
                chunk = os.read(fd, 4096)
                if not chunk:
                    break
                self.last_activity = time.monotonic()
                buffer += decoder.decode(chunk)
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if not self._handle_stdout_line(line, buffer.startswith(MARKER)):
                        return
            buffer += decoder.decode(b"", final=True)
            if buffer:
                if buffer.startswith(MARKER):
                    self._handle_stdout_line(buffer, False)
                else:
                    self._emit_output(buffer)
        except Exception:
            pass

    def _stderr_reader(self) -> None:
        try:
            fd = self.proc.stderr.fileno() if self.proc.stderr else -1
            while fd >= 0:
                chunk = os.read(fd, 4096)
                if not chunk:
                    break
                text = chunk.decode("utf-8", errors="replace")
                if text.strip():
                    self.last_activity = time.monotonic()
                    self.stderr_tail = (self.stderr_tail + text)[-4000:]
        except Exception:
            pass

    def _watchdog(self) -> None:
        while True:
            time.sleep(0.05)
            now = time.monotonic()
            if self.done:
                return
            if self.proc.poll() is not None:
                return
            if (now - self.started) * 1000 > self.runtime_ms:
                self.push({"type": "error", "code": "timeout", "message": "Execution stopped after the time limit. Your draft is preserved."})
                self.kill("timeout")
                return
            if self.awaiting_input and (now - self.last_activity) * 1000 > self.idle_ms:
                self.push({"type": "error", "code": "timeout", "message": "The program was waiting for input for too long and was stopped."})
                self.kill("idle_timeout")
                return

    def _watcher(self) -> None:
        t_out = threading.Thread(target=self._stdout_reader, daemon=True)
        t_err = threading.Thread(target=self._stderr_reader, daemon=True)
        t_out.start()
        t_err.start()
        self.proc.wait()
        t_out.join(timeout=2)
        t_err.join(timeout=2)
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except Exception:
            pass
        elapsed_ms = int(round((time.monotonic() - self.started) * 1000))
        exit_code = self.proc.returncode if self.proc.returncode is not None else -1
        if self.killed_reason and not self.error_emitted and self.killed_reason not in ("stopped", "output_limit"):
            if self.killed_reason == "timeout":
                self.push({"type": "error", "code": "timeout", "message": "Execution stopped after the time limit. Your draft is preserved."})
            elif self.killed_reason == "idle_timeout":
                self.push({"type": "error", "code": "timeout", "message": "The program was waiting for input for too long and was stopped."})
        elif exit_code != 0 and not self.killed_reason and not self.error_emitted:
            tail = (self.stderr_tail or "").strip().splitlines()
            message = tail[-1][:300] if tail else f"The program exited with code {exit_code}."
            self.push({"type": "error", "code": "runtime_error", "message": message})
        self.push({"type": "completed", "exit_code": exit_code, "elapsed_ms": elapsed_ms, "observed": True})
        # Keep a short grace period for in-flight readers before removing files.
        try:
            shutil.rmtree(self.tmpdir, ignore_errors=True)
        except Exception:
            pass


_runs: dict[str, InteractiveRun] = {}
_registry_lock = threading.Lock()


def capability() -> dict[str, Any]:
    return {
        "available": True,
        "mode": "server",
        "reason": "",
        "limits": {
            "max_runtime_ms": MAX_RUNTIME_MS,
            "default_runtime_ms": DEFAULT_RUNTIME_MS,
            "idle_timeout_ms": DEFAULT_IDLE_MS,
            "max_output_chars": MAX_OUTPUT_CHARS,
            "max_concurrent": MAX_CONCURRENT,
            "max_per_owner": MAX_PER_OWNER,
            "max_code_chars": MAX_CODE_CHARS,
        },
    }


def _reap(now: float | None = None) -> None:
    now = now or time.monotonic()
    with _registry_lock:
        stale = []
        for rid, run in _runs.items():
            if run.done and run.finished_at is not None and now - run.finished_at > FINISHED_TTL_SECONDS:
                stale.append(rid)
            elif not run.done and (now - run.started) * 1000 > run.runtime_ms + 10_000:
                run.kill("timeout")
                stale.append(rid)
        for rid in stale:
            _runs.pop(rid, None)


def _get(run_id: str, owner: str) -> InteractiveRun:
    _reap()
    with _registry_lock:
        run = _runs.get(run_id)
    if not run:
        raise InteractiveError("not_found", "That interactive run no longer exists. Start a new run.", 404)
    if run.owner != owner:
        raise InteractiveError("forbidden", "That interactive run belongs to a different session.", 403)
    return run


def start_run(body: dict[str, Any]) -> dict[str, Any]:
    _reap()
    code = str(body.get("code") or "")
    owner = str(body.get("owner") or "local")[:120]
    if len(code) > MAX_CODE_CHARS:
        raise InteractiveError("code_too_long", "Code is too long for an interactive run (max 80,000 characters).", 400)
    try:
        runtime_ms = int(body.get("timeout_ms") or DEFAULT_RUNTIME_MS)
    except Exception:
        runtime_ms = DEFAULT_RUNTIME_MS
    runtime_ms = max(1000, min(MAX_RUNTIME_MS, runtime_ms))
    idle_ms = DEFAULT_IDLE_MS
    with _registry_lock:
        active = [r for r in _runs.values() if not r.done]
        if len(active) >= MAX_CONCURRENT:
            raise InteractiveError("limit_concurrency", "Too many interactive runs are active. Stop one or wait for it to finish.", 429)
        if sum(1 for r in active if r.owner == owner) >= MAX_PER_OWNER:
            raise InteractiveError("limit_concurrency", "Too many interactive runs are active for this session. Stop one first.", 429)

    tmpdir = tempfile.mkdtemp(prefix="atlas_interactive_")
    run_id = f"ir_{uuid.uuid4().hex[:12]}"
    try:
        with open(os.path.join(tmpdir, "main.py"), "w", encoding="utf-8") as fh:
            fh.write(code)
        with open(os.path.join(tmpdir, "_bootstrap.py"), "w", encoding="utf-8") as fh:
            fh.write(BOOTSTRAP)
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": tmpdir,
            "TMPDIR": tmpdir,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "LANG": "en_GB.UTF-8",
        }
        if os.name == "nt":
            env.update({k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ})
            env.update(TEMP=tmpdir, TMP=tmpdir)
        proc = subprocess.Popen(
            [sys.executable, "-I", "_bootstrap.py"],
            cwd=tmpdir,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            bufsize=0,
            start_new_session=os.name != "nt",
        )
    except Exception as exc:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise InteractiveError("unavailable", f"Interactive Python could not start ({type(exc).__name__}).", 503)

    run = InteractiveRun(run_id, owner, proc, tmpdir, runtime_ms, idle_ms)
    with _registry_lock:
        _runs[run_id] = run
    threading.Thread(target=run._watcher, daemon=True).start()
    threading.Thread(target=run._watchdog, daemon=True).start()
    wait_ms = int(body.get("wait_ms") or 1200)
    events = run.wait_events(0, min(5000, max(0, wait_ms)))
    return {"run_id": run_id, "events": events, "done": run.done, "seq": len(events)}


def poll_run(run_id: str, owner: str, after: int = 0, wait_ms: int = 8000) -> dict[str, Any]:
    run = _get(run_id, owner)
    after = max(0, min(after, len(run.events)))
    events = run.wait_events(after, max(0, min(15_000, wait_ms)))
    return {"run_id": run.id, "events": events, "done": run.done, "seq": after + len(events)}


def send_input(run_id: str, body: dict[str, Any]) -> dict[str, Any]:
    owner = str(body.get("owner") or "local")[:120]
    run = _get(run_id, owner)
    text = body.get("text")
    if text is None:
        raise InteractiveError("bad_request", "An answer is required.", 400)
    text = str(text)[:4000]
    with run.cond:
        if run.done:
            raise InteractiveError("already_finished", "The program has already finished.", 409)
        if not run.awaiting_input:
            raise InteractiveError("not_waiting_for_input", "The program is not waiting for input yet.", 409)
        if run.proc.stdin is None:
            raise InteractiveError("already_finished", "The program is no longer accepting input.", 409)
        try:
            run.proc.stdin.write((text + "\n").encode("utf-8"))
            run.proc.stdin.flush()
        except Exception:
            raise InteractiveError("already_finished", "The program is no longer accepting input.", 409)
        run.awaiting_input = False
        run.inputs_supplied.append(text)
        run.last_activity = time.monotonic()
        after = len(run.events)
    wait_ms = int(body.get("wait_ms") or 8000)
    events = run.wait_events(after, max(0, min(15_000, wait_ms)))
    return {"run_id": run.id, "events": events, "done": run.done, "seq": after + len(events)}


def stop_run(run_id: str, body: dict[str, Any]) -> dict[str, Any]:
    owner = str(body.get("owner") or "local")[:120]
    run = _get(run_id, owner)
    if not run.done:
        run.kill("stopped")
    return {"stopped": True, "run_id": run.id}


def shutdown_all() -> None:
    with _registry_lock:
        runs = list(_runs.values())
    for run in runs:
        if not run.done:
            run.kill("stopped")
