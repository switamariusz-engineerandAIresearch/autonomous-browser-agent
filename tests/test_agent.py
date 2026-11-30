import re

from browser_agent.loop import format_trace
from browser_agent.server import fixture_root
from browser_agent.session import RunConfig, run_agent
from browser_agent.types import Pace


def test_agent_completes_the_northstar_task():
    article = (fixture_root() / "pages" / "article.html").read_text(encoding="utf-8")
    patch = re.search(r"NST-SEC-\d+", article).group(0)
    result = run_agent(RunConfig(policy="heuristic", pace=Pace(), max_steps=12))
    assert result.success, format_trace(result)
    assert result.memory["patch_id"] == patch
    assert [step.action.kind for step in result.steps] == [
        "type",
        "click",
        "click",
        "extract",
        "click",
        "type",
        "type",
        "click",
        "done",
    ]
    assert all(step.verification.ok for step in result.steps)
    assert "Verification recorded" in result.final_text
    assert patch in result.final_text
    assert "verify.html" in result.final_url
