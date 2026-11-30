"""v3-R.2c: the CI browser outage (2026-11-03 .. 11-24).

`ubuntu-latest` moved to Ubuntu 26 from 2026-10-19; from 11-03 the single
`playwright install --with-deps chromium` step failed in about 1 s on every run,
hidden by `continue-on-error`. With no browser every cohort tool day was
VISUALS_BLOCKED and nothing was published for 12 days. These tests pin the shape
of the fix so a later edit cannot quietly undo it.
"""
import re
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "publish.yml"


def _publish_yml() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def test_publish_runner_is_pinned_not_latest():
    text = _publish_yml()
    job = text.split("  publish:", 1)[1]
    runs_on = re.search(r"^\s+runs-on:\s*(\S+)", job, re.M).group(1)
    assert runs_on != "ubuntu-latest"
    assert runs_on.startswith("ubuntu-")


def test_browser_download_does_not_depend_on_apt_half():
    text = _publish_yml()
    commands = "\n".join(l for l in text.splitlines() if not l.strip().startswith("#"))
    # one combined command skipped the browser whenever the OS-library half failed
    assert "install --with-deps" not in commands
    assert "python -m playwright install-deps chromium" in text
    assert "python -m playwright install chromium" in text


def test_browser_launch_is_checked_loudly():
    text = _publish_yml()
    assert "name: Check Chromium launches" in text
    assert "::error title=No browser::" in text
    # the check comes after the install and before the pipeline runs
    assert (text.index("python -m playwright install chromium")
            < text.index("name: Check Chromium launches")
            < text.index("name: Generate + publish a video"))


def test_an_early_cron_survives_a_twelve_hour_delay():
    text = _publish_yml()
    crons = re.findall(r'cron:\s*"(\d+) (\d+) \* \* \*"', text)
    hours = sorted(int(h) + int(m) / 60 for m, h in crons)
    # the long-form slot cut-off is 16:30 UTC; a firing 12 h late must still beat it
    assert hours[0] + 12 < 16.5
    # the original primary and retry firings are kept
    assert ("23", "12") in crons and ("53", "14") in crons
