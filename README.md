# EHEIM Alt for Home Assistant

[![HACS: Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/default)
[![Latest release](https://img.shields.io/github/v/release/jowi24/ha-eheimdigital-alt)](https://github.com/jowi24/ha-eheimdigital-alt/releases/latest)
[![Tests](https://github.com/jowi24/ha-eheimdigital-alt/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/jowi24/ha-eheimdigital-alt/actions/workflows/tests.yml)

A shared, maintained custom integration for EHEIM Digital devices. It is an
alternative to the built-in **EHEIM Digital** integration and embeds the required
EHEIM client library.

## Devices

This integration does not promise support for all EHEIM Digital devices. The
maintainers can only test the devices they own:

| Device              | Status                        |
| ------------------- | ----------------------------- |
| LEDcontrol+         | Owned by a maintainer         |
| pHcontrol+e         | Owned by a maintainer         |
| professionel 5e     | Owned by a maintainer         |
| thermocontrol+e     | Owned by a maintainer         |
| classicLEDcontrol+e | Untested                      |
| classicVARIO+e      | Untested                      |
| reeflexUV+e         | Untested                      |
| autofeeder+         | Untested, only the system LED |

LEDcontrol+e and RGBcontrol+e are not supported yet.

## Differences from the built-in integration

- It adds pH controller entities and support for light controllers that report
  device `version: 3`.
- It shows and sets the correct night temperature offset of the
  thermocontrol+e heater. The device uses degrees for this value, not tenths.
- It adds water temperature, alert and heating entities for the thermocontrol+e,
  and controls its system LED as a light.

The version 3 light support is tracked upstream in
[Home Assistant Core issue #160502](https://github.com/home-assistant/core/issues/160502),
[Home Assistant Core PR #177948](https://github.com/home-assistant/core/pull/177948)
and [eheimdigital Codeberg PR #8](https://codeberg.org/autinerd/eheimdigital/pulls/8).

## Installation

EHEIM Alt is part of the HACS default store. It needs Home Assistant 2026.11 or
later, where the built-in
[Marketplace](https://www.home-assistant.io/integrations/marketplace/) replaces
HACS and shows the same repositories.

[![Open EHEIM Alt in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jowi24&repository=ha-eheimdigital-alt&category=integration)

1. Select the button above, or go to **Settings > Marketplace** and search for
   **EHEIM Alt**.
2. Select **Install**.
3. Restart Home Assistant if it asks for it.
4. Add **EHEIM Alt** under **Settings > Devices & services > Add integration**.
   Home Assistant can also discover the device in your network.

The integration uses the separate domain `eheimdigital_alt`, so it can be
installed next to the built-in **EHEIM Digital** integration. Do not configure
both against the same EHEIM hub at the same time: each maintains its own
WebSocket connection.

## Development

The client library is vendored in `custom_components/eheimdigital_alt/lib/`. It
is based on `eheimdigital` 1.7.1 with the changes listed above.

Run all tests, including those in a Home Assistant instance with a fake heater:

```sh
PYTHONPATH=. uvx --python 3.14 --with homeassistant==2026.12.3 --with zeroconf pytest
```

Without Home Assistant, `uvx --with aiohttp --with yarl pytest` runs only the
tests of the client library.
