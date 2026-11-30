"""Turn a Playwright video into an mp4 and a GIF."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def _require_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise SystemExit("ffmpeg and ffprobe are required to export the demo recording.")


def probe_duration(path: Path) -> float:
    output = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    )
    return float(output.strip())


def export_demo(webm: Path, output_dir: Path) -> tuple[Path, Path, float]:
    _require_ffmpeg()
    if not webm.is_file() or webm.stat().st_size < 1000:
        raise SystemExit("Playwright did not produce a video. Check that the browser can record.")
    output_dir.mkdir(parents=True, exist_ok=True)
    mp4 = output_dir / "demo.mp4"
    gif = output_dir / "demo.gif"
    palette = output_dir / ".demo-palette.png"
    subprocess.check_call(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(webm),
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-crf",
            "20",
            str(mp4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    scale = "fps=8,scale=900:-1:flags=lanczos"
    subprocess.check_call(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mp4),
            "-vf",
            f"{scale},palettegen=stats_mode=diff",
            str(palette),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.check_call(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mp4),
            "-i",
            str(palette),
            "-lavfi",
            f"{scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
            str(gif),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    palette.unlink(missing_ok=True)
    return mp4, gif, probe_duration(mp4)
