"""Geodesic primitives on a spherical Earth."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

EARTH_RADIUS_M = 6_371_008.8


@dataclass(frozen=True, slots=True)
class TrackPoint:
    """A timestamped GPS fix. Elevation is in metres, if known."""

    lat: float
    lon: float
    time: datetime
    elevation: float | None = None


def distance_m(a: TrackPoint, b: TrackPoint) -> float:
    """Return the great-circle distance in metres (haversine)."""
    phi1, phi2 = math.radians(a.lat), math.radians(b.lat)
    dphi = phi2 - phi1
    dlambda = math.radians(b.lon - a.lon)
    h = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, h)))


def bearing_rad(a: TrackPoint, b: TrackPoint) -> float:
    """Return the initial bearing from a to b in radians."""
    phi1, phi2 = math.radians(a.lat), math.radians(b.lat)
    dlambda = math.radians(b.lon - a.lon)
    y = math.sin(dlambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - (
        math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    )
    return math.atan2(y, x)


def angle_delta(start: float, end: float) -> float:
    """Return the signed shortest rotation between two angles in radians."""
    return (end - start + math.pi) % (2 * math.pi) - math.pi
