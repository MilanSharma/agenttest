# AgentTest - AI Agent Testing Framework

**AgentTest is a [Truzot](https://truzot.com) project.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

AgentTest is an open-source framework for testing AI agents. Define scenarios, run them against any Python agent (sync or async), and get pass rates, durations, and exportable reports.

## Features

- **pytest integration**: `agenttest` fixture auto-registers on install; `run_sync()` for plain test functions
- **Works with any agent**: Any Python callable — custom functions, LangChain agents (`agent.invoke`), CrewAI crews (`crew.kickoff`), OpenAI/Anthropic wrappers
- **Flexible assertions**: `expected` can be a substring, a list of alternatives, a dict-subset match (assert on tool_calls/JSON fields), or a custom callable
- **Structured inputs**: pass a dict as `input` and it maps to agent kwargs automatically
- **Flaky-agent retries**: `retry_attempts` re-runs failures (LLM outputs are nondeterministic)
- **Async & parallel**: asyncio-native with configurable parallel execution and per-test timeouts
- **Tag filtering**: run subsets of scenarios via `tags=[...]`
- **CI-ready exports**: JSON, CSV, HTML, and JUnit XML (GitHub Actions / Jenkins)
- **CLI tool**: `agenttest demo` and `agenttest run` commands
- **Zero dependencies**: Pure Python standard library

## Installation

```bash
pip install git+https://github.com/MilanSharma/agenttest.git
```

PyPI release coming soon (`pip install truzot-agenttest`). Until then, install from GitHub.

Or install from source:

```bash
git clone https://github.com/MilanSharma/agenttest.git
cd agenttest
pip install -e .
```

Try the built-in demo (no setup required):

```bash
agenttest demo
```

## Quick Start

```python
import asyncio
from agenttest import AgentTest, JSONReporter

async def main():
    test = AgentTest()

    # expected can be a substring, list, dict-subset, or callable
    test.add_scenario(
        name="API Error Recovery",
        description="Agent should retry with backoff on timeouts",
        input="The API timed out. What do you do?",
        expected="retry",
    )

    test.add_scenario(
        name="Returns valid JSON",
        input="Summarize the report",
        expected=lambda out: '"status"' in out,  # custom evaluator
    )

    async def my_agent(input_text):
        # Your agent logic here (any callable works)
        return "I will retry with exponential backoff."

    test.add_agent("MyAgent", my_agent)

    results = await test.run()

    reporter = JSONReporter("test_results.json")
    reporter.save_report(results["results"], results["summary"])

    print(f"Pass Rate: {results['summary']['pass_rate']:.1f}%")

asyncio.run(main())
```

## Custom Evaluators

The `expected` field accepts a callable for full control over pass/fail:

```python
test.add_scenario(
    name="JSON output schema",
    input="Extract the invoice total",
    expected=lambda out: (
        isinstance(out, dict)
        and "total" in out
        and isinstance(out["total"], (int, float))
    ),
)
```

Sync and async callables are both supported.

## Dict-Subset Matching

If your agent returns a dict or JSON string, `expected` can be a dict — every key must match (subset semantics). Lists match when each expected item appears in the actual list, so you can assert on tool calls:

```python
test.add_scenario(
    name="Refund calls the refund tool",
    input="I want a refund for order 123",
    expected={"tool_calls": ["refund_payment"]},
)
```

See `examples/tool_call_eval.py` for a full example.

## pytest

The `agenttest` fixture is available automatically once the package is installed:

```python
# tests/test_support_agent.py
async def support_agent(text):
    if "timeout" in text.lower():
        return "retrying with backoff"
    return "ok"

def test_support_agent(agenttest):
    agenttest.add_scenario(name="timeout", input="API timeout", expected="retry")
    agenttest.add_agent("Support", support_agent)

    results = agenttest.run_sync()
    assert results["summary"]["failed_tests"] == 0
```

Run with `pytest` as usual. For async test functions, install `pytest-asyncio` and mark with `@pytest.mark.asyncio`, then `await agenttest.run()`.

## Structured inputs

Pass a dict as `input` and it becomes kwargs when the keys match the agent's signature:

```python
test.add_scenario(
    name="Greets by name",
    input={"name": "Alice", "city": "NYC"},
    expected="Alice",
)

async def greeter(name: str, city: str) -> str:
    return f"Hello {name} from {city}"
```

## Working with frameworks

AgentTest accepts any callable, so framework agents work directly:

```python
# LangChain — wrap invoke() so it receives the scenario input as a string
test.add_agent("LangChainAgent", lambda text: executor.invoke({"input": text}))

# CrewAI — wrap kickoff() the same way
test.add_agent("Crew", lambda text: crew.kickoff(inputs={"topic": text}))

# OpenAI / Anthropic wrappers
async def openai_agent(text):
    return await client.chat.completions.create(...)
test.add_agent("OpenAIAgent", openai_agent)
```

## CLI Usage

```bash
# Run the built-in demo
agenttest demo

# Run your own tests from a Python file
agenttest run --file my_tests.py --output results.json --format html

# JUnit XML for CI (GitHub Actions, Jenkins) — exits 1 on failure
agenttest run --file my_tests.py --output junit.xml --format junit

# Tune execution (defaults: --timeout 30 --retries 3 --max-workers 4)
agenttest run --file my_tests.py --timeout 90 --retries 2 --tags critical

# Run a single agent (--agent must match a key in `agents`)
agenttest run --file my_tests.py --agent MyAgent

# Show version
agenttest version
```

A test file defines `scenarios` and `agents`, and may define its own
`config = TestConfig(...)` — CLI flags override it:

```python
# my_tests.py
from agenttest import TestConfig

config = TestConfig(timeout=90, retry_attempts=2)  # for slow LLM calls

scenarios = [
    {"name": "Greets user", "input": "hi", "expected": "hello"},
]

async def my_agent(text):
    return f"hello {text}"

agents = {"MyAgent": my_agent}
```

## Configuration

```python
from agenttest import AgentTest, TestConfig

test = AgentTest(TestConfig(
    timeout=30,              # seconds per scenario attempt
    retry_attempts=3,        # retries for flaky agents
    parallel_execution=True, # run scenarios concurrently
    max_workers=4,           # concurrency limit
    verbose=True,
))

# Filter scenarios by tag
results = await test.run(tags=["smoke"])
```

## API Reference

### AgentTest

```python
test = AgentTest(config: TestConfig | None = None)
test.add_scenario(scenario: Scenario)          # or kwargs: name=, input=, expected=, ...
test.add_agent(name: str, agent: Callable)
test.add_integration(name: str, integration)
results = await test.run(agent_name=None, tags=None)
results = test.run_sync(agent_name=None, tags=None)   # sync/pytest friendly
test.export_results(format: "json" | "csv" | "html" | "junit") -> str
```

`run()` returns `{"summary": {...}, "results": [...], "duration": ..., "timestamp": ...}`.
`summary["pass_rate"]` is the pass percentage.

### Scenario

```python
Scenario(name, description="", input="", expected="", tags=[], metadata={})
```

### Reporters

```python
from agenttest import JSONReporter, ConsoleReporter

JSONReporter("results.json").save_report(results, summary)
ConsoleReporter(verbose=True).print_report(results, summary)
```

## Examples

See `examples/basic_usage.py`:

```bash
python examples/basic_usage.py
```

And `examples/live_agent_eval.py` — a real evaluation against a live local LLM (Ollama). Two prompt variants, 10 scenarios, retries enabled. Requires [Ollama](https://ollama.com) running with a model pulled:

```bash
ollama pull qwen2.5:3b
python examples/live_agent_eval.py
```

And `examples/tool_call_eval.py` — assert on what your agent *did*, not just what it said. Dict-subset expectations verify which tools were called and what they returned:

```bash
python examples/tool_call_eval.py
```

And `examples/api_failure_eval.py` — API-failure recovery evals (429 rate limits, 500s, malformed JSON). A trained agent that retries scores 4/4; an untrained agent that trusts every response scores 0/4 — the same failure modes production agents hit:

```bash
python examples/api_failure_eval.py
```

## AgentTest Cloud

The framework is free forever. Cloud adds the team layer: pass-rate diff
comments on PRs, nightly drift monitoring, flakiness tracking, and run
history. Your agents always run in **your** CI — Cloud only ingests the
JSON reports AgentTest already produces.

```bash
# after 'agenttest run --format json --output results.json'
agenttest upload --file results.json --repo owner/name --pr 42 --base main
# token via --token or AGENTTEST_TOKEN env var
```

Copy [`ci/agenttest-pr.yml`](ci/agenttest-pr.yml) into your repo's
`.github/workflows/` for a ready-made PR diff-comment setup.

## Contributing

Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).
