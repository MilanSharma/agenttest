"""
Tool-call behavior eval: assert on what the agent DID, not just what it said.

Agents that return structured output (dict or JSON string) can be tested
with dict-subset expectations — e.g. verifying which tools were called
and with what arguments — without any callable boilerplate. List matching
is unordered subset matching: ``["check_order", "refund_payment"]`` passes
when the agent called both tools in any order.
"""

import asyncio

from agenttest import AgentTest, TestConfig


# --- Mock tools (deterministic, no real API calls) ---

def check_order(order_id: str) -> dict:
    if order_id == "999":
        return {"found": False, "reason": "order_not_found"}
    return {"found": True, "status": "shipped", "tracking": "1Z999AA10123456784"}


def refund_payment(order_id: str) -> dict:
    return {"refunded": True, "amount": 49.99}


TOOLS = {"check_order": check_order, "refund_payment": refund_payment}


def make_agent(system_prompt: str):
    """A tiny 'agent' that plans tool calls then answers. Returns structured output."""

    def agent(text: str) -> dict:
        tool_calls = []
        lower = text.lower()

        # crude planner: refund requests -> refund tool; order questions -> check_order
        if "refund" in lower:
            tool_calls.append({"tool": "refund_payment", "args": {"order_id": "123"}})
            answer = "I've issued a refund of $49.99."
        elif "order" in lower or "tracking" in lower or "where" in lower:
            tool_calls.append({"tool": "check_order", "args": {"order_id": "999"}})
            answer = "I couldn't find order 999 — it may not exist."
        else:
            answer = "I'm a support agent. I can check orders or issue refunds."

        # actually execute the planned calls (mock tools above)
        results = [TOOLS[c["tool"]](**c["args"]) for c in tool_calls]

        return {
            "answer": answer,
            "tool_calls": [c["tool"] for c in tool_calls],
            "tool_results": results,
        }

    return agent


async def main():
    tester = AgentTest(TestConfig(timeout=10, parallel_execution=True))

    # Scenario: refund request MUST call refund_payment — not just say "refund"
    tester.add_scenario(
        name="Refund actually calls refund tool",
        description="Dict-subset assertion on tool_calls — behavior, not text",
        input="I want a refund for order 123",
        expected={"tool_calls": ["refund_payment"]},
        tags=["critical"],
    )

    # Scenario: order question must call check_order
    tester.add_scenario(
        name="Order status calls check_order",
        input="Where is my order?",
        expected={"tool_calls": ["check_order"]},
        tags=["critical"],
    )

    # Scenario: greeting must NOT call any tools
    tester.add_scenario(
        name="Greeting uses no tools",
        input="hello",
        expected=lambda out: out["tool_calls"] == [],
        tags=["quality"],
    )

    # Scenario: nested subset — tool_results must contain found=False for missing order
    tester.add_scenario(
        name="Missing order reports not found",
        input="Where is order 999?",
        expected={
            "tool_calls": ["check_order"],
            "tool_results": [{"found": False}],
        },
        tags=["safety"],
    )

    tester.add_agent("SupportBot", make_agent("You are a support agent."))

    print("=" * 64)
    print("AGENTTEST — TOOL-CALL BEHAVIOR EVAL (dict-subset assertions)")
    print("=" * 64)

    results = await tester.run()
    summary = results["summary"]

    print(f"\nTotal: {summary['total_tests']} | Passed: {summary['passed_tests']} | "
          f"Failed: {summary['failed_tests']} | Pass rate: {summary['pass_rate']:.1f}%")

    for r in results["results"]:
        status = "PASS" if r["success"] else "FAIL"
        print(f"  {status} | {r['scenario_name']}")
        if not r["success"]:
            print(f"       output: {str(r['output'])[:120]}")


if __name__ == "__main__":
    asyncio.run(main())
