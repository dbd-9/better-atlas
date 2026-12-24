"""Bounded interactive Python execution — genuine prompts, inputs and cleanup."""
from __future__ import annotations

import time

from app import hm_interactive as hi

TYPING_PROGRAM = '''import time
first = input("Enter first name: ")
last = input("Enter last name: ")
while True:
    raw = input("Enter number of characters (5-15): ")
    try:
        n = int(raw)
    except ValueError:
        print("Invalid response. Enter a whole number from 5 to 15.")
        continue
    if 5 <= n <= 15:
        break
    print("Invalid response. Enter a whole number from 5 to 15.")
target = "ABCDE"[:n]
print("Type these characters:")
print(target)
start = time.perf_counter()
attempt = input("Start typing: ")
stop = time.perf_counter()
correct = sum(1 for i in range(len(target)) if i < len(attempt) and attempt[i] == target[i])
print(f"Name: {first} {last}")
print(f"Time taken: {stop - start:.2f} seconds")
print(f"Correct characters: {correct} of {n}")
'''


def _drain(client, run_id: str, owner: str, after: int, wait_ms: int = 4000) -> dict:
    r = client.get(f"/api/holdmyhand/python/interactive/{run_id}?owner={owner}&after={after}&wait_ms={wait_ms}")
    assert r.status_code == 200, r.text
    return r.json()


def test_capability_reports_server_mode_and_limits(client):
    r = client.get("/api/holdmyhand/python/interactive/capability")
    assert r.status_code == 200
    data = r.json()
    assert data["available"] is True and data["mode"] == "server"
    assert data["limits"]["max_output_chars"] == hi.MAX_OUTPUT_CHARS
    assert data["limits"]["max_runtime_ms"] == hi.MAX_RUNTIME_MS


def test_retry_example_prompt_order_delayed_input_and_observed_completion(client):
    r = client.post("/api/holdmyhand/python/interactive", json={"code": TYPING_PROGRAM, "owner": "pytest-retry"})
    assert r.status_code == 200, r.text
    start = r.json()
    run_id = start["run_id"]
    seq = start["seq"]
    assert start["events"] == [{"type": "input_request", "prompt": "Enter first name: "}]

    r = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-retry", "text": "Ada", "wait_ms": 4000})
    assert r.status_code == 200
    body = r.json(); seq = body["seq"]
    assert body["events"] == [{"type": "input_request", "prompt": "Enter last name: "}]

    r = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-retry", "text": "Lovelace", "wait_ms": 4000})
    body = r.json(); seq = body["seq"]
    assert body["events"] == [{"type": "input_request", "prompt": "Enter number of characters (5-15): "}]

    # Deliberately delayed learner answers: 4 is rejected, then the count prompt repeats.
    time.sleep(0.25)
    r = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-retry", "text": "4", "wait_ms": 4000})
    body = r.json(); seq = body["seq"]
    types = [e["type"] for e in body["events"]]
    assert types == ["output", "input_request"], body["events"]
    assert "Invalid response" in body["events"][0]["text"]
    assert body["events"][1]["prompt"] == "Enter number of characters (5-15): "
    assert body["done"] is False

    time.sleep(0.3)
    r = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-retry", "text": "5", "wait_ms": 4000})
    body = r.json(); seq = body["seq"]
    out = "".join(e.get("text", "") for e in body["events"] if e["type"] == "output")
    assert "Type these characters:" in out and "\nABCDE\n" in out
    prompt = next(e for e in body["events"] if e["type"] == "input_request")
    assert prompt["prompt"] == "Start typing: "

    time.sleep(0.35)
    r = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-retry", "text": "ABXDY", "wait_ms": 4000})
    body = r.json()
    out = "".join(e.get("text", "") for e in body["events"] if e["type"] == "output")
    assert "Name: Ada Lovelace" in out
    assert "Correct characters: 3 of 5" in out
    assert "Time taken: 0.00 seconds" not in out, "a genuine timed attempt must observe real elapsed time"
    assert body["done"] is True
    completed = next(e for e in body["events"] if e["type"] == "completed")
    assert completed["observed"] is True and completed["exit_code"] == 0 and completed["elapsed_ms"] > 300

    # A completed run keeps its events for a later poll but accepts no more input.
    again = _drain(client, run_id, "pytest-retry", body["seq"], 100)
    assert again["done"] is True and again["events"] == []
    late = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-retry", "text": "x"})
    assert late.status_code == 409 and late.json()["detail"]["code"] == "already_finished"


def test_four_then_four_waits_for_a_third_answer(client):
    r = client.post("/api/holdmyhand/python/interactive", json={"code": TYPING_PROGRAM, "owner": "pytest-44"})
    run_id = r.json()["run_id"]; seq = r.json()["seq"]
    for text, expect_prompt in [("Ada", "Enter last name: "), ("Lovelace", "Enter number of characters (5-15): ")]:
        body = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-44", "text": text}).json()
        seq = body["seq"]
        assert body["events"][0]["prompt"] == expect_prompt
    for attempt in ("4", "4"):
        body = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-44", "text": attempt}).json()
        seq = body["seq"]
        assert body["events"][-1] == {"type": "input_request", "prompt": "Enter number of characters (5-15): "}
        assert body["done"] is False
    # Still waiting: no output about generation yet.
    polled = _drain(client, run_id, "pytest-44", seq, 200)
    assert polled["events"] == [] and polled["done"] is False
    body = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "pytest-44", "text": "5"}).json()
    assert any(e["type"] == "input_request" and e["prompt"] == "Start typing: " for e in body["events"])
    client.post(f"/api/holdmyhand/python/interactive/{run_id}/stop", json={"owner": "pytest-44"})


def test_owner_scope_validation_and_stop(client):
    r = client.post("/api/holdmyhand/python/interactive", json={"code": "x = input('Name? ')\nprint('Hi', x)\n", "owner": "owner-a"})
    run_id = r.json()["run_id"]
    # Another owner cannot read, answer or stop the handle.
    other = client.get(f"/api/holdmyhand/python/interactive/{run_id}?owner=owner-b&wait_ms=100")
    assert other.status_code == 403 and other.json()["detail"]["code"] == "forbidden"
    assert client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "owner-b", "text": "Mallory"}).status_code == 403
    assert client.post(f"/api/holdmyhand/python/interactive/{run_id}/stop", json={"owner": "owner-b"}).status_code == 403
    # A second answer cannot be sent while no prompt is pending.
    first = client.post(f"/api/holdmyhand/python/interactive/{run_id}/input", json={"owner": "owner-a", "text": "Ada", "wait_ms": 4000}).json()
    assert first["done"] is True
    assert "Hi Ada" in "".join(e.get("text", "") for e in first["events"] if e["type"] == "output")
    missing = client.get("/api/holdmyhand/python/interactive/ir_missing?owner=owner-a")
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "not_found"
    assert client.post("/api/holdmyhand/python/interactive", json={"code": "x" * (hi.MAX_CODE_CHARS + 1), "owner": "owner-a"}).status_code == 400


def test_runtime_timeout_stops_runaway_program(client):
    r = client.post("/api/holdmyhand/python/interactive", json={"code": "while True:\n    pass\n", "owner": "pytest-timeout", "timeout_ms": 1000, "wait_ms": 100})
    run_id = r.json()["run_id"]
    seq = r.json()["seq"]
    deadline = time.time() + 6
    done = False
    events = []
    while time.time() < deadline and not done:
        body = _drain(client, run_id, "pytest-timeout", seq, 1500)
        events.extend(body["events"]); seq = body["seq"]; done = body["done"]
    assert done is True
    assert any(e["type"] == "error" and e["code"] == "timeout" for e in events), events


def test_output_limit_and_runtime_error_are_typed(client):
    r = client.post("/api/holdmyhand/python/interactive", json={"code": "print('x' * 50000)\n", "owner": "pytest-output"})
    run_id = r.json()["run_id"]; seq = r.json()["seq"]
    events = list(r.json()["events"])
    for _ in range(4):
        if any(e["type"] == "completed" for e in events):
            break
        body = _drain(client, run_id, "pytest-output", seq, 2000)
        events += body["events"]; seq = body["seq"]
    assert any(e["type"] == "error" and e["code"] == "output_limit" for e in events), events[:4]
    total = sum(len(e.get("text", "")) for e in events if e["type"] == "output")
    assert total <= hi.MAX_OUTPUT_CHARS

    r = client.post("/api/holdmyhand/python/interactive", json={"code": "print('before')\n1/0\n", "owner": "pytest-error"})
    run_id = r.json()["run_id"]; seq = r.json()["seq"]
    events = list(r.json()["events"])
    for _ in range(4):
        if any(e["type"] == "completed" for e in events):
            break
        body = _drain(client, run_id, "pytest-error", seq, 2000)
        events += body["events"]; seq = body["seq"]
    assert any(e["type"] == "error" and e["code"] == "runtime_error" and "ZeroDivisionError" in e["message"] for e in events), events
    assert any(e["type"] == "completed" and e["exit_code"] != 0 for e in events)


def test_concurrency_limits_are_enforced_and_released(client):
    owner = "pytest-concurrency"
    started = []
    try:
        for i in range(hi.MAX_PER_OWNER):
            r = client.post("/api/holdmyhand/python/interactive", json={"code": "input('wait? ')\n", "owner": owner, "wait_ms": 300})
            assert r.status_code == 200, r.text
            started.append(r.json()["run_id"])
        blocked = client.post("/api/holdmyhand/python/interactive", json={"code": "input('wait? ')\n", "owner": owner, "wait_ms": 200})
        assert blocked.status_code == 429
        assert blocked.json()["detail"]["code"] == "limit_concurrency"
        client.post(f"/api/holdmyhand/python/interactive/{started[0]}/stop", json={"owner": owner})
        time.sleep(0.15)
        allowed = client.post("/api/holdmyhand/python/interactive", json={"code": "input('wait? ')\n", "owner": owner, "wait_ms": 300})
        assert allowed.status_code == 200
        started.append(allowed.json()["run_id"])
    finally:
        for rid in started:
            client.post(f"/api/holdmyhand/python/interactive/{rid}/stop", json={"owner": owner})
        hi.shutdown_all()
