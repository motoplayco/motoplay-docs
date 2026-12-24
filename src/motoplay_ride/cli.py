"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Sequence

from .analysis import RideSummary, analyze
from .gpx import GpxError, parse_gpx


def _format_duration(seconds: float) -> str:
    minutes, secs = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{secs:02}"


def _format_text(ride: RideSummary) -> str:
    rows = [
        ("Distance", f"{ride.distance_km:.2f} km"),
        ("Moving time", _format_duration(ride.moving_time_s)),
        ("Stopped time", _format_duration(ride.stopped_time_s)),
        ("Average speed", f"{ride.average_moving_speed_kmh:.1f} km/h"),
        ("Max speed", f"{ride.max_speed_kmh:.1f} km/h"),
        ("Elevation gain", f"{ride.elevation_gain_m:.0f} m"),
        ("Max lean (est.)", f"{ride.max_lean_deg:.0f} deg"),
        ("Stops", str(len(ride.stops))),
    ]
    return "\n".join(f"{label:<16} {value}" for label, value in rows)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="motoplay-ride", description="Analyse a motorcycle ride."
    )
    parser.add_argument("file", type=Path, help="path to a GPX file")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)

    try:
        ride = analyze(parse_gpx(args.file.read_text(encoding="utf-8-sig")))
    except (OSError, UnicodeDecodeError, GpxError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(asdict(ride), default=str, indent=2))
    else:
        print(_format_text(ride))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
