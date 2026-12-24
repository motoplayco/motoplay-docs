"""Ride metrics: distance, speed, stops, climbing and estimated lean."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from statistics import median
from typing import Iterable, Sequence

from .geo import TrackPoint, angle_delta, bearing_rad, distance_m

GRAVITY = 9.80665


@dataclass(frozen=True, slots=True)
class AnalysisConfig:
    """Tunable thresholds. Speeds are in m/s, times in s, heights in m."""

    max_speed: float = 90.0
    stop_speed: float = 1.0
    min_stop_duration: float = 60.0
    climb_threshold: float = 3.0
    min_lean_speed: float = 5.0
    smoothing_window: int = 5

    def __post_init__(self) -> None:
        if self.smoothing_window < 1 or self.smoothing_window % 2 == 0:
            raise ValueError("smoothing_window must be a positive odd number")


@dataclass(frozen=True, slots=True)
class Stop:
    start: datetime
    duration_s: float
    lat: float
    lon: float


@dataclass(frozen=True, slots=True)
class RideSummary:
    distance_km: float
    moving_time_s: float
    stopped_time_s: float
    average_moving_speed_kmh: float
    max_speed_kmh: float
    elevation_gain_m: float
    max_lean_deg: float
    stops: tuple[Stop, ...]


@dataclass(frozen=True, slots=True)
class _Leg:
    start: TrackPoint
    duration: float
    distance: float
    heading: float

    @property
    def speed(self) -> float:
        return self.distance / self.duration


def _build_legs(points: Sequence[TrackPoint], max_speed: float) -> list[_Leg]:
    """Join consecutive fixes, discarding fixes that imply a GPS jump."""
    legs: list[_Leg] = []
    previous = points[0]
    for point in points[1:]:
        seconds = (point.time - previous.time).total_seconds()
        metres = distance_m(previous, point)
        if metres / seconds > max_speed:
            continue
        heading = bearing_rad(previous, point)
        legs.append(_Leg(previous, seconds, metres, heading))
        previous = point
    return legs


def _rolling_median(values: Sequence[float], window: int) -> list[float]:
    half = window // 2
    return [
        median(values[max(0, i - half) : i + half + 1])
        for i in range(len(values))
    ]


def _find_stops(legs: Iterable[_Leg], config: AnalysisConfig) -> list[Stop]:
    stops: list[Stop] = []
    first: _Leg | None = None
    elapsed = 0.0

    def flush() -> None:
        if first and elapsed >= config.min_stop_duration:
            origin = first.start
            stops.append(Stop(origin.time, elapsed, origin.lat, origin.lon))

    for leg in legs:
        if leg.speed < config.stop_speed:
            first = first or leg
            elapsed += leg.duration
        else:
            flush()
            first, elapsed = None, 0.0
    flush()
    return stops


def _elevation_gain(points: Iterable[TrackPoint], threshold: float) -> float:
    """Sum climbs, ignoring changes smaller than the threshold."""
    gain = 0.0
    reference: float | None = None
    for point in points:
        if point.elevation is None:
            continue
        if reference is None:
            reference = point.elevation
        delta = point.elevation - reference
        if abs(delta) >= threshold:
            gain += max(0.0, delta)
            reference = point.elevation
    return gain


def _max_lean(legs: Sequence[_Leg], config: AnalysisConfig) -> float:
    """Estimate peak lean from tan(lean) = speed * yaw_rate / g."""
    leans = [0.0]
    for a, b in zip(legs, legs[1:]):
        speed = (a.speed + b.speed) / 2
        if min(a.speed, b.speed) < config.min_lean_speed:
            leans.append(0.0)
            continue
        seconds = (a.duration + b.duration) / 2
        yaw_rate = angle_delta(a.heading, b.heading) / seconds
        leans.append(math.degrees(math.atan(speed * yaw_rate / GRAVITY)))
    return max(map(abs, _rolling_median(leans, config.smoothing_window)))


def analyze(
    segments: Iterable[Sequence[TrackPoint]],
    config: AnalysisConfig | None = None,
) -> RideSummary:
    """Summarise a ride. Gaps between segments are not counted."""
    config = config or AnalysisConfig()
    distance = moving = stopped = gain = top_speed = lean = 0.0
    stops: list[Stop] = []

    for points in segments:
        if len(points) < 2:
            continue
        gain += _elevation_gain(points, config.climb_threshold)
        legs = _build_legs(points, config.max_speed)
        if not legs:
            continue
        for leg in legs:
            if leg.speed < config.stop_speed:
                stopped += leg.duration
            else:
                moving += leg.duration
                distance += leg.distance
        speeds = [leg.speed for leg in legs]
        smoothed = _rolling_median(speeds, config.smoothing_window)
        top_speed = max(top_speed, *smoothed)
        lean = max(lean, _max_lean(legs, config))
        stops.extend(_find_stops(legs, config))

    return RideSummary(
        distance_km=distance / 1000,
        moving_time_s=moving,
        stopped_time_s=stopped,
        average_moving_speed_kmh=distance / moving * 3.6 if moving else 0.0,
        max_speed_kmh=top_speed * 3.6,
        elevation_gain_m=gain,
        max_lean_deg=lean,
        stops=tuple(stops),
    )
