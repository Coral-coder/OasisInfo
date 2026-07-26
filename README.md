# OasisInfo

Guides and tools for the Oasis kinetic sand table.

## Tools

- **[Oasis Weather Spiral](oasis_weather/)** — a Home Assistant app that pulls
  your weather forecast, renders it into a Theta-Rho (`.thr`) pattern, and sends
  it to the table to draw. Includes a pure Python renderer, a CLI, and an
  AppDaemon app. See [`oasis_weather/README.md`](oasis_weather/README.md).

## Guides

- [Creating Custom Patterns](docs/custom-patterns.md) — design your own patterns
  with Sandify (algorithmic) or Inkscape (freehand) and send them to your table.

## Repository layout

```
docs/                    Guides
oasis_weather/           Weather-forecast → .thr Home Assistant app
  renderer.py            Pure forecast → Theta-Rho renderer
  cli.py                 Command-line generator
  oasis_weather.py       AppDaemon app
  apps.yaml.example      Example AppDaemon config
examples/                Sample forecast + generated .thr + SVG preview
tests/                   Unit tests for the renderer
```

## Useful links

- Grounded web app: <https://app.grounded.so>
- Sandify (algorithmic pattern generator): <http://sandify.org/>
- Inkscape (vector drawing): <https://inkscape.org/>
- Oasis Home Assistant integration: <https://github.com/natekspencer/hacs-oasis_mini>
