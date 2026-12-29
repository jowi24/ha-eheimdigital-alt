"""Tests for the heater entities in a Home Assistant instance with a fake heater."""

import asyncio
import json
import logging
from collections.abc import Iterator
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from typing import Self

import pytest

pytest.importorskip("homeassistant")

from aiohttp import ClientSession, web
from homeassistant import loader
from homeassistant.bootstrap import async_load_base_functionality
from homeassistant.config_entries import ConfigEntries, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from test_heater import HEATER_DATA
from yarl import URL

DOMAIN = "eheimdigital_alt"
COMPONENT = Path(__file__).parents[1] / "custom_components" / DOMAIN
MAC = HEATER_DATA["from"]
USRDTA = {
    "title": "USRDTA",
    "from": MAC,
    "to": "USER",
    "name": "Heater",
    "aqName": "Aquarium",
    "version": 5,
    "revision": [2022, 2022],
    "sysLED": 50,
    "timezone": 60,
}


class FakeHeater:
    """A WebSocket server that answers like a heater and records what it gets."""

    def __init__(self) -> None:
        """Initialize the fake heater."""
        self.usrdta = dict(USRDTA)
        self.data = dict(HEATER_DATA)
        self.received: list[dict] = []
        self.connections = 0
        self.online = True
        # A silent heater accepts connections but does not send anything.
        self.silent = False
        self.open_connections = 0
        # Packets of other devices in the mesh, sent after connecting.
        self.mesh_packets: list[dict] = []

    async def handle(self, request: web.Request) -> web.WebSocketResponse:
        """Answer requests and store new values, as the device does."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self.connections += 1
        self.open_connections += 1
        try:
            return await self.answer(ws)
        finally:
            self.open_connections -= 1

    async def answer(self, ws: web.WebSocketResponse) -> web.WebSocketResponse:
        """Answer the requests of one connection."""
        if self.silent:
            async for _ in ws:
                pass
            return ws
        await ws.send_json(self.usrdta)
        for mesh_packet in self.mesh_packets:
            await ws.send_json(mesh_packet)
        async for msg in ws:
            if not self.online:
                # Without power, the heater does not even confirm a disconnect.
                while not self.online:
                    await asyncio.sleep(0.05)
                return ws
            packet = json.loads(msg.data)
            if packet["to"] in {mesh["from"] for mesh in self.mesh_packets}:
                continue
            match packet["title"]:
                case "GET_USRDTA":
                    await ws.send_json(self.usrdta)
                case "GET_EHEATER_DATA":
                    await ws.send_json(self.data)
                case "USRDTA" if packet["to"] == MAC:
                    self.received.append(packet)
                    self.usrdta["sysLED"] = packet["sysLED"]
                case title:
                    self.received.append(packet)
                    assert title == "SET_EHEATER_PARAM"
        return ws


class Env:
    """Home Assistant with the integration and a fake heater."""

    def __init__(self, path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Initialize the environment."""
        self.path = path
        self.monkeypatch = monkeypatch
        self.heater = FakeHeater()
        self.expected_log: str | None = None

    async def __aenter__(self) -> Self:
        """Start the fake heater and Home Assistant."""
        app = web.Application()
        app.router.add_get("/ws", self.heater.handle)
        self.runner = web.AppRunner(app, shutdown_timeout=0)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        port = self.runner.addresses[0][1]

        hass = self.hass = HomeAssistant(str(self.path))
        hass.config.skip_pip = True
        hass.config_entries = ConfigEntries(hass, {})
        loader.async_setup(hass)
        assert await async_load_base_functionality(hass)
        self.registry = entity_registry.async_get(hass)

        integration = loader.Integration(
            hass,
            f"custom_components.{DOMAIN}",
            COMPONENT,
            json.loads((COMPONENT / "manifest.json").read_text()),
            {path.name for path in COMPONENT.iterdir()},
        )
        hass.data[loader.DATA_CUSTOM_COMPONENTS] = {DOMAIN: integration}

        from custom_components.eheimdigital_alt import coordinator
        from custom_components.eheimdigital_alt.lib import hub

        self.session = ClientSession()
        self.monkeypatch.setattr(
            coordinator, "async_get_clientsession", lambda _: self.session
        )
        self.monkeypatch.setattr(
            hub.EheimDigitalHub,
            "url",
            property(
                lambda _: URL(f"http://127.0.0.1:{port}/ws"), lambda _self, _url: None
            ),
            raising=False,
        )
        self.entry = ConfigEntry(
            data={"host": "heater.test"},
            discovery_keys=MappingProxyType({}),
            domain=DOMAIN,
            minor_version=1,
            options={},
            source="user",
            subentries_data=(),
            title="Heater",
            unique_id=MAC,
            version=1,
        )
        return self

    async def setup(self) -> None:
        """Set up the integration."""
        await self.hass.config_entries.async_add(self.entry)
        await self.settle()
        assert self.entry.state.value == "loaded", self.entry.reason

    async def settle(self) -> None:
        """Wait for the answers of the fake heater."""
        await asyncio.sleep(0.2)
        await self.hass.async_block_till_done()

    async def __aexit__(self, *_: object) -> None:
        """Stop everything."""
        self.heater.online = True
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        await self.session.close()
        await self.hass.async_stop(force=True)
        await self.runner.cleanup()

    def entity_id(self, platform: str, key: str) -> str | None:
        """Return the entity ID for a key."""
        return self.registry.async_get_entity_id(platform, DOMAIN, f"{MAC}_{key}")

    def state(self, platform: str, key: str):
        """Return the state for a key."""
        return self.hass.states.get(self.entity_id(platform, key))

    async def call(self, service: str, **data: object) -> None:
        """Call a light service for the system LED."""
        await self.hass.services.async_call(
            "light",
            service,
            {"entity_id": self.entity_id("light", "system_led"), **data},
            blocking=True,
        )
        await self.settle()


@pytest.fixture
def env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> Iterator[Env]:
    """Return the environment and fail if the integration logs a problem."""
    env = Env(tmp_path, monkeypatch)
    yield env
    messages = [
        record.getMessage()
        for record in caplog.get_records("call")
        if record.levelno >= logging.WARNING
        and "eheimdigital" in record.name + record.getMessage()
    ]
    if env.expected_log is None:
        assert not messages
    else:
        assert len(messages) == 1
        assert env.expected_log in messages[0]


def test_sensors(env: Env) -> None:
    """The heater has a temperature, an alert and a heating entity."""

    async def run() -> None:
        async with env:
            await env.setup()
            temperature = env.state("sensor", "current_temperature")
            assert float(temperature.state) == 24.2
            assert temperature.attributes["unit_of_measurement"] == "°C"
            assert temperature.attributes["device_class"] == "temperature"
            assert temperature.attributes["state_class"] == "measurement"
            assert env.state("sensor", "alert_state").state == "no_error"
            assert env.state("binary_sensor", "is_heating").state == "on"

            for raw, expected in (
                (1, "temperature_too_high"),
                (2, "temperature_too_low"),
                (9, "unknown"),
            ):
                env.heater.data["alertState"] = raw
                env.heater.data["isHeating"] = 0
                await env.entry.runtime_data.async_refresh()
                await env.settle()
                assert env.state("sensor", "alert_state").state == expected
                assert env.state("binary_sensor", "is_heating").state == "off"

    asyncio.run(run())


def test_offsets_are_differences(env: Env) -> None:
    """With US units, a difference of -2 °C must not become 28.4 °F."""

    async def run() -> None:
        async with env:
            env.hass.config.units = US_CUSTOMARY_SYSTEM
            await env.setup()
            for key in ("temperature_offset", "night_temperature_offset"):
                state = env.state("number", key)
                assert state.attributes["device_class"] == "temperature_delta"
            state = env.state("number", "night_temperature_offset")
            assert state.attributes["unit_of_measurement"] == "°C"
            assert float(state.state) == -2
            temperature = env.state("sensor", "current_temperature")
            assert temperature.attributes["unit_of_measurement"] == "°F"
            assert float(temperature.state) == pytest.approx(75.6, abs=0.05)

    asyncio.run(run())


def test_system_led(env: Env) -> None:
    """The system LED can be dimmed, turned off and on with the last level."""

    async def run() -> None:
        async with env:
            await env.setup()
            led = env.registry.async_get(env.entity_id("light", "system_led"))
            assert led.entity_category == "config"
            assert env.state("light", "system_led").state == "on"

            await env.call("turn_on", brightness_pct=30)
            assert env.heater.usrdta["sysLED"] == 30
            await env.call("turn_off")
            assert env.heater.usrdta["sysLED"] == 0
            assert env.state("light", "system_led").state == "off"
            await env.call("turn_on")
            assert env.heater.usrdta["sysLED"] == 30
            assert env.state("light", "system_led").state == "on"
            await env.call("turn_on", brightness=1)
            assert env.heater.usrdta["sysLED"] == 1

            # Only the LED level changes, no heater setting.
            assert {p["title"] for p in env.heater.received} == {"USRDTA"}

    asyncio.run(run())


def test_climate_and_second_device(env: Env) -> None:
    """The climate entity shows temperatures; a second device links to the main one."""
    second = "00:00:00:00:00:03"

    async def run() -> None:
        async with env:
            await env.setup()
            hub = env.entry.runtime_data.hub
            await hub.parse_message({**USRDTA, "from": second, "name": "Second"})
            await hub.parse_message({**HEATER_DATA, "from": second})
            await env.settle()

            climate = env.hass.states.get(
                env.registry.async_get_entity_id("climate", DOMAIN, MAC)
            )
            assert climate.attributes["temperature"] == 24
            assert climate.attributes["current_temperature"] == 24.2

            entry_id = env.registry.async_get_entity_id("climate", DOMAIN, second)
            devices = device_registry.async_get(env.hass)
            device = devices.async_get(env.registry.async_get(entry_id).device_id)
            main = devices.async_get(
                env.registry.async_get(climate.entity_id).device_id
            )
            assert device.via_device_id == main.id

    asyncio.run(run())


def test_offline_heater(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    """Without an answer, the entities are unavailable until the heater is back."""
    entities = (("sensor", "current_temperature"), ("light", "system_led"))

    async def refresh() -> None:
        await env.entry.runtime_data.async_refresh()
        await env.settle()

    async def run() -> None:
        async with env:
            await env.setup()
            monkeypatch.setattr(
                "custom_components.eheimdigital_alt.coordinator.RESPONSE_TIMEOUT",
                0.3,
                raising=False,
            )
            await refresh()
            assert env.heater.connections == 1

            # The connection stays open, but the heater does not answer.
            env.heater.online = False
            await refresh()
            for entity in entities:
                assert env.state(*entity).state == "unavailable"

            env.heater.online = True
            env.heater.data["isTemp"] = 251
            await refresh()
            assert env.heater.connections == 2
            assert env.state("sensor", "current_temperature").state == "25.1"
            assert env.state("light", "system_led").state == "on"

    env.expected_log = "No response from the device"
    asyncio.run(run())


def test_failed_setup_closes_connection(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A setup without an answer does not leave the connection open."""

    async def run() -> None:
        async with env:
            monkeypatch.setattr(
                "custom_components.eheimdigital_alt.coordinator.MAIN_DEVICE_TIMEOUT",
                0.3,
            )
            env.heater.silent = True
            await env.hass.config_entries.async_add(env.entry)
            await env.settle()
            assert env.entry.state.value == "setup_retry"
            assert env.heater.connections == 1
            assert env.heater.open_connections == 0

    asyncio.run(run())


@pytest.mark.parametrize("step", ["user", "reconfigure", "zeroconf"])
def test_config_flow_closes_connection(
    env: Env, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    """The config flow closes its connection with and without an answer."""

    async def run() -> None:
        async with env:
            await env.setup()
            from custom_components.eheimdigital_alt import config_flow

            monkeypatch.setattr(
                config_flow, "async_get_clientsession", lambda _: env.session
            )
            monkeypatch.setattr(config_flow, "MAIN_DEVICE_TIMEOUT", 0.3)
            flow = config_flow.EheimDigitalConfigFlow()
            flow.hass = env.hass
            flow.handler = DOMAIN
            flow.flow_id = "test"
            flow.context = {"source": step, "entry_id": env.entry.entry_id}
            data = {"host": "other.test"}
            if step == "zeroconf":
                data = SimpleNamespace(host="other.test")
            run_step = getattr(flow, f"async_step_{step}")

            env.heater.silent = True
            result = await run_step(data)
            await env.settle()
            assert "cannot_connect" in (
                result.get("reason"),
                (result.get("errors") or {}).get("base"),
            )
            assert env.heater.connections == 2
            # Only the connection of the integration itself is left.
            assert env.heater.open_connections == 1

            # The same flow works when the heater answers again.
            env.heater.silent = False
            if step == "reconfigure":
                result = await run_step(data)
                assert result["reason"] == "reconfigure_successful"
                assert env.entry.data == data
            else:
                with pytest.raises(AbortFlow, match="already_configured"):
                    await run_step(data)
            await env.settle()
            assert env.heater.open_connections == 1

    asyncio.run(run())


def test_old_led_number_is_removed(env: Env) -> None:
    """The number entity of earlier versions does not stay behind."""

    async def run() -> None:
        async with env:
            old = env.registry.async_get_or_create(
                "number", DOMAIN, f"{MAC}_5_system_led"
            )
            await env.setup()
            assert env.registry.async_get(old.entity_id) is None
            assert env.entity_id("light", "system_led") is not None

    asyncio.run(run())


def test_late_light_controller_is_added_once(env: Env) -> None:
    """A light controller gets its entities once, after it has sent all its data."""
    light = "00:00:00:00:00:04"
    entities = (
        ("light", f"{light}_0"),
        ("light", f"{light}_1"),
        ("light", f"{light}_2"),
        ("number", f"{light}_3_system_led"),
    )
    env.heater.mesh_packets = [
        {
            **USRDTA,
            "from": light,
            "name": "Light",
            "version": 3,
            "tankconfig": '["FRESH_PLANTS"]',
            "power": '["34"]',
        }
    ]

    async def run() -> None:
        async with env:
            await env.setup()
            hub = env.entry.runtime_data.hub
            assert light in hub.devices
            for platform, unique_id in entities:
                assert not env.registry.async_get_entity_id(platform, DOMAIN, unique_id)

            for packet in (
                {"title": "CCV", "currentValues": [80, 80, 80]},
                {"title": "CLOCK", "mode": "DAYCL_MODE"},
                {"title": "CLOUD"},
                {"title": "MOON"},
                {"title": "ACCLIMATE"},
            ):
                await hub.parse_message({**packet, "from": light, "to": "USER"})
            await env.settle()
            for platform, unique_id in entities:
                entity_id = env.registry.async_get_entity_id(
                    platform, DOMAIN, unique_id
                )
                assert env.hass.states.get(entity_id) is not None

    # The environment also fails if Home Assistant logs a duplicate unique ID.
    asyncio.run(run())


def test_light_channel(env: Env) -> None:
    """A light channel turns on without a brightness and with the lowest one."""
    light = "00:00:00:00:00:04"
    env.heater.mesh_packets = [
        {
            **USRDTA,
            "from": light,
            "name": "Light",
            "version": 3,
            "tankconfig": '["FRESH_PLANTS"]',
            "power": '["34"]',
        }
    ]

    async def run() -> None:
        async with env:
            await env.setup()
            hub = env.entry.runtime_data.hub
            sent: list[dict] = []
            send_packet = hub.send_packet

            async def receive(title: str, **data: object) -> None:
                await hub.parse_message({
                    "title": title,
                    "from": light,
                    "to": "USER",
                    **data,
                })
                await env.settle()

            async def record(packet: dict) -> None:
                if packet["to"] == light and packet["title"] in {"CCV-SL", "MAN_MODE"}:
                    sent.append(packet)
                await send_packet(packet)

            env.monkeypatch.setattr(hub, "send_packet", record)

            async def call(service: str, **data: object) -> list[int]:
                """Call a service and return the levels sent to the device."""
                sent.clear()
                await env.hass.services.async_call(
                    "light", service, {"entity_id": entity_id, **data}, blocking=True
                )
                levels = [p["currentValues"][0] for p in sent if "currentValues" in p]
                if levels:
                    await receive("CLOCK", mode="MAN_MODE")
                    await receive("CCV", currentValues=[levels[-1], 0, 0])
                return levels

            # The day cycle is off for the night after it faded out.
            await receive("CCV", currentValues=[1, 0, 0])
            await receive("CLOCK", mode="DAYCL_MODE")
            for title in ("CLOUD", "MOON", "ACCLIMATE"):
                await receive(title)
            await receive("CCV", currentValues=[0, 0, 0])
            entity_id = env.registry.async_get_entity_id("light", DOMAIN, f"{light}_0")
            assert env.hass.states.get(entity_id).state == "off"
            assert await call("turn_on") == [100]
            assert env.hass.states.get(entity_id).state == "on"

            assert await call("turn_on", brightness_pct=30) == [30]
            assert await call("turn_on") == []
            assert await call("turn_off") == [0]
            assert env.hass.states.get(entity_id).state == "off"
            assert await call("toggle") == [30]
            assert await call("turn_on", brightness=1) == [1]
            assert env.hass.states.get(entity_id).state == "on"

            # Turned off during the day cycle, it comes back with that level.
            await receive("CLOCK", mode="DAYCL_MODE")
            await receive("CCV", currentValues=[60, 0, 0])
            assert await call("turn_off") == [0]
            assert await call("turn_on") == [60]

    asyncio.run(run())


def test_light_channels_are_independent(env: Env) -> None:
    """A lamp with several channels has one light for each of them."""
    light = "00:00:00:00:00:04"
    env.heater.mesh_packets = [
        {
            **USRDTA,
            "from": light,
            "name": "Light",
            "version": 3,
            # One lamp with the channels white, warm white and blue.
            "tankconfig": '["FRESH_PLANTS"]',
            "power": '["34"]',
        }
    ]

    async def run() -> None:
        async with env:
            await env.setup()
            hub = env.entry.runtime_data.hub
            sent: list[list[int]] = []
            send_packet = hub.send_packet

            async def receive(title: str, **data: object) -> None:
                await hub.parse_message({
                    "title": title,
                    "from": light,
                    "to": "USER",
                    **data,
                })
                await env.settle()

            async def record(packet: dict) -> None:
                if packet["title"] == "CCV-SL":
                    sent.append(list(packet["currentValues"]))
                await send_packet(packet)

            env.monkeypatch.setattr(hub, "send_packet", record)

            for title in ("CLOUD", "MOON", "ACCLIMATE"):
                await receive(title)
            await receive("CLOCK", mode="DAYCL_MODE")
            await receive("CCV", currentValues=[80, 80, 71])
            channels = [
                env.registry.async_get_entity_id("light", DOMAIN, f"{light}_{channel}")
                for channel in range(3)
            ]
            assert None not in channels
            assert not env.registry.async_get_entity_id("light", DOMAIN, f"{light}_3")

            async def call(service: str, target: list[str], **data: object) -> None:
                """Call a service and answer with the new levels."""
                sent.clear()
                await env.hass.services.async_call(
                    "light", service, {"entity_id": target, **data}, blocking=True
                )
                await receive("CLOCK", mode="MAN_MODE")
                await receive("CCV", currentValues=list(sent[-1]))

            def states() -> list[str]:
                return [env.hass.states.get(channel).state for channel in channels]

            # One channel leaves the others as they are.
            await call("turn_off", [channels[1]])
            assert sent == [[80, 0, 71]]
            assert states() == ["on", "off", "on"]
            await call("turn_on", [channels[2]], brightness_pct=10)
            assert sent == [[80, 0, 10]]

            # All channels in one call, each one with its own last brightness.
            await call("turn_off", channels)
            assert sent[-1] == [0, 0, 0]
            assert states() == ["off", "off", "off"]
            await call("turn_on", channels)
            assert sent[-1] == [80, 80, 10]
            assert states() == ["on", "on", "on"]

    asyncio.run(run())


def test_diagnostics_are_redacted(env: Env) -> None:
    """The diagnostics do not contain the email address or credentials."""
    private = {
        "emailAddr": "private-email",
        "usrName": "private-user",
        "api_usrName": "private-api-user",
        "api_password": "private-api-password",
    }
    env.heater.usrdta.update(private)

    async def run() -> None:
        async with env:
            await env.setup()
            from custom_components.eheimdigital_alt import diagnostics

            data = await diagnostics.async_get_config_entry_diagnostics(
                env.hass, env.entry
            )
            usrdta = data["data"][MAC]["usrdta"]
            assert usrdta["name"] == "Heater"
            for key in private:
                assert usrdta[key] == "**REDACTED**"
            assert "private-" not in repr(data)

    asyncio.run(run())
