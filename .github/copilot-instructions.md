# Copilot instructions

- This repository contains a Domoticz Python plugin. The plugin entry point and
  Domoticz XML metadata are in `plugin.py`.
- Preserve the XML plugin declaration at the beginning of `plugin.py`; Domoticz
  reads it as plugin metadata.
- Use `fakeDomoticz.py` when tests need the Domoticz API outside Domoticz.
- Add unit tests to `plugin_test.py` and run them with `python -m pytest`.
- Keep `VERSION` and the XML `version` attribute in `plugin.py` in sync. Releases
  are prepared by release-please from Conventional Commits; do not make manual
  version bumps for ordinary changes.
- Never add credentials or real device configuration to the repository.
