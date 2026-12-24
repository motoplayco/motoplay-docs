# MotoPlay

Public documentation and code for MotoPlay, the CarPlay and Android Auto displays for motorcycles.

## Range

- Pro 5"
- Pro Max 7"
- Ultra 5"
- Ultra 6.2" BMW
- Slim 8.1"
- Vision

Accessories: Tracker Pro and cleaning cloth. See [Compatibility](docs/compatibility.md).

## Ride analyzer

`motoplay-ride` is a dependency-free Python tool that turns a GPX track into ride statistics: distance, speed, stops, elevation gain and estimated lean angle. It works with GPX files from any source and is not part of the display firmware.

```bash
git clone https://github.com/motoplayco/motoplay-docs.git
cd motoplay-docs
python -m pip install .
motoplay-ride ride.gpx
motoplay-ride ride.gpx --json
```

It can also be used as a library:

```python
from pathlib import Path
from motoplay_ride import analyze, parse_gpx

ride = analyze(parse_gpx(Path("ride.gpx").read_text(encoding="utf-8")))
print(ride.distance_km, ride.max_lean_deg)
```

### How it works

- **GPS jumps:** fixes that imply an impossible speed are discarded.
- **Speed:** a rolling median removes isolated spikes.
- **Elevation:** changes under 3 m are treated as noise.
- **Lean angle:** estimated from speed and yaw rate, `atan(v * yaw_rate / g)`.

Lean angle is an approximation that depends on GPS quality. Do not use it for safety decisions.

### Tests

```bash
python -m unittest discover -s tests -v
```

## Links

- Store: https://motoplay.co
- Customer support: 24/7
