"""Invariants for the weather-spiral renderer.

Runnable with either ``python -m pytest`` or ``python -m unittest``.
"""

from __future__ import annotations

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oasis_weather.renderer import (  # noqa: E402
    ForecastPoint,
    SpiralConfig,
    render_points,
    render_thr,
    to_thr,
)

WEEK = [
    {"temperature": 18, "precipitation_probability": 10},
    {"temperature": 22, "precipitation_probability": 0},
    {"temperature": 27, "precipitation_probability": 5},
    {"temperature": 31, "precipitation_probability": 20},
    {"temperature": 24, "precipitation_probability": 60},
    {"temperature": 19, "precipitation_probability": 80},
    {"temperature": 16, "precipitation_probability": 40},
]


class ThetaRhoInvariants(unittest.TestCase):
    def test_theta_is_monotonic_nondecreasing(self):
        verts = render_points(WEEK)
        thetas = [t for t, _ in verts]
        for a, b in zip(thetas, thetas[1:]):
            self.assertLessEqual(a, b)

    def test_rho_within_unit_interval(self):
        for t, rho in render_points(WEEK):
            self.assertGreaterEqual(rho, 0.0)
            self.assertLessEqual(rho, 1.0)

    def test_endpoints_are_zero_and_one(self):
        verts = render_points(WEEK, SpiralConfig(start_at_center=True))
        self.assertAlmostEqual(verts[0][1], 0.0)
        self.assertAlmostEqual(verts[-1][1], 1.0)

    def test_edge_to_center_reverses_endpoints(self):
        verts = render_points(WEEK, SpiralConfig(start_at_center=False))
        self.assertAlmostEqual(verts[0][1], 1.0)
        self.assertAlmostEqual(verts[-1][1], 0.0)

    def test_total_angle_matches_turns(self):
        cfg = SpiralConfig(turns=8)
        verts = render_points(WEEK, cfg)
        self.assertAlmostEqual(verts[-1][0], cfg.turns * 2 * math.pi, places=5)

    def test_sample_count_matches_config(self):
        cfg = SpiralConfig(turns=4, samples_per_turn=90)
        verts = render_points(WEEK, cfg)
        self.assertEqual(len(verts), 4 * 90 + 1)


class NoRingCrossing(unittest.TestCase):
    """Radius must stay inside its own turn's band -> no self-intersection.

    At a given angle phi, turn ``k`` sits near base radius ``k/turns``.  With the
    breathing amplitude capped below one ring spacing, the modulated radius of a
    sample must stay within half a ring spacing of its unmodulated base -- which
    keeps every turn strictly between its neighbours.
    """

    def test_radius_stays_within_half_ring_of_base(self):
        cfg = SpiralConfig(turns=8, temp_amplitude=0.35, precip_amplitude=0.18)
        ring = 1.0 / cfg.turns
        verts = render_points(WEEK, cfg)
        total = len(verts) - 1
        for k, (_, rho) in enumerate(verts):
            t = k / total
            base = t  # start_at_center default
            self.assertLessEqual(abs(rho - base), 0.5 * ring + 1e-9)


class EdgeCases(unittest.TestCase):
    def test_flat_forecast_is_a_plain_spiral(self):
        flat = [{"temperature": 20} for _ in range(5)]
        verts = render_points(flat)
        total = len(verts) - 1
        for k, (_, rho) in enumerate(verts):
            self.assertAlmostEqual(rho, k / total, places=6)

    def test_single_point_forecast(self):
        verts = render_points([{"temperature": 20}])
        self.assertAlmostEqual(verts[0][1], 0.0)
        self.assertAlmostEqual(verts[-1][1], 1.0)

    def test_empty_forecast_raises(self):
        with self.assertRaises(ValueError):
            render_points([])

    def test_missing_temperature_raises(self):
        with self.assertRaises(ValueError):
            render_points([{"precipitation_probability": 10}])

    def test_percentage_and_fraction_precip_both_accepted(self):
        # Should not raise and should stay in-bounds for either scale.
        for entry in ({"temperature": 20, "precipitation_probability": 90},
                      {"temperature": 20, "precipitation_probability": 0.9}):
            for _, rho in render_points([entry, {"temperature": 25}]):
                self.assertTrue(0.0 <= rho <= 1.0)

    def test_amplitudes_over_budget_rejected(self):
        with self.assertRaises(ValueError):
            render_points(WEEK, SpiralConfig(temp_amplitude=0.7, precip_amplitude=0.7))

    def test_forecast_point_from_native_keys(self):
        p = ForecastPoint.from_mapping({"native_temperature": 15, "precipitation": 30})
        self.assertEqual(p.temperature, 15.0)
        self.assertEqual(p.precipitation_probability, 30.0)


class ThrSerialization(unittest.TestCase):
    def test_header_comments_and_pairs(self):
        text = render_thr(WEEK, header_lines=["hello", "world"])
        lines = text.strip().splitlines()
        self.assertEqual(lines[0], "# hello")
        self.assertEqual(lines[1], "# world")
        # Every non-comment line must be two floats.
        for line in lines:
            if line.startswith("#"):
                continue
            parts = line.split()
            self.assertEqual(len(parts), 2)
            float(parts[0])
            float(parts[1])

    def test_to_thr_trailing_newline(self):
        text = to_thr([(0.0, 0.0), (1.0, 1.0)])
        self.assertTrue(text.endswith("\n"))


if __name__ == "__main__":
    unittest.main()
