import pytest

from browser_agent.goals import DEMO_GOAL
from browser_agent.llm import LLMError
from browser_agent.policy import HeuristicPolicy, select_policy
from browser_agent.types import Element, Observation


def element(**kwargs) -> Element:
    data = {"id": "1", "role": "a", "name": "", "tag": "a", "value": "", "href": "", "text": ""}
    data.update(kwargs)
    return Element(**data)


def obs(text="", elements=None, url="http://127.0.0.1/", title="Page") -> Observation:
    return Observation(url=url, title=title, visible_text=text, elements=elements or [])


def test_heuristic_walks_the_demo_from_observations():
    policy = HeuristicPolicy(DEMO_GOAL)
    home = obs(
        "Northstar Platform Documentation",
        [
            element(id="1", tag="a", name="Getting started"),
            element(id="2", tag="a", name="Security"),
            element(id="3", tag="input", role="searchbox", name="Search documentation", value=""),
            element(id="4", tag="button", name="Search"),
        ],
        title="Northstar Docs",
    )
    first = policy.decide(home)
    assert first.kind == "type"
    assert first.text == DEMO_GOAL.query
    assert first.target_id == "3"

    filled = obs(
        "Northstar Platform Documentation",
        [
            element(id="3", tag="input", role="searchbox", name="Search documentation", value=DEMO_GOAL.query),
            element(id="4", tag="button", name="Search"),
        ],
    )
    second = policy.decide(filled)
    assert second.kind == "click"
    assert second.target_name == "Search"
    assert second.url_contains == "search.html"

    results = obs(
        "Search results\n3 pages match",
        [
            element(id="1", tag="input", name="Search documentation", value=DEMO_GOAL.query),
            element(id="2", tag="button", name="Search"),
            element(
                id="3",
                tag="a",
                name="Best match 2.4.1 Security Release Notes Security fix",
                href="/releases/2-4-1-security.html",
            ),
            element(id="4", tag="a", name="2.4 upgrade guide How to move a cluster"),
            element(id="5", tag="a", name="Security bulletin archive Older bulletins"),
        ],
    )
    third = policy.decide(results)
    assert third.kind == "click"
    assert third.target_id == "3"

    article = obs(
        "2.4.1 Security Release Notes\nPatch identifier\nNST-SEC-1842\nSubmit verification",
        [
            element(id="1", tag="input", name="Search documentation", value=""),
            element(id="2", tag="button", name="Search"),
            element(id="3", tag="p", name="NST-SEC-1842", text="NST-SEC-1842"),
            element(id="4", tag="a", name="Submit verification", href="/verify.html"),
        ],
    )
    fourth = policy.decide(article)
    assert fourth.kind == "extract"
    assert fourth.text == "NST-SEC-1842"
    assert fourth.target_id == "3"
    assert policy.memory["patch_id"] == "NST-SEC-1842"
    fifth = policy.decide(article)
    assert fifth.kind == "click"
    assert fifth.target_name == "Submit verification"

    form_elements = [
        element(id="1", tag="input", name="Search documentation", value=""),
        element(id="2", tag="input", name="Patch identifier", value=""),
        element(id="3", tag="textarea", name="Operator note", value=""),
        element(id="4", tag="button", name="Submit report"),
    ]
    form = obs("Verification report\nEnter the patch identifier", form_elements, url="http://127.0.0.1/verify.html")
    sixth = policy.decide(form)
    assert sixth.kind == "type"
    assert sixth.text == "NST-SEC-1842"
    form_elements[1].value = "NST-SEC-1842"
    seventh = policy.decide(form)
    assert seventh.kind == "type"
    assert seventh.text == DEMO_GOAL.note_text
    form_elements[2].value = DEMO_GOAL.note_text
    eighth = policy.decide(form)
    assert eighth.kind == "click"
    assert eighth.target_name == "Submit report"
    assert eighth.text_contains == "Verification recorded"

    done = obs("Verification recorded\nNST-SEC-1842\nThe 2.4.1 security release is confirmed.")
    ninth = policy.decide(done)
    assert ninth.kind == "done"


def test_form_without_a_remembered_patch_stops():
    policy = HeuristicPolicy(DEMO_GOAL)
    action = policy.decide(
        obs(
            "Verification report",
            [element(id="2", tag="input", name="Patch identifier", value="")],
        )
    )
    assert action.kind == "stuck"


def test_missing_security_result_stops():
    policy = HeuristicPolicy(DEMO_GOAL)
    action = policy.decide(obs("Search results\nNo pages match", []))
    assert action.kind == "stuck"


def test_unrelated_page_stops():
    policy = HeuristicPolicy(DEMO_GOAL)
    action = policy.decide(obs("Nothing useful here", [element(id="1", tag="a", name="Home")]))
    assert action.kind == "stuck"


def test_auto_policy_without_a_key_is_local(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    policy = select_policy("auto", DEMO_GOAL)
    assert isinstance(policy, HeuristicPolicy)


def test_model_policy_requires_a_key(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    policy = select_policy("llm", DEMO_GOAL)
    with pytest.raises(LLMError):
        policy.decide(obs("hello"))
