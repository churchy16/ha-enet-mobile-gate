"""Push-button control for actuators without state feedback.

Observed with the eNet app on Gira Funkbus blind actuators (STATE ON = up):

  long press (full travel): {"STATE":"ON","LONG_CLICK":"ON"} ... {"STATE":"ON","LONG_CLICK":"OFF"}
  short press (step/stop):  {"STATE":"ON"}

Any short press stops a moving blind.
"""

from __future__ import annotations

import asyncio
import logging

from .client import GatewayClient, GatewayError

_LOGGER = logging.getLogger(__name__)


class PushButtonController:
    def __init__(self, client: GatewayClient, delay: float) -> None:
        self.client = client
        self.delay = delay
        self._pending: dict[int, tuple[bool, asyncio.Task]] = {}
        self._last: dict[int, bool] = {}

    async def long_press(self, number: int, up: bool) -> None:
        """Press and hold, released automatically after the configured delay."""
        await self.release(number)
        self._last[number] = up
        await self.client.press(number, up, "ON")
        task = asyncio.create_task(self._release_later(number, up))
        self._pending[number] = (up, task)

    async def short_press(self, number: int, up: bool) -> None:
        await self.release(number)
        self._last[number] = up
        await self.client.press(number, up)

    async def stop(self, number: int) -> None:
        """Short press in the last direction (stops a moving blind)."""
        await self.release(number)
        await self.client.press(number, self._last.get(number, True))

    async def release(self, number: int) -> None:
        """Release a held button now instead of waiting for the timer."""
        pending = self._pending.pop(number, None)
        if pending is None:
            return
        up, task = pending
        if task.done():
            return
        task.cancel()
        await self.client.press(number, up, "OFF")

    async def _release_later(self, number: int, up: bool) -> None:
        await asyncio.sleep(self.delay)
        if self._pending.get(number, (None, None))[1] is asyncio.current_task():
            del self._pending[number]
        try:
            await self.client.press(number, up, "OFF")
        except GatewayError as err:
            _LOGGER.warning("Could not release channel %s: %s", number, err)

    def cancel_all(self) -> None:
        for _, task in self._pending.values():
            task.cancel()
        self._pending.clear()
