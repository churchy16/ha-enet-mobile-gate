"""Push-button actuators (e.g. Gira Funkbus behind the radio bus converter)."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, PropertyMock, call, patch

import pytest
from homeassistant.components.cover import CoverEntityFeature
from homeassistant.core import HomeAssistant

from custom_components.enet_mobile_gate import GatewayCoordinator
from custom_components.enet_mobile_gate.button import GatewayStepButton
from custom_components.enet_mobile_gate.client import TERMINATOR, GatewayClient
from custom_components.enet_mobile_gate.config_flow import OptionsFlow
from custom_components.enet_mobile_gate.cover import GatewayCover
from custom_components.enet_mobile_gate.pushbutton import PushButtonController


def frame(message):
    import json

    return json.dumps(message).encode() + TERMINATOR


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "on,long_click,expected",
    [
        (True, None, {"STATE": "ON", "NUMBER": 18}),
        (False, None, {"STATE": "OFF", "NUMBER": 18}),
        (False, "ON", {"STATE": "OFF", "LONG_CLICK": "ON", "NUMBER": 18}),
        (True, "OFF", {"STATE": "ON", "LONG_CLICK": "OFF", "NUMBER": 18}),
    ],
)
async def test_press_frames_match_enet_app(on, long_click, expected):
    import json

    received = []

    async def connected(reader, writer):
        request = json.loads((await reader.readuntil(TERMINATOR))[:-4])
        received.append(request)
        writer.write(frame({"CMD": "ITEM_VALUE_RES", "VALUES": [{"NUMBER": "18", "STATE": "0"}]}))
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(connected, "127.0.0.1", 0)
    async with server:
        client = GatewayClient("127.0.0.1", server.sockets[0].getsockname()[1], timeout=0.5)
        await client.press(18, on, long_click)
    assert received[0]["CMD"] == "ITEM_VALUE_SET"
    assert received[0]["VALUES"] == [expected]
    assert list(received[0]["VALUES"][0]) == list(expected)  # same key order as the app


@pytest.mark.asyncio
async def test_long_press_releases_after_delay():
    client = SimpleNamespace(press=AsyncMock())
    controller = PushButtonController(client, 0.05)
    await controller.long_press(18, False)
    assert client.press.await_args_list == [call(18, False, "ON")]
    await asyncio.sleep(0.1)
    assert client.press.await_args_list == [call(18, False, "ON"), call(18, False, "OFF")]


@pytest.mark.asyncio
async def test_stop_while_held_releases_first_then_short_press():
    client = SimpleNamespace(press=AsyncMock())
    controller = PushButtonController(client, 5)
    await controller.long_press(18, True)
    await controller.stop(18)
    assert client.press.await_args_list == [
        call(18, True, "ON"),
        call(18, True, "OFF"),
        call(18, True),
    ]
    await asyncio.sleep(0.05)
    assert client.press.await_count == 3  # timer was cancelled, no second release


@pytest.mark.asyncio
async def test_stop_uses_last_direction():
    client = SimpleNamespace(press=AsyncMock())
    controller = PushButtonController(client, 5)
    await controller.short_press(18, False)
    await controller.stop(18)
    assert client.press.await_args_list[-1] == call(18, False)


def coordinator(options):
    return SimpleNamespace(
        gateway_device_id="gateway-device",
        config_entry=SimpleNamespace(
            unique_id="test", data={"invert_cover_position": True}, options=options
        ),
        data={},
        last_update_success=False,
        pushbutton=SimpleNamespace(
            long_press=AsyncMock(), short_press=AsyncMock(), stop=AsyncMock()
        ),
        client=SimpleNamespace(set_value=AsyncMock()),
        async_request_refresh=AsyncMock(),
    )


@pytest.mark.asyncio
async def test_pushbutton_cover():
    c = coordinator({"pushbutton_channels": [18]})
    cover = GatewayCover(c, {"NUMBER": 18, "NAME": "Kamin", "TYPE": "Jalousie"})
    assert cover.available  # no state feedback needed
    assert cover.assumed_state
    assert cover.current_cover_position is None
    assert cover.supported_features == (
        CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
    )
    await cover.async_open_cover()
    c.pushbutton.long_press.assert_awaited_with(18, True)
    await cover.async_close_cover()
    c.pushbutton.long_press.assert_awaited_with(18, False)
    await cover.async_stop_cover()
    c.pushbutton.stop.assert_awaited_with(18)
    c.client.set_value.assert_not_awaited()


def test_regular_cover_unchanged():
    c = coordinator({"pushbutton_channels": [18]})
    cover = GatewayCover(c, {"NUMBER": 16, "NAME": "SchlaZi", "TYPE": "Jalousie"})
    assert not cover.assumed_state
    assert not cover.available  # still needs state feedback
    assert CoverEntityFeature.SET_POSITION in cover.supported_features


@pytest.mark.asyncio
async def test_step_buttons():
    c = coordinator({"pushbutton_channels": [18]})
    item = {"NUMBER": 18, "NAME": "Kamin", "TYPE": "Jalousie"}
    up = GatewayStepButton(c, item, "step_up")
    down = GatewayStepButton(c, item, "step_down")
    assert up.unique_id == "test_18_step_up"
    assert up.translation_key == "step_up"
    await up.async_press()
    c.pushbutton.short_press.assert_awaited_with(18, True)
    await down.async_press()
    c.pushbutton.short_press.assert_awaited_with(18, False)


async def test_coordinator_skips_pushbutton_channels(tmp_path):
    hass = HomeAssistant(str(tmp_path))
    entry = SimpleNamespace(
        unique_id="gateway", async_on_unload=Mock(), options={"pushbutton_channels": [18]}
    )
    client = SimpleNamespace(states=AsyncMock(return_value={}))
    items = [
        {"NUMBER": 16, "TYPE": "Jalousie", "NAME": "SchlaZi"},
        {"NUMBER": 18, "TYPE": "Jalousie", "NAME": "Kamin"},
    ]
    c = GatewayCoordinator(hass, entry, client, {"ITEMS": items})
    registry = Mock()
    registry.async_get_entity_id.return_value = None
    with patch("custom_components.enet_mobile_gate.er.async_get", return_value=registry):
        await c._async_update_data()
    client.states.assert_awaited_once_with([16])


async def test_options_flow(tmp_path):
    items = [
        {"NUMBER": 16, "TYPE": "Jalousie", "NAME": "SchlaZi"},
        {"NUMBER": 18, "TYPE": "Jalousie", "NAME": "Kamin"},
        {"NUMBER": 20, "TYPE": "Binaer", "NAME": "Socket"},
    ]
    entry = SimpleNamespace(options={}, runtime_data=SimpleNamespace(items=items))
    flow = OptionsFlow()
    flow.hass = HomeAssistant(str(tmp_path))
    with patch.object(OptionsFlow, "config_entry", new_callable=PropertyMock) as prop:
        prop.return_value = entry
        form = await flow.async_step_init()
        assert form["type"] == "form"
        schema = form["data_schema"].schema
        selector = next(v for k, v in schema.items() if k == "pushbutton_channels")
        assert [o["value"] for o in selector.config["options"]] == ["16", "18"]
        assert next(k for k in schema if k == "import_scenes").default() is True
        result = await flow.async_step_init(
            {"import_scenes": False, "pushbutton_channels": ["18"], "release_delay": 1.5}
        )
    assert result["type"] == "create_entry"
    assert result["data"] == {
        "pushbutton_channels": [18],
        "release_delay": 1.5,
        "import_scenes": False,
    }


@pytest.mark.asyncio
async def test_assumed_state_like_mqtt_optimistic():
    client = SimpleNamespace(press=AsyncMock())
    controller = PushButtonController(client, 5)
    changes = []
    controller.add_listener(18, lambda: changes.append(controller.is_closed(18)))
    assert controller.is_closed(18) is None
    await controller.long_press(18, False)  # close
    assert controller.is_closed(18) is True
    await controller.stop(18)  # stop keeps the last assumption
    assert controller.is_closed(18) is True
    await controller.short_press(18, False)  # step down from closed stays closed
    assert controller.is_closed(18) is True
    await controller.short_press(18, True)  # step up: partly open
    assert controller.is_closed(18) is False
    await controller.long_press(18, True)  # open: already "open", no extra update
    assert changes == [True, False]
    controller.cancel_all()


@pytest.mark.asyncio
async def test_restore_does_not_override_newer_state():
    controller = PushButtonController(SimpleNamespace(press=AsyncMock()), 5)
    controller.restore(18, True)
    assert controller.is_closed(18) is True
    await controller.long_press(18, True)
    controller.restore(18, True)
    assert controller.is_closed(18) is False
    controller.cancel_all()


def test_cover_reports_assumed_state():
    c = coordinator({"pushbutton_channels": [18]})
    c.pushbutton = PushButtonController(SimpleNamespace(press=AsyncMock()), 5)
    cover = GatewayCover(c, {"NUMBER": 18, "NAME": "Kamin", "TYPE": "Jalousie"})
    assert cover.is_closed is None
    c.pushbutton.restore(18, True)
    assert cover.is_closed is True
