"""Tests for the agenttest CLI entry points."""

import json
import sys

import pytest

from agenttest.cli import main


@pytest.fixture()
def test_file(tmp_path):
    """Write a minimal eval file and return its path."""
    p = tmp_path / "evals.py"
    p.write_text(
        "scenarios = [\n"
        "    {'name': 'pass-me', 'input': 'hi', 'expected': 'hello'},\n"
        "    {'name': 'fail-me', 'input': 'bye', 'expected': 'never-match'},\n"
        "    {'name': 'tagged', 'input': 'hi', 'tags': ['critical'], 'expected': 'hello'},\n"
        "]\n"
        "async def agent(text):\n"
        "    return 'hello ' + text\n"
        "agents = {'A': agent}\n",
        encoding="utf-8",
    )
    return str(p)


def _run_cli(monkeypatch, argv):
    monkeypatch.setattr(sys, "argv", ["agenttest"] + argv)
    try:
        main()
        return 0  # main() only sys.exit()s on failure
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1


def test_run_exits_1_on_failure(test_file, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code = _run_cli(monkeypatch, ["run", "--file", test_file, "--quiet"])
    assert code == 1


def test_run_no_fail_exits_0(test_file, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code = _run_cli(monkeypatch, ["run", "--file", test_file, "--quiet", "--no-fail"])
    assert code == 0
    assert (tmp_path / "test_results.json").exists()


def test_run_all_passing_exits_0(tmp_path, monkeypatch):
    p = tmp_path / "ok.py"
    p.write_text(
        "scenarios = [{'name': 'ok', 'input': 'hi', 'expected': 'hello'}]\n"
        "async def a(t): return 'hello ' + t\n"
        "agents = {'A': a}\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    code = _run_cli(monkeypatch, ["run", "--file", str(p), "--quiet"])
    assert code == 0


def test_tags_filter_with_whitespace(test_file, tmp_path, monkeypatch):
    """--tags ' critical ' must strip whitespace before matching."""
    monkeypatch.chdir(tmp_path)
    code = _run_cli(
        monkeypatch,
        ["run", "--file", test_file, "--quiet", "--no-fail",
         "--tags", " critical , other "],
    )
    report = json.loads((tmp_path / "test_results.json").read_text(encoding="utf-8"))
    # Only the 'tagged' scenario matches 'critical'
    assert report["summary"]["total_tests"] == 1
    assert report["results"][0]["scenario_name"] == "tagged"
    assert code == 0


def test_unknown_agent_exits_1(test_file, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code = _run_cli(
        monkeypatch, ["run", "--file", test_file, "--quiet", "--agent", "Nope"]
    )
    assert code == 1


def test_upload_missing_token_exits_1(tmp_path, monkeypatch):
    report = tmp_path / "r.json"
    report.write_text("{}", encoding="utf-8")
    monkeypatch.delenv("AGENTTEST_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    code = _run_cli(
        monkeypatch,
        ["upload", "--file", str(report), "--repo", "o/r"],
    )
    assert code == 1


def test_upload_network_error_exits_cleanly(tmp_path, monkeypatch):
    """Unreachable API -> clean exit 1, not a traceback."""
    import urllib.error

    report = tmp_path / "r.json"
    report.write_text(json.dumps({"summary": {}, "results": []}), encoding="utf-8")
    monkeypatch.setenv("AGENTTEST_TOKEN", "tok")

    def boom(req, timeout=None):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    code = _run_cli(
        monkeypatch,
        ["upload", "--file", str(report), "--repo", "o/r",
         "--api-url", "https://invalid.invalid"],
    )
    assert code == 1
