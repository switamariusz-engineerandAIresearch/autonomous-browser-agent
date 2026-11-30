"""Shared records for one agent step."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Element:
    id: str
    role: str
    name: str
    tag: str
    value: str = ""
    href: str = ""
    text: str = ""


@dataclass
class Observation:
    url: str
    title: str
    visible_text: str
    elements: list[Element] = field(default_factory=list)

    def find(self, element_id: str | None) -> Element | None:
        if not element_id:
            return None
        for element in self.elements:
            if element.id == element_id:
                return element
        return None


@dataclass
class Action:
    kind: str
    reason: str
    target_id: str | None = None
    target_name: str = ""
    text: str = ""
    expect: str = ""
    url_contains: str = ""
    text_contains: str = ""
    memory: dict[str, str] | None = None


@dataclass
class Verification:
    ok: bool
    detail: str


@dataclass
class StepRecord:
    index: int
    url: str
    action: Action
    verification: Verification


@dataclass
class RunResult:
    success: bool
    message: str
    steps: list[StepRecord]
    memory: dict[str, str]
    final_url: str = ""
    final_text: str = ""
    video_path: str = ""


@dataclass
class Pace:
    """Wall-clock pauses between phases. Zeros keep a run as fast as the browser allows."""

    observe_ms: int = 0
    reason_ms: int = 0
    verify_ms: int = 0
    type_delay_ms: int = 0
    extract_hold_ms: int = 0
    success_hold_ms: int = 0
    after_action_ms: int = 0
    intro_ms: int = 0

    @classmethod
    def recording(cls) -> Pace:
        # Tuned so a Playwright capture of the demo task lands around twenty seconds.
        return cls(
            observe_ms=350,
            reason_ms=800,
            verify_ms=380,
            type_delay_ms=40,
            extract_hold_ms=850,
            success_hold_ms=1900,
            after_action_ms=280,
            intro_ms=800,
        )
