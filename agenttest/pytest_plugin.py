"""
pytest integration for AgentTest.

Auto-loaded when truzot-agenttest is installed. Provides an
``agenttest`` fixture that returns a ready-to-use AgentTest instance.
"""

import pytest

from .core import AgentTest


@pytest.fixture
def agenttest() -> AgentTest:
    """Provide an AgentTest instance for use in pytest tests."""
    return AgentTest()
