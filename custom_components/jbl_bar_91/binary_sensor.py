"""Rear speaker docking, Bluetooth and Ethernet connections, readiness."""
from __future__ import annotations

from datetime import UTC, datetime

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import JblBarConfigEntry
from .entity import JblBarEntity, ethernet_port
from .ready import is_ready, ready_list, ready_reported, ready_state
from .timers import timer_list, timers_installed


async def async_setup_entry(hass: HomeAssistant, entry: JblBarConfigEntry, add: AddConfigEntryEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    add([JblBarRearDocked(coordinator, "rear_docked"), JblBarBluetooth(coordinator, "bluetooth_connected"),
         JblBarCommandRunning(coordinator, "command_running")])
    if timers_installed(coordinator.data):
        add([JblBarTimerRinging(coordinator, "timer_ringing")])
    if ethernet_port(coordinator.data):
        add([JblBarEthernet(coordinator, "ethernet")])
    if ready_reported(coordinator.data):
        add([JblBarReady(coordinator, "ready")])


class JblBarRearDocked(JblBarEntity, BinarySensorEntity):
    _attr_icon = "mdi:speaker-wireless"

    @property
    def is_on(self) -> bool | None:
        return self.sound.get("rear_docked")


class JblBarBluetooth(JblBarEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def is_on(self) -> bool | None:
        return (self.state_doc.get("bluetooth") or {}).get("connected", False)


class JblBarEthernet(JblBarEntity, BinarySensorEntity):
    """A cable in the ETHERNET port, with a link. The bar turns Wi-Fi off meanwhile."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:ethernet"

    @property
    def _port(self) -> dict:
        return self.state_doc.get("ethernet") or {}

    @property
    def is_on(self) -> bool | None:
        return self._port.get("connected") if self._port.get("available") else None

    @property
    def extra_state_attributes(self) -> dict:
        port = self._port
        if not port.get("connected"):
            return {}
        return {key: port[key] for key in ("ip", "speed_mbps", "duplex") if port.get(key) is not None}


class JblBarCommandRunning(JblBarEntity, BinarySensorEntity):
    """On while a command runs: from Home Assistant, from another client, or a calibration.

    Scripts can wait on it, e.g. wait_template: "{{ is_state('binary_sensor.jbl_bar_9_1_command_running', 'off') }}".
    """

    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:progress-clock"

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def is_on(self) -> bool:
        return self.coordinator.busy

    @property
    def extra_state_attributes(self) -> dict:
        control = self.state_doc.get("control") or {}
        action = self.coordinator.local_action or control.get("action")
        source = "home_assistant" if self.coordinator.local_action else "remote" if self.coordinator.remote_busy else None
        return {"action": action, "source": source}


class JblBarTimerRinging(JblBarEntity, BinarySensorEntity):
    """On while a timer rings on the bar (until a key on the JBL remote, a cancel, or 10 minutes).

    Automations can use it to tell a phone as well.
    """

    _attr_icon = "mdi:alarm-bell"

    def _ringing(self) -> list[dict]:
        return [t for t in timer_list(self.state_doc) if t.get("ringing")]

    @property
    def is_on(self) -> bool:
        return bool(self._ringing())

    @property
    def extra_state_attributes(self) -> dict:
        return {"names": [t.get("text") or "" for t in self._ringing()]}


class JblBarReady(JblBarEntity, BinarySensorEntity):
    """On once the bar is on and settled: nothing left that cuts or changes the sound.

    After a wake the remote lists what still runs (pending: mode, wake, control,
    eq, center, bass, settling…); after_play what happens once audio plays (the
    kept Front EQ, about 2 s muted about 6 s after Standard audio starts). A
    command sent by Home Assistant and not answered yet also holds it off.
    Scripts can wait on it before they play something.
    """

    _attr_icon = "mdi:check-circle-outline"

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and ready_reported(self.state_doc)

    @property
    def is_on(self) -> bool:
        return is_ready(self.state_doc) and not self.coordinator.busy

    @property
    def extra_state_attributes(self) -> dict:
        pending = ready_list(self.state_doc, "pending")
        if self.coordinator.busy and "control" not in pending:
            pending.append("control")
        since_ms = (ready_state(self.state_doc) or {}).get("since_ms")
        since = datetime.fromtimestamp(since_ms / 1000, UTC).isoformat() if isinstance(since_ms, int) and since_ms > 0 else None
        return {"pending": pending, "after_play": ready_list(self.state_doc, "after_play"), "since": since}
