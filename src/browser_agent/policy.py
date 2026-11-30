"""Policies that turn an observation into one next action.

The default policy is a local heuristic for the Northstar demo. It does not
call a model. The optional model policy is selected when a key is configured.
"""

from __future__ import annotations

import os
import re

from browser_agent.goals import Goal
from browser_agent.llm import LLMError, LLMPolicy
from browser_agent.types import Action, Element, Observation


def exact(observation: Observation, name: str, *tags: str) -> Element | None:
    want = name.lower()
    for element in observation.elements:
        if tags and element.tag not in tags:
            continue
        if element.name.lower() == want:
            return element
    return None


def link_containing(observation: Observation, needle: str) -> Element | None:
    want = needle.lower()
    matches = []
    for element in observation.elements:
        if element.tag != "a":
            continue
        haystack = f"{element.name} {element.text}".lower()
        if want in haystack:
            matches.append(element)
    if not matches:
        return None
    matches.sort(key=lambda element: len(element.name))
    return matches[0]


def search_box(observation: Observation) -> Element | None:
    for element in observation.elements:
        if element.tag == "input" and "search" in element.name.lower():
            return element
    return None


def landmark_for(observation: Observation, patch: str) -> Element | None:
    for element in observation.elements:
        if patch in element.text and element.tag not in {"a", "button", "input", "textarea"}:
            return element
    return None


class HeuristicPolicy:
    """Observation-driven planner for the known documentation task."""

    def __init__(self, goal: Goal):
        self.goal = goal
        self.memory: dict[str, str] = {}
        self.notes: list[str] = []
        self._patch_re = re.compile(goal.patch_pattern)

    def note_failure(self, detail: str) -> None:
        self.notes.append(detail)

    def decide(self, observation: Observation) -> Action:
        if self.goal.success_text in observation.visible_text:
            return Action(
                kind="done",
                reason="The success status is visible. The goal is complete.",
                expect="Verification recorded. Goal complete.",
                text_contains=self.goal.success_text,
            )

        patch_input = exact(observation, self.goal.patch_field, "input")
        if patch_input is not None:
            return self._form_action(observation, patch_input)

        if self.goal.results_heading in observation.visible_text:
            return self._results_action(observation)

        patch = self._read_patch(observation)
        link = link_containing(observation, self.goal.verification_link)
        if patch and link is not None:
            return self._article_action(observation, patch, link)

        box = search_box(observation)
        if box is not None:
            return self._search_action(observation, box)

        return Action(kind="stuck", reason="This page has no control that advances the goal.")

    def _read_patch(self, observation: Observation) -> str:
        match = self._patch_re.search(observation.visible_text)
        return match.group(0) if match else ""

    def _form_action(self, observation: Observation, patch_input: Element) -> Action:
        remembered = self.memory.get("patch_id", "")
        if not patch_input.value.strip():
            if not remembered:
                return Action(
                    kind="stuck",
                    reason="The verification form is open, but the patch identifier has not been read.",
                )
            return Action(
                kind="type",
                reason=f"The verification form is open. Enter patch {remembered}.",
                target_id=patch_input.id,
                target_name=patch_input.name,
                text=remembered,
                expect="Patch identifier entered.",
            )
        note = exact(observation, self.goal.note_field, "textarea")
        if note is not None and note.value.strip() != self.goal.note_text:
            return Action(
                kind="type",
                reason="Enter a short operator note.",
                target_id=note.id,
                target_name=note.name,
                text=self.goal.note_text,
                expect="Operator note entered.",
            )
        submit = exact(observation, self.goal.submit_button, "button")
        if submit is None:
            return Action(kind="stuck", reason="The verification form has no submit button.")
        return Action(
            kind="click",
            reason="The form is complete. Submit the verification report.",
            target_id=submit.id,
            target_name=submit.name,
            expect="Verification report submitted.",
            text_contains=self.goal.success_text,
        )

    def _results_action(self, observation: Observation) -> Action:
        link = link_containing(observation, self.goal.result_needle)
        if link is None:
            return Action(kind="stuck", reason="The search results do not include the security release.")
        return Action(
            kind="click",
            reason="Results are in. Open the 2.4.1 security release notes.",
            target_id=link.id,
            target_name=link.name,
            expect="Opened the security release notes.",
            url_contains="2-4-1-security",
            text_contains="Patch identifier",
        )

    def _article_action(self, observation: Observation, patch: str, link: Element) -> Action:
        if self.memory.get("patch_id") != patch:
            self.memory["patch_id"] = patch
            landmark = landmark_for(observation, patch)
            return Action(
                kind="extract",
                reason=f"The notes show patch {patch}. Remember it.",
                target_id=landmark.id if landmark else None,
                target_name=landmark.name if landmark else patch,
                text=patch,
                expect=f"Captured {patch} from the notes.",
                text_contains=patch,
            )
        return Action(
            kind="click",
            reason="The patch identifier is noted. Open the verification form.",
            target_id=link.id,
            target_name=link.name,
            expect="Verification form opened.",
            url_contains="verify.html",
            text_contains="Verification report",
        )

    def _search_action(self, observation: Observation, box: Element) -> Action:
        if box.value.strip() != self.goal.query:
            if box.value.strip():
                reason = "Replace the search box with the query for the 2.4 security release."
            else:
                reason = "The search box is empty. Enter the query for the 2.4 security release."
            return Action(
                kind="type",
                reason=reason,
                target_id=box.id,
                target_name=box.name,
                text=self.goal.query,
                expect="Query entered in the search box.",
            )
        button = exact(observation, "Search", "button")
        if button is None:
            return Action(
                kind="press",
                reason="The query is in the search box. Submit it.",
                target_id=box.id,
                target_name=box.name,
                text="Enter",
                expect="Search submitted.",
                url_contains="search.html",
                text_contains=self.goal.results_heading,
            )
        return Action(
            kind="click",
            reason="The query is in the search box. Submit the search.",
            target_id=button.id,
            target_name=button.name,
            expect="Search submitted.",
            url_contains="search.html",
            text_contains=self.goal.results_heading,
        )


def select_policy(name: str, goal: Goal):
    if name == "heuristic":
        return HeuristicPolicy(goal)
    if name == "llm":
        return LLMPolicy(goal)
    if name == "auto":
        if os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY"):
            return LLMPolicy(goal)
        return HeuristicPolicy(goal)
    raise ValueError(f"Unknown policy: {name}")


__all__ = ["HeuristicPolicy", "LLMError", "LLMPolicy", "select_policy"]
