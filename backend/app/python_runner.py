from __future__ import annotations

import ast
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from .graders import _band_for, _summary_from_checks, _check

RUN_TIMEOUT_SECONDS = 3.0
MAX_OUTPUT_CHARS = 20_000


BOOTSTRAP = Path(__file__).with_name("sandbox_boot.py")


def _read_capped(fh, limit: int = MAX_OUTPUT_CHARS) -> str:
    fh.seek(0)
    # UTF-8 uses at most 4 bytes per character; trim to the character limit after decoding.
    return fh.read(limit * 4).decode("utf-8", errors="replace")[:limit]


def _run_process(code: str, stdin_text: str, cwd: str, timeout: float = RUN_TIMEOUT_SECONDS) -> dict[str, Any]:
    script = Path(cwd) / "main.py"
    script.write_text(code, encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": cwd,
        "TMPDIR": cwd,
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "LANG": "en_GB.UTF-8",
        "ATLAS_RUN_CPU_SECONDS": str(int(timeout) + 2),
    }
    if os.name == "nt":
        # Python needs the Windows system directory even in an isolated child environment.
        env.update({k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ})
        env.update(TEMP=cwd, TMP=cwd)
    started = time.monotonic()
    # Output goes to files outside the run folder (not pipes), so a print loop cannot fill the
    # server's memory: the child's file-size limit caps them and only the first part is read back.
    with tempfile.TemporaryDirectory(prefix="atlas_out_") as out_dir, \
            open(Path(out_dir) / "stdout", "w+b") as out_f, open(Path(out_dir) / "stderr", "w+b") as err_f:
        proc = subprocess.Popen(
            [sys.executable, "-I", str(BOOTSTRAP)],
            cwd=cwd,
            stdin=subprocess.PIPE,
            stdout=out_f,
            stderr=err_f,
            env=env,
            start_new_session=os.name != "nt",
        )
        timed_out = False
        try:
            proc.communicate(input=stdin_text.encode("utf-8"), timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                proc.kill()
            proc.wait()
        stdout = _read_capped(out_f)
        stderr = _read_capped(err_f)
    elapsed = round(time.monotonic() - started, 3)
    return {
        "stdout": stdout, "stderr": stderr, "exit_code": proc.returncode,
        "timed_out": timed_out, "elapsed": elapsed,
    }


def run_code(code: str, stdin_text: str = "") -> dict[str, Any]:
    code = code or ""
    if len(code) > 80_000:
        return {"stdout": "", "stderr": "Code is too long (max 80,000 characters).", "exit_code": 1, "timed_out": False, "elapsed": 0}
    with tempfile.TemporaryDirectory(prefix="atlas_run_") as tmp:
        result = _run_process(code, stdin_text or "", tmp)
    return result


def _custom_static(code: str, name: str) -> bool:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    if name == "single_chain":
        # Count top-level if chains whose condition involves area or band-like numbers.
        chains = 0
        for node in tree.body:
            if isinstance(node, ast.If):
                segment = ast.get_source_segment(code, node.test) or ""
                low = segment.lower()
                if "area" in low or re.search(r"\b(15|21|22|29|30|39|40)\b", segment):
                    chains += 1
        return chains == 1
    if name == "prompt_in_loop":
        for node in ast.walk(tree):
            if isinstance(node, ast.While):
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        func = sub.func
                        fname = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else "")
                        if fname == "input":
                            return True
        return False
    return False


def _eval_runs(code: str, test: dict[str, Any]) -> tuple[bool, list[str]]:
    problems: list[str] = []
    runs = test.get("runs") or [{"stdin": test.get("stdin", "")}]
    with tempfile.TemporaryDirectory(prefix="atlas_test_") as tmp:
        for idx, run in enumerate(runs, 1):
            run_code_text = (((run.get("prelude") or test.get("prelude") or "") + "\n" + code) if (run.get("prelude") or test.get("prelude")) else code)
            res = _run_process(run_code_text, run.get("stdin", ""), tmp)
            label = f"run {idx}: " if len(runs) > 1 else ""
            if res["timed_out"]:
                problems.append(f"{label}timed out after {RUN_TIMEOUT_SECONDS:.0f}s (possible infinite loop waiting for input).")
                continue
            if res["exit_code"] != 0:
                err_last = (res["stderr"] or "").strip().splitlines()[-1:] or ["non-zero exit"]
                problems.append(f"{label}crashed with exit code {res['exit_code']} — {err_last[0][:180]}")
                continue
            out = res["stdout"]
            for needle in run.get("stdout_contains", []):
                if needle.lower() not in out.lower():
                    problems.append(f"{label}expected output to contain “{needle}”.")
            for pattern in run.get("stdout_regex", []):
                if not re.search(pattern, out, re.I):
                    problems.append(f"{label}output didn’t match pattern /{pattern}/.")
            for bad in run.get("stdout_forbidden", []):
                if bad.lower() in out.lower():
                    problems.append(f"{label}output should not contain “{bad}”.")
            count_rule = run.get("stdout_count")
            if count_rule:
                pattern = count_rule.get("pattern", "")
                n = len(re.findall(pattern, out, re.I))
                if "min" in count_rule and n < count_rule["min"]:
                    problems.append(f"{label}expected /{pattern}/ at least {count_rule['min']} time(s), found {n}.")
                if "max" in count_rule and n > count_rule["max"]:
                    problems.append(f"{label}expected /{pattern}/ at most {count_rule['max']} time(s), found {n}.")
        for file_rule in test.get("files", []):
            rel = file_rule.get("path", "")
            if not rel or ".." in Path(rel).parts or Path(rel).is_absolute():
                continue
            fpath = (Path(tmp) / rel).resolve()
            if not str(fpath).startswith(str(Path(tmp).resolve())):
                continue
            if not fpath.exists():
                problems.append(f"expected file “{rel}” was not created.")
                continue
            content = fpath.read_text(encoding="utf-8", errors="replace")
            content_norm = content.replace(",", "")
            for needle in file_rule.get("contains", []):
                if str(needle).replace(",", "").lower() not in content_norm.lower():
                    problems.append(f"“{rel}” should contain “{needle}”.")
    return len(problems) == 0, problems[:6]


def grade_python(scenario: dict[str, Any], code: str) -> dict[str, Any]:
    code = code or ""
    checks: list[dict[str, Any]] = []
    test_results: list[dict[str, Any]] = []
    if code.strip():
        for test in scenario.get("tests", []):
            passed, problems = _eval_runs(code, test)
            test_results.append({"name": test["name"], "passed": passed, "problems": problems})
            checks.append(_check(
                f"test:{test['name']}", f"Run: {test['name']}", 1.0 if passed else 0.0, 1.0,
                "Fix the failing behaviour shown in the details, then run Check again.",
                "Passed." if passed else " ".join(problems[:2]),
            ))
        syntax_ok = True
        try:
            ast.parse(code)
        except SyntaxError as exc:
            syntax_ok = False
            test_results.append({"name": "Syntax check", "passed": False, "problems": [f"SyntaxError on line {exc.lineno}: {exc.msg}"]})
        for sc in scenario.get("static_checks", []):
            if sc.get("custom"):
                passed = syntax_ok and _custom_static(code, sc["custom"])
            else:
                pattern = sc.get("pattern", "")
                count = len(re.findall(pattern, code, re.M)) if pattern else 0
                passed = syntax_ok and count >= int(sc.get("min_count", 1))
            checks.append(_check(
                f"static:{sc['id']}", f"Code: {sc['label']}", 1.0 if passed else 0.0, 1.0,
                sc.get("hint", ""), "Found in your code." if passed else sc.get("hint", "Not found in your code."),
            ))
    else:
        for test in scenario.get("tests", []):
            test_results.append({"name": test["name"], "passed": False, "problems": ["No code yet."]})
            checks.append(_check(f"test:{test['name']}", f"Run: {test['name']}", 0.0, 1.0, "Write some code first.", "No code yet."))
        for sc in scenario.get("static_checks", []):
            checks.append(_check(f"static:{sc['id']}", f"Code: {sc['label']}", 0.0, 1.0, sc.get("hint", ""), "No code yet."))

    total = len(checks) or 1
    raw = sum(c["got"] for c in checks) / total * 10
    if not code.strip():
        score = 0
    elif not any(t["passed"] for t in test_results):
        score = 1
    else:
        score = max(1, min(10, int(round(raw))))
    return {
        "score": score, "raw_score": round(raw, 2), "band": _band_for(score), "checks": checks,
        "test_results": test_results,
        "passed": sum(1 for c in checks if c["status"] == "pass"), "total_checks": len(checks),
        "summary": _summary_from_checks(score, checks),
    }
