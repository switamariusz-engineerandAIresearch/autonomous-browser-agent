"""Optional model policy. Unused unless a key is set or --policy llm is chosen."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from browser_agent.goals import Goal
from browser_agent.types import Action, Observation

SYSTEM_PROMPT = """Choose the next browser action for the stated goal.
Reply with one JSON object and no other text:
{
  "kind": "click" | "type" | "press" | "extract" | "done",
  "target_id": "element id or empty string",
  "text": "text to type, key to press, or value to extract",
  "reason": "one sentence",
  "memory": {}
}
Use only target_id values from the observation.
Choose done only when the success text is visible.
When an identifier the goal needs is visible, extract it before leaving the page.
"""


class LLMError(RuntimeError):
    pass


def _api_key() -> str:
    key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        raise LLMError("Set LLM_API_KEY or OPENAI_API_KEY to use the model policy.")
    return key


def parse_action(raw: str) -> Action:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMError("The model did not return JSON.") from exc
    if not isinstance(data, dict):
        raise LLMError("The model response must be a JSON object.")
    kind = data.get("kind")
    if kind not in {"click", "type", "press", "extract", "done"}:
        raise LLMError(f"Unsupported action kind: {kind}")
    memory = data.get("memory") or {}
    if not isinstance(memory, dict):
        raise LLMError("memory must be an object.")
    target = data.get("target_id")
    return Action(
        kind=kind,
        reason=str(data.get("reason") or "").strip(),
        target_id=str(target) if target else None,
        text=str(data.get("text") or ""),
        memory={str(key): str(value) for key, value in memory.items()},
    )


def build_messages(goal: Goal, observation: Observation, memory: dict[str, str], notes: list[str]) -> list[dict[str, str]]:
    payload = {
        "goal": goal.description,
        "success_text": goal.success_text,
        "memory": memory,
        "recent_failures": notes[-3:],
        "url": observation.url,
        "title": observation.title,
        "visible_text": observation.visible_text[:4000],
        "elements": [
            {
                "id": element.id,
                "tag": element.tag,
                "role": element.role,
                "name": element.name,
                "value": element.value,
                "text": element.text,
            }
            for element in observation.elements
        ],
    }
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(payload, indent=2)},
    ]


def chat(messages: list[dict[str, str]]) -> str:
    key = _api_key()
    base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    body = json.dumps({"model": model, "temperature": 0, "messages": messages}).encode()
    request = urllib.request.Request(
        f"{base}/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        raise LLMError(f"Model request failed with HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"Model request failed: {exc.reason}.") from exc
    try:
        return payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError("Model response did not include a message.") from exc


class LLMPolicy:
    def __init__(self, goal: Goal):
        self.goal = goal
        self.memory: dict[str, str] = {}
        self.notes: list[str] = []

    def note_failure(self, detail: str) -> None:
        self.notes.append(detail)

    def decide(self, observation: Observation) -> Action:
        raw = chat(build_messages(self.goal, observation, self.memory, self.notes))
        action = parse_action(raw)
        if action.memory:
            self.memory.update(action.memory)
        if action.target_id:
            element = observation.find(action.target_id)
            if element is None:
                raise LLMError(f"The model chose element {action.target_id}, which is not on the page.")
            action.target_name = element.name
        if not action.reason:
            action.reason = "The model chose the next step."
        return action
