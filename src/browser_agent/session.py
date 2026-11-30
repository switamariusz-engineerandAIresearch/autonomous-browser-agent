"""Launch a browser, serve the fixture, and run the goal loop."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import sync_playwright

from browser_agent.goals import DEMO_GOAL, Goal
from browser_agent.loop import run_loop
from browser_agent.overlay import INSTALL_JS
from browser_agent.policy import select_policy
from browser_agent.server import DocsServer
from browser_agent.types import Pace, RunResult

VIEWPORT = {"width": 1120, "height": 720}


@dataclass
class RunConfig:
    policy: str = "heuristic"
    headed: bool = False
    pace: Pace | None = None
    max_steps: int = 12
    record_dir: Path | None = None
    goal: Goal = DEMO_GOAL

    def resolved_pace(self) -> Pace:
        return self.pace if self.pace is not None else Pace()


def launch_browser(playwright, headed: bool):
    args = [
        "--disable-infobars",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--hide-scrollbars",
        "--disable-features=TranslateUI",
    ]
    kwargs = {"headless": not headed, "args": args}
    executable = os.environ.get("BROWSER_EXECUTABLE")
    if executable:
        return playwright.chromium.launch(executable_path=executable, **kwargs)
    channel = os.environ.get("BROWSER_CHANNEL", "chrome")
    try:
        return playwright.chromium.launch(channel=channel, **kwargs)
    except Exception as first_error:
        try:
            return playwright.chromium.launch(**kwargs)
        except Exception as second_error:
            raise RuntimeError(
                "Could not launch a browser. Install Google Chrome, run "
                "'python -m playwright install chromium', or set BROWSER_EXECUTABLE "
                "to a Chromium binary.\n"
                f"Chrome channel failed: {first_error}\n"
                f"Bundled Chromium failed: {second_error}"
            ) from second_error


def run_agent(config: RunConfig | None = None) -> RunResult:
    config = config or RunConfig()
    policy = select_policy(config.policy, config.goal)
    server = DocsServer()
    try:
        with sync_playwright() as playwright:
            browser = launch_browser(playwright, config.headed)
            try:
                context_kwargs = {
                    "viewport": VIEWPORT,
                    "device_scale_factor": 1,
                    "locale": "en-US",
                    "color_scheme": "light",
                }
                if config.record_dir is not None:
                    config.record_dir.mkdir(parents=True, exist_ok=True)
                    context_kwargs["record_video_dir"] = str(config.record_dir)
                    context_kwargs["record_video_size"] = VIEWPORT
                context = browser.new_context(**context_kwargs)
                page = context.new_page()
                page.set_default_timeout(10000)
                page.add_init_script(INSTALL_JS)
                video = page.video if config.record_dir is not None else None
                try:
                    page.goto(server.base_url + "/", wait_until="load")
                    result = run_loop(
                        page,
                        policy,
                        config.goal,
                        config.resolved_pace(),
                        max_steps=config.max_steps,
                    )
                except Exception:
                    _snapshot(page)
                    raise
                if not result.success:
                    _snapshot(page)
                context.close()
                if video is not None:
                    result.video_path = str(video.path())
            finally:
                browser.close()
    finally:
        server.stop()
    return result


def _snapshot(page) -> None:
    try:
        page.screenshot(path="/tmp/browser-agent-last.png")
    except Exception:
        return
