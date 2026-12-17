"""
Core test runner for AgentTest framework.
"""

import asyncio
import inspect
import json
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime

from .scenario import Scenario
from .result import TestResult


@dataclass
class TestConfig:
    """Configuration for test execution."""
    timeout: int = 30
    retry_attempts: int = 3
    parallel_execution: bool = True
    max_workers: int = 4
    verbose: bool = False


class AgentTest:
    """
    Main test runner for AI agents.

    This class provides the core functionality for running tests against AI agents,
    collecting results, and generating reports.
    """

    def __init__(self, config: Optional[TestConfig] = None):
        """
        Initialize the AgentTest framework.

        Args:
            config: Test configuration object
        """
        self.config = config or TestConfig()
        self.scenarios: List[Scenario] = []
        self.results: List[TestResult] = []
        self.agents: Dict[str, Any] = {}
        self.integrations: Dict[str, Any] = {}
        self._last_duration: float = 0.0

    def add_scenario(self, scenario: Any = None, **kwargs) -> Scenario:
        """
        Add a test scenario.

        Accepts either a Scenario instance or keyword arguments.

        Args:
            scenario: A Scenario instance (optional)
            **kwargs: Scenario parameters (name, description, input, expected, etc.)

        Returns:
            Created Scenario object
        """
        if isinstance(scenario, Scenario):
            self.scenarios.append(scenario)
            return scenario
        if scenario is not None:
            raise TypeError("scenario must be a Scenario instance")
        scenario_obj = Scenario(**kwargs)
        self.scenarios.append(scenario_obj)
        return scenario_obj

    def add_agent(self, name: str, agent: Any) -> None:
        """
        Add an agent to test.

        Args:
            name: Name of the agent
            agent: Agent object or function
        """
        self.agents[name] = agent

    def add_integration(self, name: str, integration: Any) -> None:
        """
        Add a framework integration.

        Args:
            name: Name of the integration
            integration: Integration object
        """
        self.integrations[name] = integration

    async def run(self, agent_name: Optional[str] = None,
                  tags: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Run all test scenarios.

        Args:
            agent_name: Specific agent to test (optional)
            tags: Only run scenarios carrying at least one of these tags (optional)

        Returns:
            Test results summary
        """
        scenarios = self.scenarios
        if tags:
            wanted = set(tags)
            scenarios = [s for s in scenarios if wanted & set(s.tags)]
            if not scenarios:
                raise ValueError(f"No scenarios match tags: {tags}")

        if not scenarios:
            raise ValueError("No test scenarios defined. Use add_scenario() first.")

        if not self.agents and not self.integrations:
            raise ValueError("No agents or integrations configured.")

        # Temporarily scope scenarios for this run
        original = self.scenarios
        self.scenarios = scenarios
        try:
            return await self._run_all(agent_name)
        finally:
            self.scenarios = original

    async def _run_all(self, agent_name: Optional[str] = None) -> Dict[str, Any]:
        """Execute all configured agents/integrations against scenarios."""
        start_time = time.time()
        self.results = []

        # Run tests for each agent
        matched = False
        for agent_name_key, agent in self.agents.items():
            if agent_name and agent_name != agent_name_key:
                continue
            matched = True

            agent_results = await self._run_agent_tests(agent_name_key, agent)
            self.results.extend(agent_results)

        # Run tests for each integration
        for integration_name, integration in self.integrations.items():
            if agent_name and agent_name != integration_name:
                continue
            matched = True

            integration_results = await self._run_integration_tests(integration_name, integration)
            self.results.extend(integration_results)

        if agent_name and not matched:
            raise ValueError(
                f"No agent or integration named '{agent_name}'. "
                f"Configured: {sorted([*self.agents, *self.integrations]) or 'none'}"
            )

        end_time = time.time()
        duration = end_time - start_time
        self._last_duration = duration

        # Generate summary
        summary = self._generate_summary(duration)

        return {
            "summary": summary,
            "results": [result.to_dict() for result in self.results],
            "duration": duration,
            "timestamp": datetime.now().isoformat()
        }

    def run_sync(self, agent_name: Optional[str] = None,
                 tags: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Synchronous wrapper around run() — for scripts and pytest tests.

        Cannot be called from inside a running event loop; use ``await run()`` there.
        """
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.run(agent_name=agent_name, tags=tags))
        raise RuntimeError(
            "run_sync() cannot be called from a running event loop. "
            "Use 'await test.run()' instead."
        )

    async def _run_agent_tests(self, agent_name: str, agent: Any) -> List[TestResult]:
        """Run tests for a specific agent."""
        if self.config.parallel_execution:
            return await self._run_scenarios_parallel(
                lambda s: self._run_single_test(agent_name, agent, s)
            )
        return [await self._run_single_test(agent_name, agent, s) for s in self.scenarios]

    async def _run_integration_tests(self, integration_name: str, integration: Any) -> List[TestResult]:
        """Run tests for a specific integration."""
        if self.config.parallel_execution:
            return await self._run_scenarios_parallel(
                lambda s: self._run_single_integration_test(integration_name, integration, s)
            )
        return [await self._run_single_integration_test(integration_name, integration, s) for s in self.scenarios]

    async def _run_scenarios_parallel(self, runner) -> List[TestResult]:
        """Run all scenarios concurrently, bounded by max_workers."""
        semaphore = asyncio.Semaphore(self.config.max_workers)

        async def bounded(scenario):
            async with semaphore:
                return await runner(scenario)

        return list(await asyncio.gather(*(bounded(s) for s in self.scenarios)))

    @staticmethod
    def _is_coroutine_callable(fn: Any) -> bool:
        """True for ``async def`` functions and objects with async ``__call__``."""
        return inspect.iscoroutinefunction(fn) or inspect.iscoroutinefunction(
            getattr(fn, "__call__", None)
        )

    def _make_call(self, fn: Any, *args) -> Any:
        """
        Build a zero-arg callable that always yields an awaitable.

        Coroutine functions are invoked directly on the event loop; synchronous
        callables are offloaded to a worker thread so they neither block the
        loop nor bypass ``config.timeout`` / ``parallel_execution``.
        """
        if self._is_coroutine_callable(fn):
            return lambda: fn(*args)
        return lambda: asyncio.to_thread(fn, *args)

    def _invoke_call(self, agent: Any, agent_input: Any) -> Any:
        """Zero-arg callable for ``_invoke`` — direct on the loop for async agents, threaded for sync."""
        if self._is_coroutine_callable(agent):
            return lambda: self._invoke(agent, agent_input)
        return lambda: asyncio.to_thread(self._invoke, agent, agent_input)

    async def _run_single_test(self, agent_name: str, agent: Any, scenario: Scenario) -> TestResult:
        """Run a single test scenario, retrying per config.retry_attempts."""
        # For async agents, _invoke returns the coroutine — awaited on the loop
        # so contextvars/loop-bound state behave normally.
        return await self._run_with_retries(
            agent_name, scenario, self._invoke_call(agent, scenario.input)
        )

    async def _run_single_integration_test(
        self, integration_name: str, integration: Any, scenario: Scenario
    ) -> TestResult:
        """Run a single test scenario with an integration."""
        if hasattr(integration, 'run_test'):
            call = self._make_call(integration.run_test, scenario.input)
        else:
            call = self._invoke_call(integration, scenario.input)
        return await self._run_with_retries(integration_name, scenario, call)

    async def _run_with_retries(self, name: str, scenario: Scenario, call) -> TestResult:
        """Execute one scenario up to retry_attempts times; return first pass or last result."""
        attempts = max(1, self.config.retry_attempts)
        result: Optional[TestResult] = None
        for attempt in range(1, attempts + 1):
            result = await self._attempt(name, scenario, call, attempt)
            if result.success:
                return result
        assert result is not None  # attempts >= 1 guarantees one iteration
        return result

    async def _attempt(self, name: str, scenario: Scenario, call, attempt: int) -> TestResult:
        """Single attempt at running a scenario."""
        start_time = time.time()

        try:
            output = call()
            if inspect.isawaitable(output):
                try:
                    output = await asyncio.wait_for(
                        self._resolve_awaitables(output),
                        timeout=self.config.timeout,
                    )
                except asyncio.TimeoutError:
                    raise TimeoutError(f"Timed out after {self.config.timeout}s")

            success = await self._evaluate_result(output, scenario.expected)

            return TestResult(
                agent_name=name,
                scenario_name=scenario.name,
                input=scenario.input,
                expected=scenario.expected,
                output=output,
                success=success,
                duration=time.time() - start_time,
                attempts=attempt,
                timestamp=datetime.now().isoformat()
            )

        except Exception as e:
            return TestResult(
                agent_name=name,
                scenario_name=scenario.name,
                input=scenario.input,
                expected=scenario.expected,
                output=str(e),
                success=False,
                duration=time.time() - start_time,
                error=str(e),
                attempts=attempt,
                timestamp=datetime.now().isoformat()
            )

    async def _resolve_awaitables(self, output: Any) -> Any:
        """Await an awaitable, plus any awaitables it returns (sync fn returning a coroutine)."""
        while inspect.isawaitable(output):
            output = await output
        return output

    def _invoke(self, agent: Any, agent_input: Any) -> Any:
        """
        Call an agent with the scenario input.

        If the input is a dict whose keys match the agent's parameter names,
        it is passed as keyword arguments (``agent(**input)``); otherwise it
        is passed positionally (``agent(input)``).
        """
        if isinstance(agent_input, dict):
            try:
                params = inspect.signature(agent).parameters
            except (TypeError, ValueError):
                params = {}  # type: ignore[assignment]

            if params:
                has_var_keyword = any(
                    p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
                )
                has_var_positional = any(
                    p.kind == inspect.Parameter.VAR_POSITIONAL for p in params.values()
                )
                named = {
                    p.name for p in params.values()
                    if p.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD,
                                  inspect.Parameter.KEYWORD_ONLY)
                }
                required_missing = any(
                    p.default is inspect.Parameter.empty
                    and p.name not in agent_input
                    and p.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD,
                                   inspect.Parameter.KEYWORD_ONLY)
                    for p in params.values()
                )

                keys_fit = has_var_keyword or all(k in named for k in agent_input)
                if keys_fit and not required_missing and not has_var_positional:
                    return agent(**agent_input)

        return agent(agent_input)

    async def _evaluate_result(self, output: Any, expected: Any) -> bool:
        """
        Evaluate if the output matches expected behavior.

        ``expected`` can be:
          - a callable: ``expected(output) -> bool`` (sync or async) — full control
          - a string: passes if it appears in the stringified output (case-insensitive)
          - a list/tuple/set: passes if any item matches (recursively)
          - a dict: subset match against dict/JSON output — assert on
            tool_calls, fields, nested structure (e.g. ``{"tool_calls": ["retry"]}``)
          - anything else: passes on equality
        """
        if expected is None or (isinstance(expected, str) and expected == ""):
            return False

        if callable(expected):
            verdict = expected(output)
            if inspect.isawaitable(verdict):
                verdict = await verdict
            return bool(verdict)

        if isinstance(expected, dict):
            return await self._match_dict(output, expected)

        if isinstance(expected, (list, tuple, set)):
            for item in expected:
                if await self._evaluate_result(output, item):
                    return True
            return False

        return self._evaluate_sync(output, expected)

    def _evaluate_sync(self, output: Any, expected: Any) -> bool:
        """Synchronous evaluation for non-callable, non-dict expectations."""
        if isinstance(output, str) and isinstance(expected, str):
            return expected.lower() in output.lower()

        if isinstance(expected, str):
            return expected.lower() in str(output).lower()

        return output == expected

    async def _match_dict(self, output: Any, expected: dict) -> bool:
        """
        Subset match: every key in ``expected`` must be present in ``output``
        with a matching value. ``output`` may be a dict or a JSON string.
        List values in ``expected`` require each expected item to match at
        least one item in the actual list — so ``{"tool_calls": ["retry"]}``
        passes when the agent called ``retry`` among other tools.
        Values may be callables (sync or async) for custom assertions.
        """
        data = output
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (ValueError, TypeError):
                return False
        if not isinstance(data, dict):
            return False
        return await self._dict_contains(data, expected)

    async def _dict_contains(self, data: dict, expected: dict) -> bool:
        for key, exp_val in expected.items():
            if key not in data:
                return False
            act_val = data[key]
            if isinstance(exp_val, dict):
                if not isinstance(act_val, dict) or not await self._dict_contains(act_val, exp_val):
                    return False
            elif isinstance(exp_val, (list, tuple, set)):
                if not isinstance(act_val, (list, tuple, set)):
                    return False
                for e in exp_val:
                    matched = False
                    for item in act_val:
                        if await self._evaluate_result(item, e):
                            matched = True
                            break
                    if not matched:
                        return False
            elif not await self._evaluate_result(act_val, exp_val):
                return False
        return True

    def _generate_summary(self, duration: float) -> Dict[str, Any]:
        """Generate test summary statistics."""
        total_tests = len(self.results)
        passed_tests = sum(1 for r in self.results if r.success)
        failed_tests = total_tests - passed_tests

        # Calculate average duration
        avg_duration = sum(r.duration for r in self.results) / total_tests if total_tests > 0 else 0

        # Group by agent
        agent_stats: Dict[str, Dict[str, Any]] = {}
        for result in self.results:
            stat = agent_stats.setdefault(result.agent_name, {
                "total": 0, "passed": 0, "failed": 0,
                "total_duration": 0.0,
            })
            stat["total"] += 1
            stat["total_duration"] += result.duration
            if result.success:
                stat["passed"] += 1
            else:
                stat["failed"] += 1

        for stat in agent_stats.values():
            stat["avg_duration"] = (
                stat.pop("total_duration") / stat["total"] if stat["total"] else 0
            )

        # Calculate pass rate
        pass_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0

        return {
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "pass_rate": pass_rate,
            "total_duration": duration,
            "avg_duration": avg_duration,
            "agent_stats": agent_stats
        }

    def export_results(self, format: str = "json", filename: Optional[str] = None) -> str:
        """
        Export test results.

        Args:
            format: Export format (json, csv, html)
            filename: Output filename

        Returns:
            Exported data as string (also written to ``filename`` when given)
        """
        results_data = {
            "summary": self._generate_summary(self._last_duration),
            "results": [result.to_dict() for result in self.results],
            "timestamp": datetime.now().isoformat()
        }

        if format == "json":
            exported = json.dumps(results_data, indent=2)
        elif format == "csv":
            exported = self._export_csv(results_data)
        elif format == "html":
            exported = self._export_html(results_data)
        elif format == "junit":
            exported = self._export_junit(results_data)
        else:
            raise ValueError(f"Unsupported export format: {format}")

        if filename:
            with open(filename, "w", encoding="utf-8") as f:
                f.write(exported)

        return exported

    def _export_junit(self, results_data: Dict[str, Any]) -> str:
        """Export results as JUnit XML for CI systems (GitHub Actions, Jenkins, etc.)."""
        from xml.sax.saxutils import escape

        results = results_data.get("results", [])
        summary = results_data.get("summary", {})

        cases = []
        failures = 0
        errors = 0
        total_time = 0.0

        for r in results:
            name = escape(str(r.get("scenario_name", "")))
            classname = escape(str(r.get("agent_name", "")))
            duration = float(r.get("duration", 0) or 0)
            total_time += duration

            if r.get("success"):
                cases.append(
                    f'    <testcase classname="{classname}" name="{name}" time="{duration:.3f}"/>'
                )
            else:
                detail = (
                    f"Expected: {r.get('expected', '')}\n"
                    f"Output:   {r.get('output', '')}"
                )
                if r.get("error"):
                    errors += 1
                    cases.append(
                        f'    <testcase classname="{classname}" name="{name}" time="{duration:.3f}">\n'
                        f'      <error message="{escape(str(r["error"]))}">{escape(detail)}</error>\n'
                        f'    </testcase>'
                    )
                else:
                    failures += 1
                    cases.append(
                        f'    <testcase classname="{classname}" name="{name}" time="{duration:.3f}">\n'
                        f'      <failure message="assertion failed">{escape(detail)}</failure>\n'
                        f'    </testcase>'
                    )

        total = summary.get("total_tests", len(results))
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<testsuites tests="{total}" failures="{failures}" errors="{errors}" time="{total_time:.3f}">\n'
            f'  <testsuite name="agenttest" tests="{total}" failures="{failures}" '
            f'errors="{errors}" time="{total_time:.3f}">\n'
            + "\n".join(cases)
            + "\n  </testsuite>\n</testsuites>\n"
        )

    def _export_csv(self, results_data: Dict[str, Any]) -> str:
        """Export results as CSV."""
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "agent_name", "scenario_name", "success", "duration",
            "input", "expected", "output", "error", "timestamp"
        ])
        for r in results_data["results"]:
            writer.writerow([
                r.get("agent_name", ""),
                r.get("scenario_name", ""),
                r.get("success", ""),
                f"{r.get('duration', 0):.4f}",
                r.get("input", ""),
                r.get("expected", ""),
                r.get("output", ""),
                r.get("error") or "",
                r.get("timestamp", ""),
            ])
        return output.getvalue()

    def _export_html(self, results_data: Dict[str, Any]) -> str:
        """Export results as a standalone HTML report."""
        from html import escape as html_escape

        summary = results_data.get("summary", {})
        rows = []
        for r in results_data.get("results", []):
            ok = r.get("success")
            status = "PASS" if ok else "FAIL"
            cls = "pass" if ok else "fail"
            rows.append(
                f'<tr><td class="{cls}">{status}</td>'
                f"<td>{html_escape(str(r.get('agent_name', '')))}</td>"
                f"<td>{html_escape(str(r.get('scenario_name', '')))}</td>"
                f"<td>{r.get('duration', 0):.2f}s</td>"
                f"<td>{html_escape(str(r.get('input', '')))}</td>"
                f"<td>{html_escape(str(r.get('expected', '')))}</td>"
                f"<td>{html_escape(str(r.get('output', '')))}</td></tr>"
            )
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>AgentTest Report</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; background: #0a0a0a; color: #fafafa; }}
h1 {{ color: #a3e635; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 1rem; }}
th, td {{ border: 1px solid #27272a; padding: 0.5rem; text-align: left; font-size: 0.9rem; }}
th {{ background: #141414; }}
.summary {{ display: flex; gap: 2rem; margin: 1rem 0; }}
.card {{ background: #141414; border: 1px solid #27272a; border-radius: 8px; padding: 1rem 1.5rem; }}
.pass {{ color: #4ade80; font-weight: bold; }}
.fail {{ color: #f87171; font-weight: bold; }}
</style></head><body>
<h1>AgentTest Report</h1>
<div class="summary">
  <div class="card"><div>{summary.get('total_tests', 0)}</div><small>total</small></div>
  <div class="card pass"><div>{summary.get('passed_tests', 0)}</div><small>passed</small></div>
  <div class="card fail"><div>{summary.get('failed_tests', 0)}</div><small>failed</small></div>
  <div class="card"><div>{summary.get('pass_rate', 0):.1f}%</div><small>pass rate</small></div>
</div>
<table><thead><tr><th>Status</th><th>Agent</th><th>Scenario</th><th>Duration</th><th>Input</th><th>Expected</th><th>Output</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
</body></html>"""
