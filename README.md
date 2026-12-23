# EHEIM Alt for Home Assistant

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

The integration needs Home Assistant 2026.11 or later. There, the built-in
[Marketplace](https://www.home-assistant.io/integrations/marketplace/) replaces
HACS.

1. Go to **Settings > Marketplace**.
2. In the upper-right corner, select **Add from link**. If Home Assistant asks for
   it, connect your GitHub account.
3. Under **GitHub link**, enter
   `https://github.com/jowi24/ha-eheimdigital-ledcontrol` and select **Add**.
4. Open **EHEIM Alt** in the list and select **Install**.
5. Restart Home Assistant if it asks for it.
6. Add **EHEIM Alt** through
   **Settings > Devices & services > Add integration**.

The integration uses the separate domain `eheimdigital_alt`, so it can be
installed next to the built-in **EHEIM Digital** integration. Do not configure
both against the same EHEIM hub at the same time: each maintains its own
WebSocket connection.

## Upgrading from versions before 1.0.0

The domain changed from `eheimdigital_ledcontrol` to `eheimdigital_alt`. HACS and
the Home Assistant Marketplace cannot update across this change, and the settings
are not migrated:

1. Note the entity IDs that your automations and dashboards use.
2. Under **Settings > Devices & services**, delete
   **EHEIM Digital LEDcontrol+**.
3. Uninstall **EHEIM Digital LEDcontrol+** in HACS or the Marketplace.
4. Install **EHEIM Alt** as described above, restart Home Assistant and add the
   integration.
5. Rename the new entities to the old entity IDs, or change your automations and
   dashboards.

## Development

The client library is vendored in `custom_components/eheimdigital_alt/lib/`. It
is based on `eheimdigital` 1.7.1 with the changes listed above.

Run all tests, including those in a Home Assistant instance with a fake heater:

```sh
PYTHONPATH=. uvx --python 3.14 --with homeassistant==2026.12.3 --with zeroconf pytest
```

Without Home Assistant, `uvx --with aiohttp --with yarl pytest` runs only the
tests of the client library.
