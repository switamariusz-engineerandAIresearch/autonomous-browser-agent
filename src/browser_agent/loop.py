"""observe → reason → act → verify, until the goal is confirmed or the step limit hits."""

from __future__ import annotations

from urllib.parse import urlparse

from playwright.sync_api import Page

from browser_agent.actions import perform_click, perform_press, perform_type
from browser_agent.goals import Goal
from browser_agent.observe import observe, read_value
from browser_agent.overlay import highlight, move_cursor, set_status
from browser_agent.types import Action, Pace, RunResult, StepRecord, Verification
from browser_agent.verify import verify_done, verify_extract, verify_transition, verify_type


def format_trace(result: RunResult) -> str:
    lines: list[str] = []
    for step in result.steps:
        mark = "ok" if step.verification.ok else "FAILED"
        action = step.action
        if action.kind == "type":
            detail = f'type "{action.text}" into {action.target_name}'
        elif action.kind == "extract":
            detail = f"extract {action.text}"
        elif action.kind == "done":
            detail = "done"
        else:
            detail = f"{action.kind} {action.target_name or action.text}".rstrip()
        path = urlparse(step.url).path or "/"
        lines.append(f"[{step.index}] {path}  {detail}")
        lines.append(f"    reason  {action.reason}")
        lines.append(f"    verify  {mark}  {step.verification.detail}")
    status = "success" if result.success else "failed"
    lines.append(f"{status}: {result.message}")
    patch = result.memory.get("patch_id")
    if patch:
        lines.append(f"patch: {patch}")
    return "\n".join(lines)


def _hold(page: Page, milliseconds: int) -> None:
    if milliseconds > 0:
        page.wait_for_timeout(milliseconds)


def _short_title(title: str) -> str:
    return title.split(" · ")[0].strip() or "page"


def _finish(policy, steps: list[StepRecord], success: bool, message: str, observation) -> RunResult:
    return RunResult(
        success=success,
        message=message,
        steps=steps,
        memory=dict(getattr(policy, "memory", {}) or {}),
        final_url=observation.url if observation else "",
        final_text=observation.visible_text if observation else "",
    )


def run_loop(page: Page, policy, goal: Goal, pace: Pace, max_steps: int = 12) -> RunResult:
    set_status(page, "OBSERVE", goal.intro)
    _hold(page, pace.intro_ms)

    steps: list[StepRecord] = []
    failures = 0
    latest = None

    for index in range(1, max_steps + 1):
        latest = observe(page)
        highlight(page, None)
        move_cursor(page, None)
        set_status(page, "OBSERVE", f"Step {index} · {_short_title(latest.title)}")
        _hold(page, pace.observe_ms)

        action = policy.decide(latest)
        if action.kind == "stuck":
            verification = Verification(ok=False, detail=action.reason)
            steps.append(StepRecord(index, latest.url, action, verification))
            return _finish(policy, steps, False, action.reason, latest)

        set_status(page, "REASON", f"Step {index} · {action.reason}")
        highlight(page, action.target_id)
        move_cursor(page, action.target_id)
        _hold(page, pace.reason_ms)

        if action.kind == "done":
            verification = verify_done(action, latest, goal.success_text)
            set_status(page, "VERIFY", f"Step {index} · {verification.detail}")
            _hold(page, pace.success_hold_ms if verification.ok else pace.verify_ms)
            steps.append(StepRecord(index, latest.url, action, verification))
            if verification.ok:
                return _finish(policy, steps, True, "Recorded the patch verification.", latest)
            return _finish(policy, steps, False, verification.detail, latest)

        set_status(page, "ACT", f"Step {index} · {action.reason}")
        verification = _act_and_verify(page, action, latest, pace)
        set_status(page, "VERIFY", f"Step {index} · {verification.detail}")
        _hold(page, pace.verify_ms)
        steps.append(StepRecord(index, latest.url, action, verification))

        if verification.ok:
            failures = 0
            continue
        failures += 1
        note = getattr(policy, "note_failure", None)
        if note:
            note(verification.detail)
        if failures >= 2:
            latest = observe(page)
            return _finish(policy, steps, False, "Stopped after repeated verification failures.", latest)

    latest = latest or observe(page)
    return _finish(policy, steps, False, "Stopped after the step limit.", latest)


def _act_and_verify(page: Page, action: Action, before, pace: Pace) -> Verification:
    if action.kind == "type":
        perform_type(page, action, pace)
        return verify_type(action, read_value(page, action.target_id))
    if action.kind == "extract":
        _hold(page, pace.extract_hold_ms)
        return verify_extract(action, before)
    if action.kind == "click":
        perform_click(page, action)
        _hold(page, pace.after_action_ms)
        after = observe(page)
        return verify_transition(action, before, after)
    if action.kind == "press":
        perform_press(page, action)
        _hold(page, pace.after_action_ms)
        after = observe(page)
        return verify_transition(action, before, after)
    return Verification(ok=False, detail=f"Unknown action {action.kind}.")
