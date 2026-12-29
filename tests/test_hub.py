"""Tests for the handling of USRDTA packets."""

import asyncio
import logging
from unittest.mock import AsyncMock, Mock

import pytest
from lib.hub import EheimDigitalHub

MAC = "00:00:00:00:00:02"
USRDTA = {
    "title": "USRDTA",
    "from": MAC,
    "name": "Heater",
    "aqName": "Aquarium",
    "version": 5,
    "sysLED": 50,
    "to": "USER",
}


def create_hub() -> EheimDigitalHub:
    """Return a hub with a mocked connection that knows one heater."""
    hub = EheimDigitalHub(session=Mock(), loop=Mock(), receive_callback=AsyncMock())
    hub.send_packet = AsyncMock()
    asyncio.run(hub.parse_message(USRDTA))
    return hub


def test_usrdta_updates_known_device() -> None:
    """A later USRDTA packet updates the values of the same device object."""
    hub = create_hub()
    device = hub.devices[MAC]
    assert device.sys_led == 50

    asyncio.run(hub.parse_message({**USRDTA, "sysLED": 20}))

    assert hub.devices[MAC] is device
    assert device.sys_led == 20
    assert hub.receive_callback.await_count == 2


def test_set_sys_led_requests_new_state() -> None:
    """The new value is sent to the device first and then read back."""
    hub = create_hub()

    asyncio.run(hub.devices[MAC].set_sys_led(20))

    sent, request = (call.args[0] for call in hub.send_packet.await_args_list)
    assert sent == {**USRDTA, "sysLED": 20, "to": MAC, "from": "USER"}
    assert request == {"title": "GET_USRDTA", "to": MAC, "from": "USER"}


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"from": None},
        {"from": "USER"},
        {"title": None},
        {"title": "MESH_NETWORK", "clientList": []},
        {"title": "OTHER"},
    ],
)
def test_debug_log_is_redacted(caplog: pytest.LogCaptureFixture, changes: dict) -> None:
    """No kind of packet writes the email address or credentials to the log."""
    hub = create_hub()
    private = {
        "emailAddr": "private-email",
        "usrName": "private-user",
        "api_usrName": "private-api-user",
        "api_password": "private-api-password",
    }
    packet = {**USRDTA, **private, **changes}
    packet = {key: value for key, value in packet.items() if value is not None}

    with caplog.at_level(logging.DEBUG):
        asyncio.run(hub.parse_message(packet))

    assert "private-" not in caplog.text
    assert caplog.text.count("**REDACTED**") == len(private)
    assert "Aquarium" in caplog.text
    if not changes:
        # Only the log is redacted, the device needs the values.
        assert hub.devices[MAC].usrdta["api_password"] == "private-api-password"
