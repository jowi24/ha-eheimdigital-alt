"""EHEIM Digital lights."""

from typing import Any, override

from .lib.classic_led_ctrl import EheimDigitalClassicLEDControl
from .lib.device import EheimDigitalDevice
from .lib.heater import EheimDigitalHeater
from .lib.led_ctrl import EheimDigitalLEDControl
from .lib.types import LightMode

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    EFFECT_OFF,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import (
    ExtraStoredData,
    RestoredExtraData,
    RestoreEntity,
)
from homeassistant.util.color import brightness_to_value, value_to_brightness

from .const import EFFECT_DAYCL_MODE, EFFECT_TO_LIGHT_MODE
from .coordinator import EheimDigitalConfigEntry, EheimDigitalUpdateCoordinator
from .entity import EheimDigitalEntity, exception_handler

BRIGHTNESS_SCALE = (1, 100)

# Coordinator is used to centralize the data updates
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EheimDigitalConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up callbacks for the coordinator to add lights as devices are found."""
    coordinator = entry.runtime_data

    def async_setup_device_entities(
        device_address: dict[str, EheimDigitalDevice],
    ) -> None:
        """Set up the light entities for one or multiple devices."""
        entities: list[
            EheimDigitalClassicLEDControlLight | EheimDigitalSystemLEDLight
        ] = []
        for device in device_address.values():
            if isinstance(device, EheimDigitalHeater):
                entities.append(EheimDigitalSystemLEDLight(coordinator, device))
            if isinstance(device, EheimDigitalClassicLEDControl):
                if device.is_missing_data:
                    continue
                channel_count = (
                    device.number_of_channels
                    if isinstance(device, EheimDigitalLEDControl)
                    else 2
                )
                for channel in range(channel_count):
                    if len(device.tankconfig[channel]) > 0:
                        entities.append(
                            EheimDigitalClassicLEDControlLight(
                                coordinator, device, channel
                            )
                        )

        async_add_entities(entities)

    coordinator.add_platform_callback(async_setup_device_entities)
    async_setup_device_entities(coordinator.complete_devices)


class EheimDigitalLevelLight(LightEntity, RestoreEntity):
    """Represent a light that the device only knows as a level from 0 to 100.

    The device does not know the level of a light that is off, so keep the last
    one to be able to turn the light on again.
    """

    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS

    _last_level: int | None = None

    @override
    async def async_added_to_hass(self) -> None:
        """Restore the last level if it is not known yet."""
        await super().async_added_to_hass()
        if (
            self._last_level is None
            and (data := await self.async_get_last_extra_data()) is not None
        ):
            self._last_level = data.as_dict().get("last_level")

    @property
    @override
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Return the last level to store."""
        return RestoredExtraData({"last_level": self._last_level})

    def _level_to_turn_on(self, **kwargs: Any) -> int | None:
        """Return the level to set, or None if the light is already on."""
        if ATTR_BRIGHTNESS in kwargs:
            # Level 0 would turn the light off.
            return max(
                1, round(brightness_to_value(BRIGHTNESS_SCALE, kwargs[ATTR_BRIGHTNESS]))
            )
        if self._attr_is_on:
            return None
        return self._last_level or 100


class EheimDigitalClassicLEDControlLight(
    EheimDigitalEntity[EheimDigitalClassicLEDControl], EheimDigitalLevelLight
):
    """Represent a EHEIM Digital classicLEDcontrol light."""

    _attr_effect_list = [EFFECT_DAYCL_MODE]
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_translation_key = "channel"

    def __init__(
        self,
        coordinator: EheimDigitalUpdateCoordinator,
        device: EheimDigitalClassicLEDControl,
        channel: int,
    ) -> None:
        """Initialize an EHEIM Digital classicLEDcontrol light entity."""
        super().__init__(coordinator, device)
        self._channel = channel
        self._attr_translation_placeholders = {"channel_id": str(channel)}
        self._attr_unique_id = f"{self._device_address}_{channel}"
        self._async_update_attrs()

    @property
    @override
    def available(self) -> bool:
        """Return whether the entity is available."""
        return super().available and self._device.light_level[self._channel] is not None

    @exception_handler
    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the light."""
        if ATTR_EFFECT in kwargs:
            await self._device.set_light_mode(EFFECT_TO_LIGHT_MODE[kwargs[ATTR_EFFECT]])
            return
        if (level := self._level_to_turn_on(**kwargs)) is not None:
            await self._device.turn_on(level, self._channel)

    @exception_handler
    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the light."""
        self._last_level = self._device.light_level[self._channel] or self._last_level
        await self._device.turn_off(self._channel)

    @override
    def _async_update_attrs(self) -> None:
        light_level = self._device.light_level[self._channel]

        self._attr_is_on = light_level > 0 if light_level is not None else None
        self._attr_brightness = (
            value_to_brightness(BRIGHTNESS_SCALE, light_level)
            if light_level is not None
            else None
        )
        is_day_cycle = self._device.light_mode == LightMode.DAYCL_MODE
        self._attr_effect = EFFECT_DAYCL_MODE if is_day_cycle else EFFECT_OFF
        # The day cycle fades out at sunset, so its last level can be close to 0.
        if light_level and not is_day_cycle:
            self._last_level = light_level


class EheimDigitalSystemLEDLight(
    EheimDigitalEntity[EheimDigitalDevice], EheimDigitalLevelLight
):
    """Represent the system LED of an EHEIM Digital device."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "system_led"

    def __init__(
        self, coordinator: EheimDigitalUpdateCoordinator, device: EheimDigitalDevice
    ) -> None:
        """Initialize a system LED light entity."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{self._device_address}_system_led"
        self._async_update_attrs()

    @exception_handler
    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the LED."""
        if (level := self._level_to_turn_on(**kwargs)) is not None:
            await self._device.set_sys_led(level)

    @exception_handler
    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the LED."""
        await self._device.set_sys_led(0)

    @override
    def _async_update_attrs(self) -> None:
        level = self._device.sys_led
        self._attr_is_on = level > 0
        self._attr_brightness = (
            value_to_brightness(BRIGHTNESS_SCALE, level) if level > 0 else None
        )
        if level > 0:
            self._last_level = level
