"""Check that an action had the effect the policy expected."""

from __future__ import annotations

import re

from browser_agent.types import Action, Observation, Verification


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def verify_type(action: Action, typed_value: str) -> Verification:
    ok = typed_value.strip() == action.text.strip()
    if ok:
        detail = action.expect or "The field contains the expected text."
    else:
        detail = "The field does not contain the expected text."
    return Verification(ok=ok, detail=detail)


def verify_extract(action: Action, before: Observation) -> Verification:
    ok = bool(action.text) and action.text in before.visible_text
    if ok:
        detail = action.expect or f"Captured {action.text} from the page."
    else:
        detail = "The value to extract is not on the page."
    return Verification(ok=ok, detail=detail)


def verify_transition(action: Action, before: Observation, after: Observation) -> Verification:
    checks: list[bool] = []
    if action.url_contains:
        checks.append(action.url_contains in after.url)
    if action.text_contains:
        checks.append(action.text_contains in after.visible_text)
    if checks:
        ok = all(checks)
    else:
        ok = before.url != after.url or normalize(before.visible_text) != normalize(after.visible_text)
    if ok:
        detail = action.expect or "The page updated."
    else:
        detail = "The page did not reach the expected state."
    return Verification(ok=ok, detail=detail)


def verify_done(action: Action, observation: Observation, success_text: str) -> Verification:
    ok = success_text in observation.visible_text
    if ok:
        detail = action.expect or "Goal complete."
    else:
        detail = "The success status is not on the page."
    return Verification(ok=ok, detail=detail)
