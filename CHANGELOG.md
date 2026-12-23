# Changelog

All notable changes to this integration are listed here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## 1.1.2 - 2026-12-22

### Fixed

- Entities become unavailable when the device does not answer for 30 seconds, for
  example without power. Before, they kept their last values. The integration
  connects again when the device is back.

## 1.1.1 - 2026-12-22

### Changed

- The integration now needs Home Assistant 2026.11 or later.
- Replace calls that stop working in Home Assistant 2027.11 and 2027.12.

## 1.1.0 - 2026-12-22

These changes apply to the thermocontrol+e heater.

### Added

- Water temperature sensor with long-term statistics.
- Alert state sensor: no error, temperature too high or temperature too low.
- Heating binary sensor.

### Changed

- **Breaking:** the system LED is a light instead of a number. The old number
  entity is removed, so change automations and dashboards that use it. Other
  devices keep the number entity.

### Fixed

- Temperature offsets are temperature differences. With US units, Home Assistant
  showed an offset of -2 °C as 28.4 °F.
- Heater numbers have their value and unit directly after the start.

## 1.0.1 - 2026-12-22

### Fixed

- Devices now apply a new system LED brightness. Before, only the EHEIM web
  interface showed the new value.

## 1.0.0 - 2026-12-22

### Fixed

- Home Assistant shows a new system LED brightness after a change. Before, the
  value stayed as it was at the start.

## 0.2.0 - 2026-12-22

### Added

- EHEIM icon and logo.

### Changed

- **Breaking:** the integration is now called EHEIM Alt and uses the domain
  `eheimdigital_alt`. Remove the old integration and set it up again.

### Fixed

- The night temperature offset of the thermocontrol+e was 10 times too small when
  it was read and set.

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
