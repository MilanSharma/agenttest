"""
Command-line interface for AgentTest framework.
"""

import argparse
import asyncio
import importlib.util
import sys
from pathlib import Path

from . import __version__
from .core import AgentTest, Scenario
from .core.test_runner import TestConfig
from .reporters import ConsoleReporter


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="AgentTest - AI Agent Testing Framework",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  agenttest demo                          Run the built-in demo
  agenttest run --file my_tests.py        Run scenarios+agents from a Python file
  agenttest version                       Show version

A test file should define:
  scenarios = [ {"name": ..., "input": ..., "expected": ...}, ... ]
  agents    = { "AgentName": callable_or_async_fn, ... }
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    subparsers.add_parser("demo", help="Run built-in demo")
    subparsers.add_parser("version", help="Show version")

    upload_parser = subparsers.add_parser(
        "upload", help="Upload a JSON report to AgentTest Cloud"
    )
    upload_parser.add_argument("--file", default="test_results.json",
                               help="JSON report from 'agenttest run --format json'")
    upload_parser.add_argument("--api-url", default="https://www.truzot.com",
                               help="AgentTest Cloud API base URL")
    upload_parser.add_argument("--token", default=None,
                               help="API token (or set AGENTTEST_TOKEN)")
    upload_parser.add_argument("--repo", default=None,
                               help="owner/name (or set GITHUB_REPOSITORY)")
    upload_parser.add_argument("--branch", default=None)
    upload_parser.add_argument("--base", default=None,
                               help="Base branch for pass-rate diffing (e.g. main)")
    upload_parser.add_argument("--pr", type=int, default=None,
                               help="Pull request number")

    run_parser = subparsers.add_parser("run", help="Run tests from a Python file")
    run_parser.add_argument("--file", required=True, help="Path to a Python file defining scenarios and agents")
    run_parser.add_argument("--output", default=None,
                            help="Output file (default: test_results.<ext> matching --format)")
    run_parser.add_argument("--format", choices=["json", "csv", "html", "junit"], default="json",
                            help="Export format for --output")
    run_parser.add_argument("--agent", help="Run only this agent")
    run_parser.add_argument("--quiet", action="store_true", help="Hide per-scenario details")
    run_parser.add_argument("--no-fail", action="store_true",
                            help="Always exit 0, even when tests fail")
    run_parser.add_argument("--timeout", type=int, default=None,
                            help="Per-scenario timeout in seconds (default: 30)")
    run_parser.add_argument("--retries", type=int, default=None,
                            help="Attempts per scenario (default: 3)")
    run_parser.add_argument("--max-workers", type=int, default=None,
                            help="Max concurrent scenarios (default: 4)")
    run_parser.add_argument("--tags", default=None,
                            help="Comma-separated tags — only run matching scenarios")

    args = parser.parse_args()

    if args.command == "demo":
        from .demo import run_demo
        asyncio.run(run_demo())
    elif args.command == "run":
        run_tests(args)
    elif args.command == "upload":
        upload_results(args)
    elif args.command == "version":
        print(f"AgentTest v{__version__}")
    else:
        parser.print_help()
        sys.exit(1)


def _load_test_module(filepath: str):
    """Import a Python file that defines scenarios and agents."""
    path = Path(filepath).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Test file not found: {filepath}")

    # Let the test file do local imports (e.g. `from my_agent import agent`)
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location("agenttest_user_tests", path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load test file: {filepath}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(path.parent))


def run_tests(args):
    """Run tests defined in a Python file."""
    try:
        module = _load_test_module(args.file)

        scenarios = getattr(module, "scenarios", None)
        agents = getattr(module, "agents", None)

        if not scenarios:
            raise ValueError("Test file must define a 'scenarios' list")
        if not agents:
            raise ValueError("Test file must define an 'agents' dict")

        # A test file may define its own TestConfig; CLI flags override it.
        config = getattr(module, "config", None)
        if config is None:
            config = TestConfig()
        for attr, val in (("timeout", args.timeout), ("retry_attempts", args.retries),
                          ("max_workers", args.max_workers)):
            if val is not None:
                setattr(config, attr, val)

        test = AgentTest(config)

        for s in scenarios:
            if isinstance(s, Scenario):
                test.add_scenario(s)
            else:
                test.add_scenario(**s)

        for name, agent in agents.items():
            test.add_agent(name, agent)

        tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else None
        results = asyncio.run(test.run(agent_name=args.agent, tags=tags))
        summary = results["summary"]

        ConsoleReporter(verbose=not args.quiet).print_report(results["results"], summary)

        export = test.export_results(format=args.format)
        ext = {"json": "json", "csv": "csv", "html": "html", "junit": "xml"}[args.format]
        output_path = args.output or f"test_results.{ext}"
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(export)
        print(f"\nReport saved to {output_path}")

        if summary.get("failed_tests", 0) > 0 and not args.no_fail:
            sys.exit(1)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def upload_results(args):
    """Upload a JSON report to AgentTest Cloud."""
    import json as _json
    import os
    import urllib.error
    import urllib.request

    token = args.token or os.environ.get("AGENTTEST_TOKEN")
    repo = args.repo or os.environ.get("GITHUB_REPOSITORY")
    if not token:
        print("Error: provide --token or set AGENTTEST_TOKEN", file=sys.stderr)
        sys.exit(1)
    if not repo:
        print("Error: provide --repo or set GITHUB_REPOSITORY", file=sys.stderr)
        sys.exit(1)

    path = Path(args.file)
    if not path.exists():
        print(f"Error: report file not found: {args.file}", file=sys.stderr)
        sys.exit(1)

    report = _json.loads(path.read_text(encoding="utf-8"))
    payload = _json.dumps({
        "repo": repo,
        "branch": args.branch or os.environ.get("GITHUB_REF_NAME"),
        "base_branch": args.base,
        "pr_number": args.pr,
        "commit_sha": os.environ.get("GITHUB_SHA"),
        "report": report,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{args.api_url.rstrip('/')}/api/agenttest/upload",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = _json.loads(resp.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        print(f"Upload failed (HTTP {e.code}): {detail}", file=sys.stderr)
        sys.exit(1)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"Upload failed: cannot reach {args.api_url} ({e})", file=sys.stderr)
        sys.exit(1)

    print(f"Uploaded run {body.get('run_id')} for {repo}")
    diff = body.get("diff")
    if diff:
        delta = diff.get("pass_rate_delta", 0)
        sign = "+" if delta >= 0 else ""
        print(f"Pass rate: {diff.get('baseline_pass_rate', 0):.1f}% -> "
              f"{report.get('summary', {}).get('pass_rate', 0):.1f}% ({sign}{delta:.1f}%)")
        for f in diff.get("new_failures", []):
            print(f"  NEW FAILURE vs base: {f}")


if __name__ == "__main__":
    main()
