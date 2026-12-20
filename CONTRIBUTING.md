# Contributing

Include the controller model, Home Assistant version, integration version, Bluetooth adapter or proxy type, reproduction steps and expected behavior. State whether a result was observed on hardware or in the simulator.

Remove addresses, keys, device IDs, tokens, private URLs, screenshots of your home and raw Bluetooth captures from reports. For a security concern, contact the maintainer privately before sharing a reproduction.

## Local checks

Run from the repository root in an isolated development environment.

- With Python and `cryptography`, run `python3 -I -m unittest discover -s tests -p test_protocol.py` for synthetic protocol tests.
- With Home Assistant Core and its Bluetooth dependencies installed, run `python3 -m unittest discover -s tests`. The reference test environment uses Core 2026.9.0 and Python 3.14.6. Tests simulate the controller.
- With Python Playwright and Chromium installed, run `python3 -I tools/check_panel.py`. An optional first argument specifies the Chromium executable. The test simulates HA and writes screenshots under `local/ui/`.
- Run `python3 -I tools/build_demo.py` for an offline review. Only use simulated state for documentation screenshots.

Keep the English strings and translation in sync. Bump the manifest version when shipping frontend changes so open browsers can load the new module. The integration ships its own PNG icons rendered from `docs/images/icon.svg`.
