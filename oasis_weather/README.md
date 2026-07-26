# Oasis Weather Spiral

Turn your Home Assistant weather forecast into a pattern your Oasis (or any
Sisyphus-style) table can draw, then send it to the table.

The forecast is rendered as a **weather spiral**: a single continuous stroke
winding from the center to the edge whose radius "breathes" with the
temperature — warm days bulge the ring outward, cool days pull it inward — with
an optional fine ripple whose strength tracks precipitation probability. Because
it's one unbroken path, it satisfies the table's requirement that a custom
pattern be a single continuous path.

```
forecast (HA)  ─▶  renderer  ─▶  weather.thr  ─▶  (upload to Grounded)  ─▶  draw on table
```

## What's here

| File | Purpose |
| ---- | ------- |
| `renderer.py` | Pure, dependency-free forecast → `.thr` renderer (unit-tested). |
| `cli.py` | Generate a `.thr` from a JSON forecast or the HA REST API. |
| `oasis_weather.py` | AppDaemon app that runs the whole flow inside Home Assistant. |
| `apps.yaml.example` | Example AppDaemon configuration. |

## The `.thr` format (quick recap)

A `.thr` file is plain text, one `theta rho` pair per line:

- `theta` — absolute angle in **radians**, accumulating across turns (only
  increases; never wrapped).
- `rho` — normalized radius in `[0, 1]` (`0` = center, `1` = edge).
- Lines starting with `#` are comments. A track starts and ends on `rho` 0 or 1.

## Option A — run it inside Home Assistant (AppDaemon)

This is the "app that runs on Home Assistant" path.

1. Install the [AppDaemon add-on](https://github.com/hassio-addons/addon-appdaemon)
   (or run AppDaemon alongside HA however you already do).
2. Copy `oasis_weather.py` **and** `renderer.py` into your AppDaemon apps folder
   (e.g. `/config/appdaemon/apps/`).
3. Add the block from [`apps.yaml.example`](./apps.yaml.example) to your
   `apps.yaml`, editing the entity ids.
4. Trigger it — on a daily schedule (`run_time`), by flipping an
   `input_boolean` (`trigger_entity`), or by firing the `oasis_weather_render`
   event.

On each run the app fetches the forecast with `weather.get_forecasts`, writes
`weather.thr`, optionally hands it to your upload hook, and draws it via
`media_player.play_media` on the [`hacs-oasis_mini`](https://github.com/natekspencer/hacs-oasis_mini)
media player.

## Option B — generate the file yourself (CLI)

Dependency-free; handy for testing designs or running from `cron` /
`shell_command`.

From a JSON forecast (a bare list, or the object `weather.get_forecasts`
returns):

```bash
python -m oasis_weather.cli --forecast-file forecast.json -o weather.thr --svg preview.svg
```

Straight from a running Home Assistant instance (reads the weather entity's
`forecast` attribute over REST):

```bash
python -m oasis_weather.cli \
  --ha-url http://homeassistant.local:8123 \
  --ha-token "$HA_TOKEN" \
  --entity weather.home \
  -o weather.thr
```

Tuning knobs: `--turns`, `--samples-per-turn`, `--temp-amplitude`,
`--precip-amplitude`, `--precip-frequency`, `--edge-to-center`. See
`--help` for the full list.

## Getting the pattern onto the table ("push it and draw it")

There are two halves, and it's worth being precise about them because Grounded
behaves differently from the drawing step:

1. **Upload** the `.thr` to Grounded → *My Patterns*. Grounded does **not**
   currently expose a public upload API, so this is the one step that isn't
   fully automatable out of the box. Options:
   - Upload once manually (see [`../docs/custom-patterns.md`](../docs/custom-patterns.md)),
     then let the app keep redrawing that pattern name; or
   - Wire the app's `upload:` hook to a `rest_command` / `shell_command` you
     own that scripts the upload or drops the file where your table can reach
     it. The app passes the generated file path to your command as `path`.
2. **Draw** it — once the pattern exists in Grounded under a known name, the
   app plays it with `media_player.play_media` (`media_content_id` = the
   pattern name/id). This is fully automated.

If Home Assistant is already controlling your table, the custom pattern still
has to exist in Grounded first — the draw step references it by name.

## Design notes

The breathing amplitude is expressed as a fraction of the **ring spacing** (the
radial gap between successive turns). Keeping the combined temperature +
precipitation contribution below one ring spacing means neighbouring turns can
never cross, so the output is always a valid, non-self-intersecting single path.
The modulation is tapered to zero at both ends, which also pins the track to
exactly `rho = 0` at the start and `rho = 1` at the end.

## Tests

```bash
python -m unittest discover -s tests
# or, if you have pytest:
python -m pytest tests/
```
