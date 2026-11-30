"""The demo goal.

The heuristic policy is written for this task. It still has to read the patch
identifier off the release notes; only the identifier's shape is known ahead
of time.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Goal:
    name: str
    description: str
    intro: str
    query: str
    result_needle: str
    results_heading: str
    verification_link: str
    patch_field: str
    note_field: str
    note_text: str
    submit_button: str
    success_text: str
    patch_pattern: str


DEMO_GOAL = Goal(
    name="northstar-security-verification",
    description=(
        "Search the Northstar documentation for the 2.4 security release, "
        "open the matching release notes, read the patch identifier, and "
        "submit it on the verification form with a short operator note."
    ),
    intro="Goal: find the 2.4 security patch and submit verification.",
    query="2.4 security release",
    result_needle="Security Release Notes",
    results_heading="Search results",
    verification_link="Submit verification",
    patch_field="Patch identifier",
    note_field="Operator note",
    note_text="Confirmed from the 2.4.1 notes.",
    submit_button="Submit report",
    success_text="Verification recorded",
    patch_pattern=r"NST-SEC-\d+",
)
