from browser_agent.types import Action, Observation
from browser_agent.verify import verify_done, verify_extract, verify_transition, verify_type


def test_type_matches_the_field_value():
    action = Action(kind="type", reason="type", text="2.4 security release", expect="Query entered.")
    assert verify_type(action, "2.4 security release").ok
    assert not verify_type(action, "other").ok


def test_click_requires_the_expected_url_and_text():
    action = Action(
        kind="click",
        reason="open",
        url_contains="verify.html",
        text_contains="Verification report",
        expect="Verification form opened.",
    )
    before = Observation(url="http://127.0.0.1/article", title="", visible_text="notes")
    good = Observation(url="http://127.0.0.1/verify.html", title="", visible_text="Verification report")
    bad = Observation(url="http://127.0.0.1/article", title="", visible_text="notes")
    assert verify_transition(action, before, good).ok
    assert not verify_transition(action, before, bad).ok


def test_extract_and_done():
    page = Observation(url="http://127.0.0.1/a", title="", visible_text="Patch NST-SEC-1842")
    extract = Action(kind="extract", reason="read", text="NST-SEC-1842")
    assert verify_extract(extract, page).ok
    done = Action(kind="done", reason="stop", expect="Goal complete.")
    success = Observation(url="http://127.0.0.1/v", title="", visible_text="Verification recorded")
    assert verify_done(done, success, "Verification recorded").ok
    assert not verify_done(done, page, "Verification recorded").ok
