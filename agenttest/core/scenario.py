"""
Test scenario definition for AgentTest framework.
"""

from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class Scenario:
    """
    Test scenario definition.

    Attributes:
        name: Name of the test scenario
        description: Description of what the test covers
        input: Input data for the agent
        expected: Expected output or behavior
        tags: Optional tags for categorization
        metadata: Optional metadata for additional information
    """
    name: str
    description: str = ""
    input: Any = ""
    expected: Any = ""
    tags: list = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert scenario to dictionary."""
        return {
            "name": self.name,
            "description": self.description,
            "input": self.input,
            "expected": self.expected,
            "tags": self.tags,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Scenario':
        """Create scenario from dictionary."""
        return cls(
            name=data["name"],
            description=data.get("description", ""),
            input=data.get("input", ""),
            expected=data.get("expected", ""),
            tags=data.get("tags", []),
            metadata=data.get("metadata", {})
        )
