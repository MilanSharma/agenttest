"""
Console reporter for AgentTest framework.
"""

from typing import Any, Dict, List


class ConsoleReporter:
    """
    Console reporter for test results.
    
    This reporter displays test results in the console.
    """
    
    def __init__(self, verbose: bool = True):
        """
        Initialize console reporter.
        
        Args:
            verbose: Whether to show detailed output
        """
        self.verbose = verbose
    
    def generate_report(self, results: List[Dict[str, Any]], summary: Dict[str, Any]) -> str:
        """
        Generate console report.
        
        Args:
            results: List of test results
            summary: Test summary statistics
            
        Returns:
            Console output string
        """
        output = []
        
        # Header
        output.append("=" * 60)
        output.append("AGENTTEST RESULTS")
        output.append("=" * 60)
        output.append("")
        
        # Summary
        output.append("SUMMARY")
        output.append("-" * 40)
        output.append(f"Total Tests: {summary.get('total_tests', 0)}")
        output.append(f"Passed: {summary.get('passed_tests', 0)}")
        output.append(f"Failed: {summary.get('failed_tests', 0)}")
        output.append(f"Pass Rate: {summary.get('pass_rate', 0):.1f}%")
        output.append(f"Total Duration: {summary.get('total_duration', 0):.2f}s")
        output.append("")
        
        # Agent stats
        if summary.get('agent_stats'):
            output.append("AGENT STATISTICS")
            output.append("-" * 40)
            for agent_name, stats in summary['agent_stats'].items():
                output.append(f"{agent_name}:")
                output.append(f"  Total: {stats['total']}")
                output.append(f"  Passed: {stats['passed']}")
                output.append(f"  Failed: {stats['failed']}")
                output.append("")
        
        # Detailed results
        if self.verbose:
            output.append("DETAILED RESULTS")
            output.append("-" * 40)
            for result in results:
                status = "PASS" if result.get('success', False) else "FAIL"
                output.append(f"{status} | {result.get('agent_name', 'Unknown')} | {result.get('scenario_name', 'Unknown')}")
                output.append(f"  Input: {result.get('input', '')}")
                output.append(f"  Expected: {result.get('expected', '')}")
                output.append(f"  Output: {result.get('output', '')}")
                if result.get('error'):
                    output.append(f"  Error: {result.get('error', '')}")
                output.append(f"  Duration: {result.get('duration', 0):.2f}s")
                output.append("")
        
        output.append("=" * 60)
        
        return "\n".join(output)
    
    def print_report(self, results: List[Dict[str, Any]], summary: Dict[str, Any]) -> None:
        """
        Print console report.
        
        Args:
            results: List of test results
            summary: Test summary statistics
        """
        report = self.generate_report(results, summary)
        print(report)
