"""Turn a Home Assistant weather forecast into an Oasis / Sisyphus pattern.

The public surface is intentionally small:

* :class:`~oasis_weather.renderer.ForecastPoint` -- one forecast sample.
* :class:`~oasis_weather.renderer.SpiralConfig`   -- geometry knobs.
* :func:`~oasis_weather.renderer.render_thr`      -- forecast -> ``.thr`` text.
"""

from .renderer import ForecastPoint, SpiralConfig, render_points, render_thr, to_svg

__all__ = [
    "ForecastPoint",
    "SpiralConfig",
    "render_points",
    "render_thr",
    "to_svg",
]

__version__ = "0.1.0"
