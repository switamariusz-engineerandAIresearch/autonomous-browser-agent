"""Status bar and cursor drawn on the page during a run.

The bar is marked so the observation walker ignores it. Messages are assigned
with textContent, so page text cannot be interpreted as HTML.
"""

from __future__ import annotations

INSTALL_JS = r"""
(() => {
  function install() {
    if (!document.body || document.getElementById("agent-status")) return;
    const style = document.createElement("style");
    style.setAttribute("data-agent-chrome", "true");
    style.textContent = `
      #agent-status {
        position: fixed; left: 0; right: 0; bottom: 0;
        z-index: 2147483646;
        display: flex; align-items: center; gap: 12px;
        min-height: 52px; padding: 8px 16px; box-sizing: border-box;
        background: #132228; color: #f4f7f8;
        font: 600 15px/1.35 "Segoe UI", Helvetica, Arial, sans-serif;
        pointer-events: none;
      }
      #agent-phase {
        flex: 0 0 auto;
        font-size: 12px; letter-spacing: 0.08em; font-weight: 800;
        padding: 4px 8px; border-radius: 999px; color: #fff; background: #0f6e6e;
      }
      #agent-phase.phase-observe { background: #355c78; }
      #agent-phase.phase-reason { background: #8a5a12; }
      #agent-phase.phase-act { background: #0f6e6e; }
      #agent-phase.phase-verify { background: #0f7a4a; }
      #agent-msg { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      #agent-cursor {
        position: fixed; z-index: 2147483647;
        width: 16px; height: 16px; margin: -8px 0 0 -8px;
        border: 2px solid #0b5f73; background: rgba(15, 110, 110, 0.28);
        border-radius: 50%; pointer-events: none; display: none;
      }
      #agent-cursor.on { display: block; }
      .agent-target { outline: 3px solid #0f6e6e !important; outline-offset: 3px; }
    `;
    document.head.appendChild(style);
    const bar = document.createElement("div");
    bar.id = "agent-status";
    bar.setAttribute("data-agent-chrome", "true");
    const phase = document.createElement("span");
    phase.id = "agent-phase";
    phase.textContent = "OBSERVE";
    const msg = document.createElement("span");
    msg.id = "agent-msg";
    msg.textContent = "Reading the page";
    bar.append(phase, msg);
    const cursor = document.createElement("div");
    cursor.id = "agent-cursor";
    cursor.setAttribute("data-agent-chrome", "true");
    document.body.append(bar, cursor);
    document.body.classList.add("agent-live");
    document.body.style.paddingBottom = "64px";
  }

  window.__agentInstall = install;
  window.__agentSetStatus = (phase, message) => {
    install();
    const phaseEl = document.getElementById("agent-phase");
    const msgEl = document.getElementById("agent-msg");
    phaseEl.textContent = phase;
    phaseEl.className = "phase phase-" + String(phase || "").toLowerCase();
    msgEl.textContent = message || "";
  };
  window.__agentHighlight = (id) => {
    document.querySelectorAll(".agent-target").forEach((el) => el.classList.remove("agent-target"));
    if (!id) return;
    const el = document.querySelector('[data-agent-id="' + CSS.escape(String(id)) + '"]');
    if (!el) return;
    el.classList.add("agent-target");
    const rect = el.getBoundingClientRect();
    if (rect.top < 8 || rect.bottom > window.innerHeight - 72) {
      el.scrollIntoView({block: "center", inline: "nearest"});
    }
  };
  window.__agentCursor = (id) => {
    install();
    const cursor = document.getElementById("agent-cursor");
    const el = id ? document.querySelector('[data-agent-id="' + CSS.escape(String(id)) + '"]') : null;
    if (!cursor || !el) {
      if (cursor) cursor.classList.remove("on");
      return;
    }
    const rect = el.getBoundingClientRect();
    cursor.style.left = (rect.left + rect.width / 2) + "px";
    cursor.style.top = (rect.top + rect.height / 2) + "px";
    cursor.classList.add("on");
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", install);
  } else {
    install();
  }
})();
"""


def install(page) -> None:
    page.evaluate(INSTALL_JS)


def set_status(page, phase: str, message: str) -> None:
    page.evaluate(
        "(payload) => window.__agentSetStatus(payload.phase, payload.message)",
        {"phase": phase, "message": message},
    )


def highlight(page, element_id: str | None) -> None:
    page.evaluate("(id) => window.__agentHighlight(id)", element_id)


def move_cursor(page, element_id: str | None) -> None:
    page.evaluate("(id) => window.__agentCursor(id)", element_id)
