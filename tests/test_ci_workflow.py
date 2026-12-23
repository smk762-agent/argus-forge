"""The CI workflows: a read-only token for ci.yml, and no push to dev or main left without a finished run."""

from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _ci() -> dict:
    return _load(WORKFLOWS / "ci.yml")


def _runs_on_a_branch_push(workflow: dict) -> bool:
    on = workflow[True]  # YAML 1.1 reads the `on:` key as a boolean
    if not isinstance(on, dict):
        return "push" in ([on] if isinstance(on, str) else on)
    if "push" not in on:
        return False
    filters = set(on["push"] or {})
    return not filters or filters != {"tags"}


def test_ci_runs_with_a_read_only_token() -> None:
    workflow = _ci()
    assert workflow["permissions"] == {"contents": "read"}
    assert not [name for name, job in workflow["jobs"].items() if "permissions" in job]  # no job widens it


def test_ci_cancels_only_a_pull_requests_superseded_run() -> None:
    concurrency = _ci()["concurrency"]
    assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
    # A push needs a group of its own too: GitHub drops a queued run that shares one, whatever the flag says.
    assert concurrency["group"] == "ci-${{ github.ref }}-${{ github.event_name != 'pull_request' && github.sha || '' }}"


def test_no_other_concurrency_reaches_a_branch_push() -> None:
    checked = {path.name: _load(path) for path in sorted(WORKFLOWS.glob("*.y*ml"))}
    checked = {name: workflow for name, workflow in checked.items() if _runs_on_a_branch_push(workflow)}
    assert "ci.yml" in checked and len(checked) > 1  # the filter still finds the branch workflows
    found = [name for name, workflow in checked.items() if name != "ci.yml" and "concurrency" in workflow]
    found += [
        f"{name}:{job}"
        for name, workflow in checked.items()
        for job, body in workflow["jobs"].items()
        if "concurrency" in body
    ]
    assert found == []  # ci.yml's top-level block, checked above, is the only one
