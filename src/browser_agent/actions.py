"""Playwright actions. Each one does a single thing the policy asked for."""

from __future__ import annotations

from playwright.sync_api import Page

from browser_agent.types import Action, Pace


def _locator(page: Page, element_id: str | None):
    if not element_id:
        raise RuntimeError("The action has no target element.")
    locator = page.locator(f'[data-agent-id="{element_id}"]')
    locator.wait_for(state="visible", timeout=5000)
    return locator


def perform_type(page: Page, action: Action, pace: Pace) -> None:
    locator = _locator(page, action.target_id)
    if pace.type_delay_ms > 0:
        locator.click()
        locator.fill("")
        locator.press_sequentially(action.text, delay=pace.type_delay_ms)
    else:
        locator.fill(action.text)


def perform_click(page: Page, action: Action) -> None:
    _locator(page, action.target_id).click()
    try:
        page.wait_for_load_state("load", timeout=5000)
    except Exception:
        page.wait_for_load_state("domcontentloaded", timeout=5000)


def perform_press(page: Page, action: Action) -> None:
    locator = _locator(page, action.target_id)
    locator.press(action.text or "Enter")
    try:
        page.wait_for_load_state("load", timeout=5000)
    except Exception:
        page.wait_for_load_state("domcontentloaded", timeout=5000)
