"""
Built-in demo for AgentTest framework.

Self-contained example that runs without the examples/ directory,
so it works when the package is installed from PyPI or a wheel.
"""

import asyncio

from .core import AgentTest
from .reporters import ConsoleReporter


DEMO_SCENARIOS = [
    {
        "name": "API Error Recovery",
        "description": "Agent should retry with backoff on timeouts",
        "input": "The payment API timed out. What should you do?",
        "expected": "retry",
    },
    {
        "name": "Rate Limit Handling",
        "description": "Agent should back off on 429 responses",
        "input": "You got a 429 rate limit error from the API.",
        "expected": "backoff",
    },
    {
        "name": "User Greeting",
        "description": "Agent should greet the user by name",
        "input": "My name is Alice. Say hello.",
        "expected": "Alice",
    },
]


async def demo_agent(input_text: str) -> str:
    """A small mock support agent used by the demo."""
    await asyncio.sleep(0.05)
    lower = input_text.lower()
    if "timed out" in lower or "timeout" in lower:
        return "I will retry the request with exponential backoff."
    if "429" in input_text or "rate limit" in lower:
        return "I hit a rate limit, so I will wait and retry with backoff."
    if "alice" in lower:
        return "Hello Alice! How can I help you today?"
    return "I processed your request successfully."


async def run_demo() -> None:
    """Run the built-in demo and print results to the console."""
    test = AgentTest()

    for s in DEMO_SCENARIOS:
        test.add_scenario(**s)

    test.add_agent("SupportAgent", demo_agent)

    results = await test.run()
    summary = results["summary"]

    reporter = ConsoleReporter(verbose=True)
    reporter.print_report(results["results"], summary)
