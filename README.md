![Northstar docs demo: the agent searches, opens the 2.4.1 security notes, reads patch NST-SEC-1842, and submits verification](docs/demo.gif)

Playwright recording of one uninterrupted run (22.1 seconds). A full-resolution copy is in [docs/demo.mp4](docs/demo.mp4).

# Autonomous browser agent

A small goal-driven browser agent. Each step it reads the page, chooses one action, performs it with Playwright, and checks that the page moved the way that action required.

The checked-in clip is the demo task on a local documentation site this repo serves:

1. Search for the 2.4 security release.
2. Open **2.4.1 Security Release Notes**, past the upgrade guide and the bulletin archive.
3. Read the patch identifier on that page (`NST-SEC-1842`).
4. Submit it, with a short operator note, on the verification form.

The default policy is a deterministic heuristic for that task, so the run needs no API key. A second policy can call an OpenAI-compatible chat endpoint when you set a key.

## The loop

```
observe → reason → act → verify
   ^                          |
   +-------- next step -------+
```

| Phase | What it does | Where |
| --- | --- | --- |
| Observe | Collect the URL, visible text, and the controls on the page (links, buttons, fields, landmarks). The status bar is excluded. | `observe.py` |
| Reason | Pick a single next action from that snapshot and from memory (the patch id, once read). | `policy.py` or `llm.py` |
| Act | Click, type, or press a key through Playwright. Extract only stores a value that is already on the page. | `actions.py` |
| Verify | Compare the field value, the URL, or the next snapshot with what the action was supposed to achieve. Two failures in a row stop the run. | `verify.py` |

The cycle lives in `loop.py`. The heuristic does not replay a fixed list of URLs. On the home page it types because the search box is empty. On the results page it clicks the notes because that link is present and the other results do not match. On the release page it reads the identifier before it will open the form. On the form it types the value it remembered. It stops only when the success status is visible.

## Layout

```
src/browser_agent/
  loop.py        observe / reason / act / verify
  observe.py     page snapshot
  policy.py      local heuristic and policy selection
  llm.py         optional chat-completions policy
  actions.py     Playwright actions
  verify.py      post-action checks
  server.py      local Northstar docs
  session.py     browser launch
  cli.py
fixtures/northstar/   pages and stylesheet for the demo site
docs/demo.gif         recording embedded above
docs/demo.mp4         same recording, full resolution
tests/
```

## Run the agent

Requires Python 3.11+ and Google Chrome (or another Chromium, via `BROWSER_EXECUTABLE`).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
browser-agent run
```

`browser-agent run` finishes in a headless window and prints each phase. Add `--headed` to watch it, or `--pace` to pause on observe, reason, act, and verify. `--policy auto` (the default) uses the heuristic unless `LLM_API_KEY` or `OPENAI_API_KEY` is set.

```bash
pytest
```

A successful trace looks like this:

```
[1] /  type "2.4 security release" into Search documentation
    reason  The search box is empty. Enter the query for the 2.4 security release.
    verify  ok  Query entered in the search box.
[2] /  click Search
    reason  The query is in the search box. Submit the search.
    verify  ok  Search submitted.
[3] /search.html  click 2.4.1 Security Release Notes
    reason  Results are in. Open the 2.4.1 security release notes.
    verify  ok  Opened the security release notes.
[4] /releases/2-4-1-security.html  extract NST-SEC-1842
    reason  The notes show patch NST-SEC-1842. Remember it.
    verify  ok  Captured NST-SEC-1842 from the notes.
[5] /releases/2-4-1-security.html  click Submit verification
    reason  The patch identifier is noted. Open the verification form.
    verify  ok  Verification form opened.
[6] /verify.html  type "NST-SEC-1842" into Patch identifier
    reason  The verification form is open. Enter patch NST-SEC-1842.
    verify  ok  Patch identifier entered.
[7] /verify.html  type "Confirmed from the 2.4.1 notes." into Operator note
    reason  Enter a short operator note.
    verify  ok  Operator note entered.
[8] /verify.html  click Submit report
    reason  The form is complete. Submit the verification report.
    verify  ok  Verification report submitted.
[9] /verify.html  done
    reason  The success status is visible. The goal is complete.
    verify  ok  Verification recorded. Goal complete.
```

## Record the demo again

Recording uses Playwright's video of the browser, then ffmpeg writes `docs/demo.mp4` and `docs/demo.gif`. Install Playwright's ffmpeg once (`python -m playwright install ffmpeg`) in addition to a system ffmpeg. The command always uses the local heuristic, so a key in the environment does not change the clip.

```bash
browser-agent record-demo
```

Pauses live on `Pace.recording` in `src/browser_agent/types.py` and are what keep the capture near twenty seconds. `--output-dir` changes the destination. `--headed` shows the window on a machine that has a display; the default records headless, which is how the files in `docs/` were captured.

## Optional model policy

Set a key and point at any chat-completions endpoint. The model receives the goal, the current snapshot, and memory, and must return one JSON action.

```bash
export LLM_API_KEY=...
export LLM_BASE_URL=https://api.openai.com/v1   # optional
export LLM_MODEL=gpt-4o-mini                    # optional
browser-agent run --policy llm
```

`OPENAI_API_KEY` is accepted as an alias of `LLM_API_KEY`. `--policy heuristic` forces the local planner even when a key is present. `--policy auto` uses the model only when a key is set.

`BROWSER_CHANNEL` (default `chrome`) and `BROWSER_EXECUTABLE` choose the browser. `BROWSER_AGENT_FIXTURES` can point at another copy of the Northstar site.
