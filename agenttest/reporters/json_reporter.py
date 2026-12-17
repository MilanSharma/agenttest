"""
JSON reporter for AgentTest framework.
"""

import json
from typing import Any, Dict, List
from datetime import datetime

from .. import __version__


class JSONReporter:
    """
    JSON reporter for test results.
    
    This reporter generates JSON output for test results.
    """
    
    def __init__(self, filename: str = "test_results.json", indent: int = 2):
        """
        Initialize JSON reporter.
        
        Args:
            filename: Output filename
            indent: JSON indentation level
        """
        self.filename = filename
        self.indent = indent
    
    def generate_report(self, results: List[Dict[str, Any]], summary: Dict[str, Any]) -> str:
        """
        Generate JSON report.
        
        Args:
            results: List of test results
            summary: Test summary statistics
            
        Returns:
            JSON string
        """
        report = {
            "summary": summary,
            "results": results,
            "timestamp": datetime.now().isoformat(),
            "version": __version__
        }
        
        return json.dumps(report, indent=self.indent)
    
    def save_report(self, results: List[Dict[str, Any]], summary: Dict[str, Any]) -> str:
        """
        Save JSON report to file.
        
        Args:
            results: List of test results
            summary: Test summary statistics
            
        Returns:
            Filename of saved report
        """
        json_content = self.generate_report(results, summary)
        
        with open(self.filename, 'w', encoding='utf-8') as f:
            f.write(json_content)
        
        return self.filename
