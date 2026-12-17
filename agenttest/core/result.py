"""
Test result definition for AgentTest framework.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional
from datetime import datetime


@dataclass
class TestResult:
    """
    Test result for a single scenario.
    
    Attributes:
        agent_name: Name of the agent that was tested
        scenario_name: Name of the test scenario
        input: Input data used for the test
        expected: Expected output or behavior
        output: Actual output from the agent
        success: Whether the test passed
        duration: Time taken to execute the test
        error: Error message if test failed
        timestamp: When the test was executed
    """
    agent_name: str
    scenario_name: str
    input: Any
    expected: Any
    output: Any
    success: bool
    duration: float
    error: Optional[str] = None
    attempts: int = 1
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    @staticmethod
    def _safe(value: Any) -> Any:
        """Convert values that aren't JSON-serializable to strings."""
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, (list, tuple)):
            return [TestResult._safe(v) for v in value]
        if isinstance(value, dict):
            return {str(k): TestResult._safe(v) for k, v in value.items()}
        if callable(value):
            return f"<callable {getattr(value, '__name__', value)!r}>"
        return str(value)

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary."""
        return {
            "agent_name": self.agent_name,
            "scenario_name": self.scenario_name,
            "input": self._safe(self.input),
            "expected": self._safe(self.expected),
            "output": self._safe(self.output),
            "success": self.success,
            "duration": self.duration,
            "error": self.error,
            "attempts": self.attempts,
            "timestamp": self.timestamp
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TestResult':
        """Create result from dictionary."""
        return cls(
            agent_name=data["agent_name"],
            scenario_name=data["scenario_name"],
            input=data["input"],
            expected=data["expected"],
            output=data["output"],
            success=data["success"],
            duration=data["duration"],
            error=data.get("error"),
            attempts=data.get("attempts", 1),
            timestamp=data.get("timestamp", datetime.now().isoformat())
        )
