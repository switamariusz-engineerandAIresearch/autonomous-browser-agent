"""Command line entry points."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from browser_agent.llm import LLMError
from browser_agent.loop import format_trace
from browser_agent.media import export_demo
from browser_agent.session import RunConfig, run_agent
from browser_agent.types import Pace


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="browser-agent",
        description="Run a goal-driven browser agent against the local Northstar docs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run the Northstar documentation task")
    run.add_argument("--policy", choices=("auto", "heuristic", "llm"), default="auto")
    run.add_argument("--headed", action="store_true", help="Show the browser window")
    run.add_argument("--pace", action="store_true", help="Pause on each phase so a person can follow the run")
    run.add_argument("--max-steps", type=int, default=12)

    record = sub.add_parser("record-demo", help="Record the demo to docs/demo.mp4 and docs/demo.gif")
    record.add_argument("--output-dir", default="docs")
    record.add_argument("--headed", action="store_true", help="Show the browser window while recording")
    record.add_argument("--max-steps", type=int, default=12)

    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            _cmd_run(args)
        else:
            _cmd_record(args)
    except LLMError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


def _cmd_run(args) -> None:
    result = run_agent(
        RunConfig(
            policy=args.policy,
            headed=args.headed,
            pace=Pace.recording() if args.pace else Pace(),
            max_steps=args.max_steps,
        )
    )
    print(format_trace(result))
    raise SystemExit(0 if result.success else 1)


def _cmd_record(args) -> None:
    output_dir = Path(args.output_dir)
    print("Policy: heuristic (local, no model call)")
    with tempfile.TemporaryDirectory(prefix="browser-agent-video-") as tmp:
        result = run_agent(
            RunConfig(
                policy="heuristic",
                headed=args.headed,
                pace=Pace.recording(),
                max_steps=args.max_steps,
                record_dir=Path(tmp),
            )
        )
        print(format_trace(result))
        if not result.success or not result.video_path:
            raise SystemExit("Demo run did not succeed, so no recording was written.")
        mp4, gif, duration = export_demo(Path(result.video_path), output_dir)
    print(f"Wrote {mp4} ({duration:.1f}s)")
    print(f"Wrote {gif}")
