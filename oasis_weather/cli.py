"""Command-line entry point: forecast -> ``.thr`` (and optional SVG preview).

Two ways to supply a forecast:

1. A JSON file / stdin -- either a bare list of forecast entries, or an object
   with a ``forecast`` key (the shape ``weather.get_forecasts`` returns)::

       python -m oasis_weather.cli --forecast-file forecast.json -o weather.thr

2. Straight from a running Home Assistant instance, reading the weather
   entity's ``forecast`` attribute over the REST API::

       python -m oasis_weather.cli \
           --ha-url http://homeassistant.local:8123 \
           --ha-token "$HA_TOKEN" \
           --entity weather.home -o weather.thr

The dependency-free REST path uses the entity's ``forecast`` attribute.  Inside
Home Assistant proper, prefer the AppDaemon app (``oasis_weather.py``), which
uses the modern ``weather.get_forecasts`` service.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Mapping

from .renderer import SpiralConfig, render_points, to_svg, to_thr


def _extract_forecast(payload) -> List[Mapping[str, object]]:
    """Pull a list of forecast entries out of the various shapes HA hands back."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, Mapping):
        if "forecast" in payload and isinstance(payload["forecast"], list):
            return payload["forecast"]
        # weather.get_forecasts response: {"weather.home": {"forecast": [...]}}
        for value in payload.values():
            if isinstance(value, Mapping) and isinstance(value.get("forecast"), list):
                return value["forecast"]
        # HA state object: {"attributes": {"forecast": [...]}}
        attrs = payload.get("attributes")
        if isinstance(attrs, Mapping) and isinstance(attrs.get("forecast"), list):
            return attrs["forecast"]
    raise ValueError("could not find a 'forecast' list in the provided data")


def _load_from_file(path: str) -> List[Mapping[str, object]]:
    if path == "-":
        payload = json.load(sys.stdin)
    else:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    return _extract_forecast(payload)


def _load_from_ha(url: str, token: str, entity: str) -> List[Mapping[str, object]]:
    # Imported lazily so the file-based path stays dependency- and network-free.
    import urllib.request

    endpoint = f"{url.rstrip('/')}/api/states/{entity}"
    request = urllib.request.Request(
        endpoint, headers={"Authorization": f"Bearer {token}"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        payload = json.loads(response.read().decode("utf-8"))
    forecast = _extract_forecast(payload)
    if not forecast:
        raise ValueError(
            f"{entity} has no 'forecast' attribute; enable a forecast on the "
            "weather entity or use the AppDaemon app with weather.get_forecasts"
        )
    return forecast


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="oasis_weather",
        description="Render a weather forecast into an Oasis/Sisyphus .thr pattern.",
    )
    source = parser.add_argument_group("forecast source (choose one)")
    source.add_argument(
        "--forecast-file",
        metavar="PATH",
        help="JSON forecast file, or '-' for stdin.",
    )
    source.add_argument("--ha-url", help="Home Assistant base URL.")
    source.add_argument("--ha-token", help="Home Assistant long-lived access token.")
    source.add_argument(
        "--entity",
        default="weather.home",
        help="Weather entity id to read (default: weather.home).",
    )

    out = parser.add_argument_group("output")
    out.add_argument(
        "-o",
        "--output",
        default="-",
        help="Path for the .thr file, or '-' for stdout (default).",
    )
    out.add_argument("--svg", metavar="PATH", help="Also write an SVG preview here.")

    geo = parser.add_argument_group("spiral geometry")
    geo.add_argument("--turns", type=float, default=SpiralConfig.turns)
    geo.add_argument(
        "--samples-per-turn", type=int, default=SpiralConfig.samples_per_turn
    )
    geo.add_argument("--temp-amplitude", type=float, default=SpiralConfig.temp_amplitude)
    geo.add_argument(
        "--precip-amplitude", type=float, default=SpiralConfig.precip_amplitude
    )
    geo.add_argument(
        "--precip-frequency", type=float, default=SpiralConfig.precip_frequency
    )
    geo.add_argument(
        "--edge-to-center",
        action="store_true",
        help="Draw from the outer edge inward instead of center outward.",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.forecast_file:
        forecast = _load_from_file(args.forecast_file)
    elif args.ha_url and args.ha_token:
        forecast = _load_from_ha(args.ha_url, args.ha_token, args.entity)
    else:
        parser.error("provide either --forecast-file or both --ha-url and --ha-token")
        return 2  # pragma: no cover (argparse exits first)

    config = SpiralConfig(
        turns=args.turns,
        samples_per_turn=args.samples_per_turn,
        temp_amplitude=args.temp_amplitude,
        precip_amplitude=args.precip_amplitude,
        precip_frequency=args.precip_frequency,
        start_at_center=not args.edge_to_center,
    )

    vertices = render_points(forecast, config)
    header = [
        "Oasis weather spiral",
        f"points={len(vertices)} turns={config.turns} "
        f"forecast_entries={len(forecast)}",
    ]
    thr = to_thr(vertices, header)

    if args.output == "-":
        sys.stdout.write(thr)
    else:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(thr)

    if args.svg:
        with open(args.svg, "w", encoding="utf-8") as handle:
            handle.write(to_svg(vertices))

    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
