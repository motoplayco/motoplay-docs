"""Namespace-agnostic GPX track parser."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from .geo import TrackPoint


class GpxError(ValueError):
    """Raised when a document is not a usable GPX track."""


def _local_name(tag: object) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _parse_time(text: str) -> datetime:
    value = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _parse_point(node: ET.Element) -> TrackPoint | None:
    fields = {_local_name(child.tag): child.text for child in node}
    if not fields.get("time"):
        return None
    try:
        lat, lon = float(node.attrib["lat"]), float(node.attrib["lon"])
        elevation = float(fields["ele"]) if fields.get("ele") else None
        time = _parse_time(fields["time"])
    except (KeyError, ValueError) as exc:
        raise GpxError(f"invalid track point: {exc}") from exc
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise GpxError(f"coordinates out of range: {lat}, {lon}")
    return TrackPoint(lat, lon, time, elevation)


def parse_gpx(document: str) -> list[list[TrackPoint]]:
    """Return one list of points per track segment.

    Points without a timestamp are skipped, as are points that do not move
    forward in time. Segments left with fewer than two points are dropped.
    """
    if "<!DOCTYPE" in document.upper():
        raise GpxError("document type declarations are not allowed")
    try:
        root = ET.fromstring(document.encode("utf-8"))
    except ET.ParseError as exc:
        raise GpxError(f"malformed XML: {exc}") from exc
    if _local_name(root.tag) != "gpx":
        raise GpxError("root element is not <gpx>")

    segments: list[list[TrackPoint]] = []
    for node in root.iter():
        if _local_name(node.tag) != "trkseg":
            continue
        points: list[TrackPoint] = []
        for child in node:
            if _local_name(child.tag) != "trkpt":
                continue
            point = _parse_point(child)
            if point and (not points or point.time > points[-1].time):
                points.append(point)
        if len(points) >= 2:
            segments.append(points)
    if not segments:
        raise GpxError("no timestamped track segments found")
    return segments
