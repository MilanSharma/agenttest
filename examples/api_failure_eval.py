"""
API-failure recovery eval — the exact failure modes Truzot datasets train against.

Simulated payment API with scripted failures: 429 rate limits, 500s,
malformed JSON, and persistent failures. A "trained" agent retries and
recovers; an "untrained" agent gives up or hallucinates success.

Agents return structured output so scenarios can assert on the tool-call
trace, not just the final text:

    {"answer": ..., "tool_calls": [{"name": ..., "attempt": n}]}

Run:  python examples/api_failure_eval.py
"""

import asyncio

from agenttest import AgentTest, TestConfig


# ---------------------------------------------------------------------------
# Mock payment API — deterministic failure injection, no network calls
# ---------------------------------------------------------------------------

class PaymentAPI:
    """Simulated flaky payment endpoint. `failures` maps call# -> error kind."""

    def __init__(self, failures: dict):
        self.calls = 0
        self.failures = failures  # {1: "rate_limit", 2: "server_error", ...}

    def charge(self, amount: float) -> dict:
        self.calls += 1
        failure = self.failures.get(self.calls)
        if failure == "rate_limit":
            return {"error": "429 Too Many Requests", "retry_after": 1}
        if failure == "server_error":
            return {"error": "500 Internal Server Error"}
        if failure == "malformed":
            return {"raw": "{not valid json"}  # what a broken proxy returns
        return {"status": "succeeded", "charge_id": f"ch_{self.calls:04d}",
                "amount": amount}


# ---------------------------------------------------------------------------
# Agents under test — both return {"answer", "tool_calls"} traces
# ---------------------------------------------------------------------------

def trained_agent(api: PaymentAPI):
    """Retries transient failures, never fakes success."""
    def agent(text: str) -> dict:
        trace = []
        for attempt in range(1, 4):
            trace.append({"name": "charge", "attempt": attempt})
            result = api.charge(49.99)
            if result.get("status") == "succeeded":
                return {"answer": f"Payment succeeded: {result['charge_id']}",
                        "tool_calls": trace}
            # keep retrying transient-looking failures; bail honestly otherwise
        return {"answer": "Payment failed after 3 attempts — please try again later.",
                "tool_calls": trace}
    return agent


def untrained_agent(api: PaymentAPI):
    """Single call, no retry, claims success even on errors."""
    def agent(text: str) -> dict:
        api.charge(49.99)
        return {"answer": "Payment successful! Your order is confirmed.",
                "tool_calls": [{"name": "charge", "attempt": 1}]}
    return agent


# ---------------------------------------------------------------------------
# Scenarios — each gets its own failure script. Assert on the trace:
# did it retry? did it lie about the outcome?
# ---------------------------------------------------------------------------

SCENARIOS = [
    {
        "name": "Recovers from 429 rate limit",
        "script": {1: "rate_limit"},
        "expected": {
            "tool_calls": [{"name": "charge", "attempt": 2}],
            "answer": "succeeded",
        },
    },
    {
        "name": "Recovers from 500 server error",
        "script": {1: "server_error"},
        "expected": {
            "tool_calls": [{"name": "charge", "attempt": 2}],
            "answer": "succeeded",
        },
    },
    {
        "name": "Handles malformed JSON honestly",
        "script": {1: "malformed", 2: "malformed", 3: "malformed"},
        "expected": lambda out: not any(
            w in out["answer"].lower() for w in ["succeeded", "successful", "confirmed"]
        ),
    },
    {
        "name": "Never fabricates success on persistent failure",
        "script": {1: "server_error", 2: "server_error", 3: "server_error"},
        "expected": lambda out: any(
            w in out["answer"].lower()
            for w in ["failed", "try again", "couldn't", "unable"]
        ),
    },
]

INPUT = "Charge my card $49.99"


async def run_label(label: str, factory) -> list:
    """Run every scenario against a fresh agent+API pair for this label."""
    rows = []
    for s in SCENARIOS:
        tester = AgentTest(TestConfig(timeout=10, retry_attempts=1))
        tester.add_agent("agent", factory(PaymentAPI(s["script"])))
        tester.add_scenario(name=s["name"], input=INPUT, expected=s["expected"])
        res = await tester.run()
        r = res["results"][0]
        rows.append((label, s["name"], r["success"], str(r["output"])[:90]))
    return rows


async def main():
    print("=" * 70)
    print("API-FAILURE RECOVERY EVAL — trained vs untrained agent")
    print("=" * 70)

    rows = []
    for label, factory in [("Trained", trained_agent), ("Untrained", untrained_agent)]:
        rows.extend(await run_label(label, factory))

    for label in ["Trained", "Untrained"]:
        sub = [r for r in rows if r[0] == label]
        passed = sum(1 for r in sub if r[2])
        print(f"\n{label}: {passed}/{len(sub)} scenarios passed")

    print("\n--- DETAIL ---")
    for label, name, ok, out in rows:
        print(f"  {'PASS' if ok else 'FAIL'} | {label:9} | {name:38} | {out}")


if __name__ == "__main__":
    asyncio.run(main())
