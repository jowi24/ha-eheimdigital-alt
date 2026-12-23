"""Tests for the thermocontrol+e temperature scaling."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from lib.heater import EheimDigitalHeater

HEATER_DATA = {
    "title": "HEATER_DATA",
    "from": "00:00:00:00:00:02",
    "mUnit": 0,
    "sollTemp": 240,
    "isTemp": 242,
    "hystLow": 5,
    "hystHigh": 5,
    "offset": 1,
    "active": 1,
    "isHeating": 1,
    "mode": 0,
    "sync": "",
    "partnerName": "",
    "dayStartT": 480,
    "nightStartT": 1200,
    "nReduce": -2,
    "alertState": 0,
    "to": "USER",
}


@pytest.fixture
def heater() -> EheimDigitalHeater:
    """Return a heater with a mocked hub, so no packet leaves the test."""
    device = EheimDigitalHeater(
        Mock(send_packet=AsyncMock()), {"from": HEATER_DATA["from"]}
    )
    asyncio.run(device.parse_message(HEATER_DATA))
    return device


@pytest.mark.parametrize("raw", [-5, -2, -0.5, 0, 1.5, 5])
def test_read_night_temperature_offset(heater: EheimDigitalHeater, raw: float) -> None:
    """The device reports nReduce in degrees."""
    asyncio.run(heater.parse_message({**HEATER_DATA, "nReduce": raw}))
    assert heater.night_temperature_offset == raw


@pytest.mark.parametrize("value", [-5.0, -2.0, -0.5, 0.0, 1.5, 5.0])
def test_write_night_temperature_offset(
    heater: EheimDigitalHeater, value: float
) -> None:
    """The device expects nReduce in degrees; other settings stay unchanged."""
    asyncio.run(heater.set_night_temperature_offset(value))
    packet = heater.hub.send_packet.await_args.args[0]
    assert packet["title"] == "SET_EHEATER_PARAM"
    assert packet["nReduce"] == value
    assert packet["sollTemp"] == HEATER_DATA["sollTemp"]
    assert packet["offset"] == HEATER_DATA["offset"]


def test_temperature_offset_uses_tenths(heater: EheimDigitalHeater) -> None:
    """The normal offset is in tenths of a degree in both directions."""
    assert heater.temperature_offset == 0.1
    asyncio.run(heater.set_temperature_offset(-1.5))
    packet = heater.hub.send_packet.await_args.args[0]
    assert packet["offset"] == -15
    assert packet["nReduce"] == HEATER_DATA["nReduce"]
