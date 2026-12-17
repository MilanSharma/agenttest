"""
AgentTest Framework

An open-source framework for testing AI agents.
"""

from .core import AgentTest, Scenario, TestResult
from .core.test_runner import TestConfig
from .reporters import JSONReporter, ConsoleReporter

__version__ = "1.0.0"
__author__ = "Truzot"
__email__ = "hello@truzot.com"

__all__ = [
    "AgentTest",
    "Scenario",
    "TestResult",
    "TestConfig",
    "JSONReporter",
    "ConsoleReporter",
    "__version__",
    "__author__",
    "__email__",
]
