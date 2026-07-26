"""Render a Home Assistant weather forecast into an Oasis / Sisyphus Theta-Rho pattern.

A ``.thr`` file is a plain-text list of ``theta rho`` pairs, one per line:

* ``theta`` -- absolute angle in **radians**, accumulating across full turns
  (it only ever increases; it is not wrapped back into ``[0, 2*pi)``).
* ``rho``   -- normalized radius in ``[0, 1]`` (``0`` = center, ``1`` = outer edge).

The table draws a single continuous path through the points -- every move
between two vertices is an Archimedean spiral -- so the output must be **one
unbroken stroke**, which is exactly what both Sisyphus tables and the Oasis
expect.  By convention a track starts and ends on ``rho`` of ``0`` or ``1``.

Design
------
The forecast is encoded as a *weather spiral*: a tight spiral winding from the
center out to the edge whose radius "breathes" with temperature -- warm periods
bulge the ring outward, cool periods pull it inward -- with an optional fine
ripple whose strength tracks precipitation probability.

To keep the stroke clean the breathing amplitude is expressed as a *fraction of
the ring spacing* (the radial gap between successive turns).  As long as the
temperature and precipitation contributions together stay below one ring
spacing, neighbouring turns can never cross, so the result is always a valid,
non-self-intersecting single path.  The modulation is tapered to zero at both
ends with a ``sin(pi * t)`` envelope, which also guarantees the track starts
exactly at ``rho = 0`` and ends exactly at ``rho = 1``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Mapping, Sequence, Tuple, Union

Number = Union[int, float]
Point = Tuple[float, float]


@dataclass
class ForecastPoint:
    """A single forecast sample.

    Only ``temperature`` drives the geometry; ``precipitation_probability``
    (0-100, or 0-1) adds an optional ripple.  Extra forecast fields such as
    ``condition`` or ``datetime`` are accepted and ignored by
    :meth:`from_mapping` so a raw Home Assistant forecast entry can be passed
    straight through.
    """

    temperature: float
    precipitation_probability: float = 0.0

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> "ForecastPoint":
        temp = _first_present(data, ("temperature", "temp", "native_temperature"))
        if temp is None:
            raise ValueError(
                "forecast entry is missing a temperature "
                f"(keys present: {sorted(data.keys())!r})"
            )
        precip = _first_present(
            data, ("precipitation_probability", "precipitation", "precip")
        )
        return cls(
            temperature=float(temp),
            precipitation_probability=float(precip) if precip is not None else 0.0,
        )


@dataclass
class SpiralConfig:
    """Geometry knobs for the weather spiral.

    Attributes
    ----------
    turns:
        Number of full revolutions from center to edge.  More turns = a denser,
        finer spiral (and a longer draw time).
    samples_per_turn:
        Vertices emitted per revolution.  Higher = smoother curve, bigger file.
    temp_amplitude:
        Peak temperature breathing, as a fraction of one ring spacing.
    precip_amplitude:
        Peak precipitation ripple, as a fraction of one ring spacing.
    precip_frequency:
        Ripple cycles per revolution.
    start_at_center:
        If ``True`` the spiral runs center -> edge (rho 0 -> 1); otherwise
        edge -> center (rho 1 -> 0).  Both satisfy the "ends on 0 or 1" rule.
    """

    turns: float = 8.0
    samples_per_turn: int = 180
    temp_amplitude: float = 0.35
    precip_amplitude: float = 0.18
    precip_frequency: float = 6.0
    start_at_center: bool = True

    def validate(self) -> None:
        if self.turns <= 0:
            raise ValueError("turns must be > 0")
        if self.samples_per_turn < 3:
            raise ValueError("samples_per_turn must be >= 3")
        if self.temp_amplitude < 0 or self.precip_amplitude < 0:
            raise ValueError("amplitudes must be >= 0")
        if self.temp_amplitude + self.precip_amplitude >= 1.0:
            # Keeping the combined breathing under one ring spacing is what
            # guarantees successive turns never cross.
            raise ValueError(
                "temp_amplitude + precip_amplitude must stay below 1.0 "
                "(fractions of ring spacing) to avoid self-intersection"
            )


def _first_present(data: Mapping[str, object], keys: Sequence[str]):
    for key in keys:
        if key in data and data[key] is not None:
            return data[key]
    return None


def _coerce_points(
    points: Sequence[Union[ForecastPoint, Mapping[str, object]]]
) -> List[ForecastPoint]:
    coerced: List[ForecastPoint] = []
    for entry in points:
        if isinstance(entry, ForecastPoint):
            coerced.append(entry)
        elif isinstance(entry, Mapping):
            coerced.append(ForecastPoint.from_mapping(entry))
        else:
            raise TypeError(f"unsupported forecast entry type: {type(entry)!r}")
    if not coerced:
        raise ValueError("need at least one forecast point")
    return coerced


def _sample(values: Sequence[float], t: float) -> float:
    """Linearly interpolate ``values`` (positioned at ``i/(n-1)``) at ``t`` in [0, 1]."""
    n = len(values)
    if n == 1:
        return float(values[0])
    x = t * (n - 1)
    i = int(math.floor(x))
    if i >= n - 1:
        return float(values[-1])
    frac = x - i
    return float(values[i]) * (1.0 - frac) + float(values[i + 1]) * frac


def _normalize_temps(temps: Sequence[float]):
    lo, hi = min(temps), max(temps)
    span = hi - lo
    if span <= 1e-9:
        return (lambda t: 0.0), lo, hi
    # Map coldest -> -1 (pull in), hottest -> +1 (bulge out).
    return (lambda t: 2.0 * (_sample(temps, t) - lo) / span - 1.0), lo, hi


def _normalize_precip(precips: Sequence[float]):
    hi = max(precips) if precips else 0.0
    # Accept either 0-1 probabilities or 0-100 percentages.
    scale = 100.0 if hi > 1.0 else 1.0
    return lambda t: max(0.0, min(1.0, _sample(precips, t) / scale)) if scale else 0.0


def render_points(
    points: Sequence[Union[ForecastPoint, Mapping[str, object]]],
    config: SpiralConfig | None = None,
) -> List[Point]:
    """Return the ``(theta, rho)`` vertices of the weather spiral.

    ``theta`` accumulates monotonically; ``rho`` is clamped to ``[0, 1]`` and
    the endpoints are forced to exactly ``0``/``1`` (see module docstring).
    """
    config = config or SpiralConfig()
    config.validate()
    pts = _coerce_points(points)

    temps = [p.temperature for p in pts]
    precips = [p.precipitation_probability for p in pts]
    temp_norm, _, _ = _normalize_temps(temps)
    precip_norm = _normalize_precip(precips)

    total_samples = max(2, int(round(config.turns * config.samples_per_turn)))
    ring_spacing = 1.0 / config.turns
    amp_temp = config.temp_amplitude * ring_spacing
    amp_precip = config.precip_amplitude * ring_spacing
    two_pi = 2.0 * math.pi

    vertices: List[Point] = []
    for k in range(total_samples + 1):
        t = k / total_samples
        theta = t * config.turns * two_pi
        base = t if config.start_at_center else (1.0 - t)
        envelope = math.sin(math.pi * t)  # 0 at both ends, 1 in the middle
        rho = (
            base
            + amp_temp * envelope * temp_norm(t)
            + amp_precip * envelope * precip_norm(t) * math.sin(config.precip_frequency * theta)
        )
        rho = min(1.0, max(0.0, rho))
        vertices.append((theta, rho))

    # Force exact endpoints so the track begins/ends on rho 0 or 1.
    first_rho, last_rho = (0.0, 1.0) if config.start_at_center else (1.0, 0.0)
    vertices[0] = (vertices[0][0], first_rho)
    vertices[-1] = (vertices[-1][0], last_rho)
    return vertices


def to_thr(vertices: Sequence[Point], header_lines: Sequence[str] = ()) -> str:
    """Serialize ``(theta, rho)`` vertices to Theta-Rho text."""
    out: List[str] = [f"# {line}" for line in header_lines]
    out.extend(f"{theta:.5f} {rho:.5f}" for theta, rho in vertices)
    return "\n".join(out) + "\n"


def render_thr(
    points: Sequence[Union[ForecastPoint, Mapping[str, object]]],
    config: SpiralConfig | None = None,
    header_lines: Sequence[str] = (),
) -> str:
    """Render a forecast straight to ``.thr`` text (convenience wrapper)."""
    return to_thr(render_points(points, config), header_lines)


def to_svg(vertices: Sequence[Point], size: int = 600, stroke: str = "#1b9e77") -> str:
    """Render the vertices to a standalone SVG preview (for eyeballing a pattern).

    This is a preview aid only -- the table consumes the ``.thr`` file, not the
    SVG.  Polar ``(theta, rho)`` is converted to Cartesian on a unit disc.
    """
    r = size / 2.0
    margin = 8.0
    scale = r - margin
    coords = []
    for theta, rho in vertices:
        x = r + scale * rho * math.cos(theta)
        y = r - scale * rho * math.sin(theta)
        coords.append(f"{x:.2f},{y:.2f}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 {size} {size}">\n'
        f'  <circle cx="{r}" cy="{r}" r="{scale}" fill="#faf7f0" '
        f'stroke="#d8cfc0" stroke-width="2"/>\n'
        f'  <polyline points="{" ".join(coords)}" fill="none" stroke="{stroke}" '
        f'stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round"/>\n'
        f"</svg>\n"
    )
