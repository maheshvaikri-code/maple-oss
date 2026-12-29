"""Keep the supervised pilot on the required application path."""

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).parents[1] / ".github/workflows/applications.yml"


def test_studio_pilot_requires_real_browser_and_ui_matrix() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    job = workflow["jobs"]["applications"]
    assert not job.get("continue-on-error")
    (step,) = [s for s in job["steps"] if "studio-pilot.mjs" in s.get("run", "")]
    assert set(step) == {"name", "run"}
    lines = step["run"].splitlines()
    assert "node apps/maple-web/tests/studio-operations29.mjs" in lines
    assert "node apps/maple-web/tests/studio-pilot.mjs --ui" in lines
