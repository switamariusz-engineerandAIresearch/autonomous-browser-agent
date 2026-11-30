"""Turn the live page into an observation the policy can read."""

from __future__ import annotations

from playwright.sync_api import Page

from browser_agent.overlay import install
from browser_agent.types import Element, Observation

OBSERVE_JS = r"""
() => {
  const skipTags = new Set(["SCRIPT", "STYLE", "NOSCRIPT"]);

  function labelOf(el) {
    const aria = el.getAttribute("aria-label");
    if (aria && aria.trim()) return aria.trim().replace(/\s+/g, " ");
    if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") {
      if (el.id) {
        const lab = document.querySelector('label[for="' + CSS.escape(el.id) + '"]');
        if (lab && lab.innerText.trim()) return lab.innerText.trim().replace(/\s+/g, " ");
      }
      return (el.getAttribute("placeholder") || "").trim();
    }
    return (el.innerText || "").trim().replace(/\s+/g, " ");
  }

  function visibleText(node) {
    if (!node) return "";
    if (node.nodeType === Node.TEXT_NODE) return node.textContent || "";
    if (node.nodeType !== Node.ELEMENT_NODE) return "";
    const tag = node.tagName;
    if (skipTags.has(tag)) return "";
    if (node.hasAttribute("data-agent-chrome") || node.hasAttribute("hidden")) return "";
    const style = window.getComputedStyle(node);
    if (style.display === "none" || style.visibility === "hidden") return "";
    let out = "";
    for (const child of node.childNodes) out += visibleText(child);
    if (/^(ADDRESS|ARTICLE|ASIDE|BLOCKQUOTE|BR|DD|DIV|DL|DT|FIELDSET|FIGCAPTION|FIGURE|FOOTER|FORM|H1|H2|H3|H4|HEADER|HR|LI|MAIN|OL|P|PRE|SECTION|TABLE|TR|UL)$/.test(tag)) {
      out += "\n";
    }
    return out;
  }

  document.querySelectorAll("[data-agent-id]").forEach((el) => el.removeAttribute("data-agent-id"));
  const elements = [];
  let n = 0;
  document.querySelectorAll("a, button, input, textarea, select, [data-landmark]").forEach((el) => {
    if (el.closest("[data-agent-chrome]")) return;
    const rect = el.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) return;
    const id = String(n++);
    el.setAttribute("data-agent-id", id);
    const tag = el.tagName.toLowerCase();
    let role = el.getAttribute("role") || tag;
    if (tag === "input" && (el.getAttribute("type") || "").toLowerCase() === "search") {
      role = "searchbox";
    }
    elements.push({
      id: id,
      role: role,
      name: labelOf(el).slice(0, 220),
      tag: tag,
      value: ("value" in el) ? String(el.value) : "",
      href: el.getAttribute("href") || "",
      text: (el.innerText || "").trim().replace(/\s+/g, " ").slice(0, 220),
    });
  });

  const text = visibleText(document.body).replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
  return {title: document.title || "", text: text.slice(0, 8000), elements: elements};
}
"""


def observe(page: Page) -> Observation:
    install(page)
    raw = page.evaluate(OBSERVE_JS)
    elements = [
        Element(
            id=item["id"],
            role=item["role"],
            name=item["name"],
            tag=item["tag"],
            value=item.get("value") or "",
            href=item.get("href") or "",
            text=item.get("text") or "",
        )
        for item in raw["elements"]
    ]
    return Observation(
        url=page.url,
        title=raw["title"],
        visible_text=raw["text"],
        elements=elements,
    )


def read_value(page: Page, element_id: str | None) -> str:
    if not element_id:
        return ""
    return page.evaluate(
        """(id) => {
          const el = document.querySelector('[data-agent-id="' + CSS.escape(String(id)) + '"]');
          if (!el || !("value" in el)) return "";
          return String(el.value);
        }""",
        element_id,
    )
