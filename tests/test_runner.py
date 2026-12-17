"""Unit tests for the AgentTest core runner."""

import asyncio
import json

import pytest

from agenttest import AgentTest, Scenario, TestConfig
from agenttest.core.test_runner import AgentTest as CoreAgentTest


def run(coro):
    return asyncio.run(coro)


def make_test(agent, scenarios, **config_kwargs):
    t = AgentTest(TestConfig(**config_kwargs))
    t.add_agent("agent", agent)
    for s in scenarios:
        t.add_scenario(**s) if isinstance(s, dict) else t.add_scenario(s)
    return t


# ---------- basic evaluation ----------

def test_substring_match():
    async def agent(text):
        return f"echo: {text}"

    t = make_test(agent, [{"name": "s", "input": "hi", "expected": "echo"}])
    out = run(t.run())
    assert out["summary"]["passed_tests"] == 1
    assert out["summary"]["pass_rate"] == 100.0


def test_substring_case_insensitive():
    async def agent(text):
        return "HELLO WORLD"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "hello"}])
    assert run(t.run())["summary"]["failed_tests"] == 0


def test_list_alternatives():
    async def agent(text):
        return "option b"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": ["alpha", "option b"]}])
    assert run(t.run())["summary"]["failed_tests"] == 0


def test_sync_agent():
    def agent(text):
        return "sync reply"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "sync"}])
    assert run(t.run())["summary"]["failed_tests"] == 0


def test_callable_expected_sync_and_async():
    async def agent(text):
        return '{"total": 4}'

    async def async_eval(out):
        return "total" in out

    t = AgentTest()
    t.add_agent("a", agent)
    t.add_scenario(name="sync", input="x", expected=lambda o: "total" in o)
    t.add_scenario(name="async", input="x", expected=async_eval)
    assert run(t.run())["summary"]["passed_tests"] == 2


def test_empty_expected_fails():
    async def agent(text):
        return "anything"

    t = make_test(agent, [{"name": "s", "input": "x"}])  # expected defaults to ""
    assert run(t.run())["summary"]["failed_tests"] == 1


# ---------- dict-subset matching ----------

def test_dict_subset_output_dict():
    async def agent(text):
        return {"answer": "done", "tool_calls": ["check_order", "refund_payment"]}

    t = make_test(agent, [{
        "name": "s", "input": "x",
        "expected": {"tool_calls": ["refund_payment"]},
    }])
    assert run(t.run())["summary"]["failed_tests"] == 0


def test_dict_subset_output_json_string():
    async def agent(text):
        return json.dumps({"tool_calls": ["retry"], "confidence": 0.9})

    t = make_test(agent, [{
        "name": "s", "input": "x",
        "expected": {"tool_calls": ["retry"], "confidence": 0.9},
    }])
    assert run(t.run())["summary"]["failed_tests"] == 0


def test_dict_subset_missing_key_fails():
    async def agent(text):
        return {"answer": "done"}

    t = make_test(agent, [{
        "name": "s", "input": "x",
        "expected": {"tool_calls": ["retry"]},
    }])
    assert run(t.run())["summary"]["failed_tests"] == 1


def test_dict_nested_subset():
    async def agent(text):
        return {"meta": {"model": "gpt-4", "tokens": 10}, "ok": True}

    t = make_test(agent, [{
        "name": "s", "input": "x",
        "expected": {"meta": {"model": "gpt-4"}},
    }])
    assert run(t.run())["summary"]["failed_tests"] == 0


# ---------- kwargs dispatch ----------

def test_dict_input_dispatched_as_kwargs():
    async def agent(question, context=None):
        return f"{question}|{context}"

    t = make_test(agent, [{
        "name": "s", "input": {"question": "q1", "context": "c1"},
        "expected": "q1|c1",
    }])
    assert run(t.run())["summary"]["failed_tests"] == 0


def test_dict_input_positional_fallback():
    async def agent(text):
        return f"got:{text}"

    t = make_test(agent, [{
        "name": "s", "input": {"unrelated": "key"},
        "expected": "unrelated",
    }])
    # dict doesn't fit signature -> passed positionally as the dict itself
    out = run(t.run())
    assert out["summary"]["total_tests"] == 1


# ---------- retries / timeout / errors ----------

def test_retry_eventually_passes():
    calls = {"n": 0}

    async def agent(text):
        calls["n"] += 1
        return "ok" if calls["n"] >= 2 else "bad"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "ok"}],
                  retry_attempts=3)
    out = run(t.run())
    assert out["summary"]["failed_tests"] == 0
    assert out["results"][0]["attempts"] == 2


def test_retry_exhausted_reports_attempts():
    async def agent(text):
        return "always bad"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "good"}],
                  retry_attempts=2)
    out = run(t.run())
    assert out["summary"]["failed_tests"] == 1
    assert out["results"][0]["attempts"] == 2


def test_async_timeout():
    async def agent(text):
        await asyncio.sleep(5)
        return "late"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "late"}],
                  timeout=1, retry_attempts=1)
    out = run(t.run())
    r = out["results"][0]
    assert r["success"] is False
    assert "Timed out" in (r.get("error") or "")


def test_sync_agent_timeout_and_parallel():
    """Sync callables must respect timeout AND run concurrently."""
    import time as _time

    def slow_agent(text):
        _time.sleep(0.3)
        return "done"

    # sequential would take ~0.9s for 3 scenarios; parallel should be ~0.3s
    t = make_test(slow_agent,
                  [{"name": f"s{i}", "input": "x", "expected": "done"} for i in range(3)],
                  timeout=5, parallel_execution=True, max_workers=3)
    start = _time.time()
    out = run(t.run())
    elapsed = _time.time() - start
    assert out["summary"]["failed_tests"] == 0
    assert elapsed < 0.8, f"sync agents did not run in parallel ({elapsed:.2f}s)"


def test_sync_agent_hang_times_out():
    import time as _time

    def hung_agent(text):
        _time.sleep(5)
        return "never"

    t = make_test(hung_agent, [{"name": "s", "input": "x", "expected": "x"}],
                  timeout=1, retry_attempts=1)
    out = run(t.run())
    assert out["summary"]["failed_tests"] == 1
    assert "Timed out" in (out["results"][0].get("error") or "")


def test_agent_exception_recorded():
    async def agent(text):
        raise ValueError("boom")

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "x"}],
                  retry_attempts=1)
    out = run(t.run())
    r = out["results"][0]
    assert r["success"] is False
    assert "boom" in r.get("error", "")


# ---------- exports ----------

def _run_one():
    async def agent(text):
        return "ok"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "ok"}])
    return t, run(t.run())


def test_export_json_valid_and_duration():
    t, _ = _run_one()
    data = json.loads(t.export_results("json"))
    assert data["summary"]["total_tests"] == 1
    assert data["summary"]["total_duration"] > 0
    assert "avg_duration" in data["summary"]["agent_stats"]["agent"]
    assert data["summary"]["agent_stats"]["agent"]["avg_duration"] > 0


def test_export_csv():
    t, _ = _run_one()
    csv_out = t.export_results("csv")
    assert "agent_name" in csv_out.splitlines()[0]
    assert "ok" in csv_out


def test_export_html_escapes_and_colors():
    async def agent(text):
        return "<script>alert(1)</script>"

    t = make_test(agent, [{"name": "s", "input": "<b>in</b>", "expected": "zzz"}],
                  retry_attempts=1)
    run(t.run())
    html = t.export_results("html")
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert 'class="fail"' in html


def test_export_junit():
    t, _ = _run_one()
    xml = t.export_results("junit")
    assert "<testsuites" in xml
    assert "<testcase" in xml


def test_export_writes_file(tmp_path):
    t, _ = _run_one()
    f = tmp_path / "out.json"
    t.export_results("json", filename=str(f))
    assert f.exists()
    assert json.loads(f.read_text())["summary"]["total_tests"] == 1


def test_export_bad_format_raises():
    t, _ = _run_one()
    with pytest.raises(ValueError):
        t.export_results("yaml")


# ---------- misc ----------

def test_no_scenarios_raises():
    t = AgentTest()
    t.add_agent("a", lambda x: x)
    with pytest.raises(ValueError):
        run(t.run())


def test_run_sync_works():
    def agent(text):
        return "sync ok"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "sync"}])
    out = t.run_sync()
    assert out["summary"]["failed_tests"] == 0


def test_tags_filter():
    async def agent(text):
        return "ok"

    t = AgentTest()
    t.add_agent("a", agent)
    t.add_scenario(name="keep", input="x", expected="ok", tags=["fast"])
    t.add_scenario(name="drop", input="x", expected="ok", tags=["slow"])
    out = run(t.run(tags=["fast"]))
    assert out["summary"]["total_tests"] == 1
    assert out["results"][0]["scenario_name"] == "keep"


def test_agent_name_filter():
    async def a1(text):
        return "a1"

    async def a2(text):
        return "a2"

    t = AgentTest()
    t.add_agent("one", a1)
    t.add_agent("two", a2)
    t.add_scenario(name="s", input="x", expected="a1")
    out = run(t.run(agent_name="one"))
    assert out["summary"]["total_tests"] == 1
    assert out["summary"]["passed_tests"] == 1


# ---------- round 3 regressions ----------

def test_unknown_agent_name_raises():
    async def agent(text):
        return "ok"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "ok"}])
    with pytest.raises(ValueError, match="No agent or integration"):
        run(t.run(agent_name="TypoAgent"))


def test_callable_inside_dict_expectation():
    async def agent(text):
        return {"answer": "short", "tool_calls": ["retry"]}

    t = make_test(agent, [{
        "name": "s", "input": "x",
        "expected": {
            "tool_calls": ["retry"],
            "answer": lambda s: len(s) < 100,
        },
    }])
    assert run(t.run())["summary"]["failed_tests"] == 0


def test_async_callable_inside_dict_expectation():
    async def agent(text):
        return {"score": 0.95}

    async def high_score(v):
        return v > 0.9

    t = make_test(agent, [{
        "name": "s", "input": "x",
        "expected": {"score": high_score},
    }])
    assert run(t.run())["summary"]["failed_tests"] == 0


def test_scenario_from_dict_minimal():
    s = Scenario.from_dict({"name": "x", "input": "y", "expected": "z"})
    assert s.name == "x" and s.description == ""


def test_async_agent_not_threaded():
    """Async agents must run on the event loop, not a worker thread."""
    import threading

    seen_threads = []

    async def agent(text):
        seen_threads.append(threading.current_thread())
        return "ok"

    t = make_test(agent, [{"name": "s", "input": "x", "expected": "ok"}])
    run(t.run())
    main_thread = threading.main_thread()
    assert seen_threads and all(th is main_thread for th in seen_threads)
