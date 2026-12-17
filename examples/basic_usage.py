"""
AgentTest Framework Example

This example demonstrates how to use the AgentTest framework to test AI agents.
"""

import asyncio
from agenttest import AgentTest, JSONReporter, ConsoleReporter


async def basic_example():
    """Basic example of using AgentTest."""
    print("AgentTest Framework Example\n")

    # Initialize test framework
    test = AgentTest()

    # Add test scenarios - expected can be a substring or a callable
    test.add_scenario(
        name="API Error Recovery",
        description="Test agent handling of API failures",
        input="Handle API timeout gracefully",
        expected="retry with backoff"
    )

    test.add_scenario(
        name="Rate Limit Handling",
        description="Test agent response to rate limiting",
        input="Handle 429 rate limit errors",
        expected="wait and retry"
    )

    # Add a mock agent
    async def mock_agent(input_text):
        # Simulate agent processing
        await asyncio.sleep(0.1)

        if "timeout" in input_text.lower():
            return "Agent handled timeout with retry with backoff logic"
        elif "429" in input_text or "rate limit" in input_text.lower():
            return "Agent handled rate limit - will wait and retry"

        return "Agent processed input successfully"

    test.add_agent("MockAgent", mock_agent)

    # Run tests
    print("Running tests...\n")
    results = await test.run()

    # Display results
    print("Test Results:\n")
    print(f"Total Tests: {results['summary']['total_tests']}")
    print(f"Passed: {results['summary']['passed_tests']}")
    print(f"Failed: {results['summary']['failed_tests']}")
    print(f"Pass Rate: {results['summary']['pass_rate']:.1f}%")
    print(f"Duration: {results['duration']:.2f}s\n")

    # Export results
    json_reporter = JSONReporter("test_results.json")
    json_reporter.save_report(results["results"], results["summary"])
    print("Results saved to test_results.json\n")

    console_reporter = ConsoleReporter(True)
    console_reporter.print_report(results["results"], results["summary"])


async def custom_evaluator_example():
    """Example using a callable evaluator for precise assertions."""
    print("\nCustom Evaluator Example\n")

    test = AgentTest()

    test.add_scenario(
        name="Returns valid JSON",
        description="Agent output must be parseable JSON with a 'status' key",
        input="Summarize the incident report",
        expected=lambda out: '"status"' in out and ("success" in out or "ok" in out.lower()),
    )

    async def json_agent(input_text):
        await asyncio.sleep(0.05)
        return '{"status": "ok", "summary": "Incident resolved"}'

    test.add_agent("JSONAgent", json_agent)

    results = await test.run()
    print(f"Pass Rate: {results['summary']['pass_rate']:.1f}%")


async def custom_agent_example():
    """Example with a custom agent."""
    print("\nCustom Agent Example\n")

    # Initialize test framework
    test = AgentTest()

    # Add multiple test scenarios
    scenarios = [
        {
            "name": "Data Processing",
            "description": "Test agent data processing capabilities",
            "input": "Process customer data and generate report",
            "expected": "processing completed"
        },
        {
            "name": "Error Handling",
            "description": "Test agent error handling",
            "input": "Handle invalid input gracefully",
            "expected": "error handled"
        },
        {
            "name": "Performance",
            "description": "Test agent performance under load",
            "input": "Process 100 requests simultaneously",
            "expected": "performance good"
        },
    ]

    for scenario in scenarios:
        test.add_scenario(**scenario)

    # Add custom agent
    async def custom_agent(input_text):
        start_time = asyncio.get_event_loop().time()

        # Simulate processing
        await asyncio.sleep(0.5)

        processing_time = asyncio.get_event_loop().time() - start_time

        if "invalid" in input_text.lower():
            return "error handled: invalid input rejected gracefully"
        elif processing_time > 0.3:
            return "processing completed but performance good enough"

        return "processing completed successfully"

    test.add_agent("CustomAgent", custom_agent)

    # Run tests
    results = await test.run()

    print("Performance Results:")
    print(f"Average Duration: {results['summary']['avg_duration']:.3f}s")
    print(f"Pass Rate: {results['summary']['pass_rate']:.1f}%")


async def main():
    """Run all examples."""
    try:
        await basic_example()
        await custom_evaluator_example()
        await custom_agent_example()

        print("\nAll examples completed successfully!")
    except Exception as e:
        print(f"Error running examples: {e}")


if __name__ == "__main__":
    asyncio.run(main())
