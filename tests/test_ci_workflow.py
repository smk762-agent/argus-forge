"""CI's own workflow: a read-only token, and no push to dev or main left without a finished run."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _ci() -> dict:
    return yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))


def test_ci_runs_with_a_read_only_token() -> None:
    workflow = _ci()
    assert workflow["permissions"] == {"contents": "read"}
    assert not [name for name, job in workflow["jobs"].items() if "permissions" in job]  # no job widens it


def test_ci_cancels_only_a_pull_requests_superseded_run() -> None:
    concurrency = _ci()["concurrency"]
    assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
    # A push needs a group of its own too: GitHub drops a queued run that shares one, whatever the flag says.
    assert concurrency["group"] == "ci-${{ github.event_name == 'pull_request' && github.ref || github.sha }}"
