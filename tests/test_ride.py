import contextlib
import io
import json
import math
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from motoplay_ride import GpxError, TrackPoint, analyze, parse_gpx
from motoplay_ride.cli import main
from motoplay_ride.geo import EARTH_RADIUS_M, angle_delta

START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def point(second, north=0.0, east=0.0, elevation=None):
    """Build a fix from metre offsets around (0, 0)."""
    return TrackPoint(
        math.degrees(north / EARTH_RADIUS_M),
        math.degrees(east / EARTH_RADIUS_M),
        START + timedelta(seconds=second),
        elevation,
    )


def to_gpx(points):
    body = "".join(
        f'<trkpt lat="{p.lat}" lon="{p.lon}">'
        f"<time>{p.time.isoformat()}</time></trkpt>"
        for p in points
    )
    return (
        '<gpx xmlns="http://www.topografix.com/GPX/1/1">'
        f"<trk><trkseg>{body}</trkseg></trk></gpx>"
    )


class AnalysisTests(unittest.TestCase):
    def test_constant_speed(self):
        ride = analyze([[point(t, north=20 * t) for t in range(101)]])
        self.assertAlmostEqual(ride.distance_km, 2.0, places=3)
        self.assertAlmostEqual(ride.average_moving_speed_kmh, 72, places=2)
        self.assertAlmostEqual(ride.max_lean_deg, 0, places=2)

    def test_gps_jump_is_ignored(self):
        track = [point(t, north=20 * t) for t in range(20)]
        track[10] = point(10, north=50_000)
        ride = analyze([track])
        self.assertAlmostEqual(ride.distance_km, 0.38, places=3)

    def test_stop_detection(self):
        track = [point(t, north=20 * min(t, 10)) for t in range(101)]
        ride = analyze([track])
        self.assertEqual(len(ride.stops), 1)
        self.assertEqual(ride.stops[0].duration_s, 90)
        self.assertEqual(ride.moving_time_s, 10)

    def test_lean_on_constant_radius_turn(self):
        speed, radius = 20.0, 80.0
        track = [
            point(
                t,
                radius * math.sin(speed * t / radius),
                radius * math.cos(speed * t / radius),
            )
            for t in range(40)
        ]
        expected = math.degrees(math.atan(speed**2 / (radius * 9.80665)))
        self.assertAlmostEqual(
            analyze([track]).max_lean_deg, expected, delta=0.5
        )

    def test_elevation_noise_is_filtered(self):
        heights = [100, 101, 99, 101, 110, 109, 120]
        track = [
            point(t, north=20 * t, elevation=h) for t, h in enumerate(heights)
        ]
        self.assertEqual(analyze([track]).elevation_gain_m, 20)

    def test_angle_wraps_around(self):
        delta = angle_delta(math.radians(350), math.radians(10))
        self.assertAlmostEqual(math.degrees(delta), 20)


class GpxTests(unittest.TestCase):
    def test_round_trip(self):
        track = [point(t, north=20 * t) for t in range(5)]
        self.assertEqual(parse_gpx(to_gpx(track)), [track])

    def test_rejects_invalid_documents(self):
        for text in ("<gpx", "<kml/>", "<gpx/>", "<!DOCTYPE gpx><gpx/>"):
            with self.subTest(text=text), self.assertRaises(GpxError):
                parse_gpx(text)


class CliTests(unittest.TestCase):
    def test_json_output(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ride.gpx"
            path.write_text(to_gpx([point(t, 20 * t) for t in range(11)]))
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main([str(path), "--json"]), 0)
        data = json.loads(output.getvalue())
        self.assertAlmostEqual(data["distance_km"], 0.2, places=3)


if __name__ == "__main__":
    unittest.main()
