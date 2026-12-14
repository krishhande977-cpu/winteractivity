"""Quick smoke test for DeployBot MCP Server tools."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server  # noqa: E402


def main():
    print("1. get_repository_stats:")
    stats = json.loads(server.get_repository_stats())
    print(f"   Found {len(stats)} repositories")

    print("2. get_recent_builds:")
    recent = json.loads(server.get_recent_builds(limit=3))
    print(f"   Retrieved {len(recent)} recent builds")

    print("3. get_failed_builds:")
    failed = json.loads(server.get_failed_builds(limit=3))
    print(f"   Retrieved {len(failed)} failed builds")

    if failed:
        bid = failed[0]["build_id"]
        print(f"4. get_build_details({bid}):")
        details = json.loads(server.get_build_details(bid))
        print(f"   Workflow: {details['workflow_name']}")

        print(f"5. get_failure_analysis({bid}):")
        analysis = json.loads(server.get_failure_analysis(bid))
        print(f"   Category: {analysis.get('error_category')} | Severity: {analysis.get('severity')}")


if __name__ == "__main__":
    main()
