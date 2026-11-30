import pytest

from browser_agent.llm import LLMError, parse_action


def test_parse_fenced_json():
    action = parse_action(
        """```json
        {"kind": "click", "target_id": "4", "text": "", "reason": "Open the notes.", "memory": {"patch_id": "NST-SEC-1842"}}
        ```"""
    )
    assert action.kind == "click"
    assert action.target_id == "4"
    assert action.memory == {"patch_id": "NST-SEC-1842"}
    assert action.reason == "Open the notes."


def test_parse_rejects_unknown_kind():
    with pytest.raises(LLMError):
        parse_action('{"kind": "hover", "target_id": "1"}')
