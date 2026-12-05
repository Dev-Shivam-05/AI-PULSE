"""growth C6: the MAIC explainer board is hooked into the clones' long-form, behind `explainers`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import ai_pipeline as ap  # noqa: E402
from factverse import explainer  # noqa: E402


def test_c6_writer_is_asked_for_the_board_only_when_the_switch_is_on(monkeypatch):
    monkeypatch.setenv("EXPLAINERS", "0")
    assert explainer.WRITER_RULE not in ap._output_contract("8-10", "40-60")
    monkeypatch.setenv("EXPLAINERS", "1")
    out = ap._output_contract("8-10", "40-60")
    assert explainer.WRITER_RULE in out and '"explainer":{' in out


def test_c6_rewrite_passes_carry_the_board():
    assert "explainer" in ap._CARRY
