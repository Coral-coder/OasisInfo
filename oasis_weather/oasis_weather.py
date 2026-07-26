"""AppDaemon app: render the Home Assistant weather forecast onto your Oasis table.

On each trigger the app:

1. Fetches the forecast from a ``weather.*`` entity via ``weather.get_forecasts``.
2. Renders it into a Theta-Rho ``.thr`` file (see :mod:`oasis_weather.renderer`).
3. Writes the ``.thr`` to ``output_path`` (default ``/config/www/oasis/weather.thr``,
   which Home Assistant serves at ``/local/oasis/weather.thr``).
4. Optionally hands the file to an upload hook (a ``shell_command`` /
   ``rest_command`` you own), then draws it on the table via a configurable
   service call -- by default ``media_player.play_media``.

Why the upload hook?  Grounded does not (yet) expose a public API for uploading
custom patterns, so the ``.thr`` still has to reach *My Patterns* through the
Grounded flow.  Point ``upload.service`` at whatever you use to get it there
(a ``rest_command`` that scripts the upload, a folder your table syncs, etc.);
if you leave it unset the app just refreshes the ``.thr`` and (re)draws the
track by its Grounded name, which works once the pattern exists on the device.

Triggers (any combination, all optional):
* ``run_time``  -- a daily ``"HH:MM:SS"`` schedule.
* ``trigger_entity`` -- render whenever this entity turns ``on`` (e.g. an
  ``input_boolean`` button); the app turns it back ``off``.
* ``trigger_event`` -- render on this custom event (default
  ``oasis_weather_render``), so ``event.fire`` / a script can kick it off.

This module only depends on AppDaemon at runtime; the renderer it imports is
plain Python and is unit-tested on its own.

Example ``apps.yaml`` -- see ``apps.yaml.example`` in this directory.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import appdaemon.plugins.hass.hassapi as hass  # type: ignore

from renderer import SpiralConfig, render_points, to_svg, to_thr

DEFAULT_OUTPUT = "/config/www/oasis/weather.thr"
DEFAULT_EVENT = "oasis_weather_render"


class OasisWeather(hass.Hass):
    def initialize(self) -> None:
        self.weather_entity: str = self.args.get("weather_entity", "weather.home")
        self.forecast_type: str = self.args.get("forecast_type", "daily")
        self.output_path: str = self.args.get("output_path", DEFAULT_OUTPUT)
        self.svg_path: Optional[str] = self.args.get("svg_path")

        self.config = SpiralConfig(
            turns=float(self.args.get("turns", SpiralConfig.turns)),
            samples_per_turn=int(
                self.args.get("samples_per_turn", SpiralConfig.samples_per_turn)
            ),
            temp_amplitude=float(
                self.args.get("temp_amplitude", SpiralConfig.temp_amplitude)
            ),
            precip_amplitude=float(
                self.args.get("precip_amplitude", SpiralConfig.precip_amplitude)
            ),
            precip_frequency=float(
                self.args.get("precip_frequency", SpiralConfig.precip_frequency)
            ),
            start_at_center=bool(self.args.get("start_at_center", True)),
        )

        # draw / upload / notify sub-configs (all optional dicts)
        self.draw_cfg: Dict[str, Any] = self.args.get("draw", {}) or {}
        self.upload_cfg: Dict[str, Any] = self.args.get("upload", {}) or {}
        self.notify_service: Optional[str] = self.args.get("notify")

        # --- wire up triggers ------------------------------------------------
        run_time = self.args.get("run_time")
        if run_time:
            self.run_daily(self._on_schedule, run_time)
            self.log("Scheduled daily render at %s", run_time)

        trigger_entity = self.args.get("trigger_entity")
        if trigger_entity:
            self.listen_state(self._on_trigger_entity, trigger_entity, new="on")
            self.log("Listening for %s -> on", trigger_entity)

        event_name = self.args.get("trigger_event", DEFAULT_EVENT)
        if event_name:
            self.listen_event(self._on_event, event_name)
            self.log("Listening for event %s", event_name)

        self.log("OasisWeather ready (entity=%s)", self.weather_entity)

    # -- trigger adapters -----------------------------------------------------
    def _on_schedule(self, kwargs: dict) -> None:
        self.render_and_draw()

    def _on_event(self, event_name: str, data: dict, kwargs: dict) -> None:
        self.render_and_draw()

    def _on_trigger_entity(self, entity, attribute, old, new, kwargs) -> None:
        try:
            self.render_and_draw()
        finally:
            # Reset the button so it can be pressed again.
            self.turn_off(entity)

    # -- main flow ------------------------------------------------------------
    def render_and_draw(self) -> None:
        try:
            forecast = self._fetch_forecast()
        except Exception as err:  # noqa: BLE001 - surface any fetch failure to the log
            self.error("Failed to fetch forecast: %s", err)
            self._notify(f"Oasis weather: forecast fetch failed ({err})")
            return

        if not forecast:
            self.error("Weather entity %s returned an empty forecast", self.weather_entity)
            return

        vertices = render_points(forecast, self.config)
        header = [
            "Oasis weather spiral",
            f"source={self.weather_entity} type={self.forecast_type} "
            f"entries={len(forecast)} points={len(vertices)}",
        ]
        thr = to_thr(vertices, header)

        self._write(self.output_path, thr)
        self.log("Wrote %d points -> %s", len(vertices), self.output_path)
        if self.svg_path:
            self._write(self.svg_path, to_svg(vertices))

        self._upload()
        self._draw()
        self._notify(
            f"Oasis weather refreshed: {len(forecast)} day forecast, "
            f"{len(vertices)} points."
        )

    # -- steps ----------------------------------------------------------------
    def _fetch_forecast(self) -> List[Dict[str, Any]]:
        """Return the forecast list via the modern get_forecasts service.

        Falls back to the (deprecated) ``forecast`` state attribute for older
        weather integrations that don't implement the service response.
        """
        response = self.call_service(
            "weather/get_forecasts",
            entity_id=self.weather_entity,
            type=self.forecast_type,
            return_response=True,
        )
        if isinstance(response, dict):
            entity_data = response.get(self.weather_entity)
            if isinstance(entity_data, dict) and "forecast" in entity_data:
                return list(entity_data["forecast"])

        attr = self.get_state(self.weather_entity, attribute="forecast")
        return list(attr) if attr else []

    def _upload(self) -> None:
        service = self.upload_cfg.get("service")
        if not service:
            return
        data = dict(self.upload_cfg.get("data", {}))
        # Convenience: expose the generated path to the upload command.
        data.setdefault("path", self.output_path)
        self.log("Uploading via %s", service)
        self.call_service(service.replace(".", "/"), **data)

    def _draw(self) -> None:
        if not self.draw_cfg or self.draw_cfg.get("enabled") is False:
            return
        service = self.draw_cfg.get("service", "media_player.play_media")
        data: Dict[str, Any] = {
            "entity_id": self.draw_cfg.get("entity_id", "media_player.oasis_mini"),
        }
        # media_player.play_media wants media_content_id/type; other services can
        # supply their own params via draw.data.
        if service == "media_player.play_media":
            data["media_content_id"] = self.draw_cfg.get("media_content_id")
            data["media_content_type"] = self.draw_cfg.get("media_content_type", "track")
            if "enqueue" in self.draw_cfg:
                data["enqueue"] = self.draw_cfg["enqueue"]
            if data["media_content_id"] is None:
                self.log(
                    "draw.media_content_id not set; skipping play. Set it to the "
                    "Grounded pattern name/id once the .thr is uploaded."
                )
                return
        data.update(self.draw_cfg.get("data", {}))
        self.log("Drawing via %s -> %s", service, data)
        self.call_service(service.replace(".", "/"), **data)

    def _notify(self, message: str) -> None:
        if self.notify_service:
            self.call_service(
                self.notify_service.replace(".", "/"), message=message
            )

    @staticmethod
    def _write(path: str, content: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
