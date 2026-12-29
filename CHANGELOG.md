# Changelog

All notable changes to this integration are listed here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## 1.0.2 - 2026-12-29

### Fixed

- Close the connection when the device connects but does not answer during the
  setup. Before, every failed attempt left a connection open.

## 1.0.1 - 2026-12-29

### Fixed

- The debug log no longer contains the email address, the user name and the API
  credentials. Check logs from earlier versions before you share them.
- Light channels turn on without a brightness, for example with the toggle in the
  dashboard. They use the last brightness, or 100 % if it is not known.
- The lowest brightness no longer turns a light channel off.
- LEDcontrol+: every channel of the lamp has its own light. Before, only the first
  channel had one, so the other channels stayed on when it was turned off. The
  existing light keeps its entity ID and controls only the first channel.

## 1.0.0 - 2026-12-24

### Added

- EHEIM icon and logo.
- thermocontrol+e: water temperature sensor with long-term statistics.
- thermocontrol+e: alert state sensor with no error, temperature too high or
  temperature too low.
- thermocontrol+e: heating binary sensor.

### Changed

- **Breaking:** the integration is now called EHEIM Alt and uses the domain
  `eheimdigital_alt`. Updating in place is not possible, see
  [Upgrading](https://github.com/jowi24/ha-eheimdigital-alt/blob/v1.0.0/README.md#upgrading-from-versions-before-100).
- **Breaking:** the system LED of the thermocontrol+e is a light instead of a
  number, so change automations and dashboards that use it. Other devices keep
  the number entity.
- The repository is now `jowi24/ha-eheimdigital-alt`. GitHub redirects the old
  links.
- The integration now needs Home Assistant 2026.11 or later.
- Replace calls that stop working in Home Assistant 2027.11 and 2027.12.

### Fixed

- The night temperature offset of the thermocontrol+e was 10 times too small when
  it was read and 10 times too large when it was set.
- Temperature offsets are temperature differences. With US units, Home Assistant
  showed an offset of -2 °C as 28.4 °F.
- Heater numbers have their value and unit directly after the start.
- Devices now apply a new system LED brightness, and Home Assistant shows it.
- Entities become unavailable when the device does not answer for 30 seconds, for
  example without power. The integration connects again when the device is back.
- The diagnostics no longer contain the email address and the API credentials.
- Do not set up devices twice that send their data late. Home Assistant logged an
  error about unique IDs.
- The setup dialogs and the lighting state show English text instead of
  references such as `[%key:common::config_flow::data::host%]`.

## 0.1.5 - 2026-11-20

### Fixed

- Changes to the pHcontrol settings now reach the device.

## 0.1.4 - 2026-09-29

### Fixed

- Do not add devices again that were already found during setup.

## 0.1.3 - 2026-09-29

### Fixed

- Do not create duplicate entities.

## 0.1.2 - 2026-09-29

### Fixed

- Wait for the data of light controllers that send it late.
- Use a separate unique ID for the system LED number.

## 0.1.1 - 2026-09-29

### Added

- Entities for the pH controller.

## 0.1.0 - 2026-09-29

### Added

- First version, with support for light controllers that report device
  `version: 3`.
