"""Media player: power, volume, mute, source, playback, now playing and announcements."""
from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import voluptuous as vol

from homeassistant.components import media_source
from homeassistant.components.media_player import (
    BrowseMedia,
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature as F,
    MediaPlayerState,
    MediaType,
    async_process_play_media_url,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .announce import (
    ANNOUNCE,
    ANNOUNCE_AFTER,
    ANNOUNCE_STARTING,
    CAST_DEFAULT_RECEIVER,
    RESTORE_AFTER_MAX,
    URL_MAX,
    VOLUME_MAX as ANNOUNCE_VOLUME_MAX,
    announce_installed,
    announce_parameters,
    announce_state,
)
from .const import DOMAIN, SOURCES, VOLUME_MAX
from .timers import TIMER, TIMER_RING_DEFAULT, TIMER_SOUNDS, TIMER_VOLUME_DEFAULT, fold_name, timer_list
from .coordinator import JblBarConfigEntry
from .entity import JblBarEntity
from .messages import message_options

PLAYBACK = {
    F.PLAY: "media_play",
    F.PAUSE: "media_pause",
    F.STOP: "media_stop",
    F.NEXT_TRACK: "media_next",
    F.PREVIOUS_TRACK: "media_previous",
}


async def async_setup_entry(hass: HomeAssistant, entry: JblBarConfigEntry, add: AddConfigEntryEntitiesCallback) -> None:
    add([JblBarMediaPlayer(entry.runtime_data, "media_player")])
    platform = entity_platform.async_get_current_platform()
    # Front display messages (remote extension bar91.display-message).
    platform.async_register_entity_service(
        "display_message",
        {
            vol.Required("message"): vol.All(cv.string, vol.Length(min=1, max=64)),
            vol.Optional("id"): vol.All(cv.string, vol.Match(r"^[a-z0-9_-]{1,32}$")),
            vol.Optional("repeat"): vol.All(vol.Coerce(int), vol.Range(min=1, max=99)),
            vol.Optional("duration"): cv.positive_time_period,
            vol.Optional("forever"): cv.boolean,
            vol.Optional("clear_on_key"): cv.boolean,
            vol.Optional("when_on"): cv.boolean,
            vol.Optional("keep_in_recent"): cv.boolean,
        },
        "async_display_message",
    )
    platform.async_register_entity_service(
        "display_cancel",
        {vol.Optional("id"): vol.All(cv.string, vol.Match(r"^[a-z0-9_-]{1,32}$"))},
        "async_display_cancel",
    )
    # Timers on the front display (remote extension bar91.timer).
    platform.async_register_entity_service(
        "timer_start",
        {
            vol.Required("duration"): cv.positive_time_period,
            vol.Optional("name"): vol.All(cv.string, vol.Length(max=64)),
            vol.Optional("show_time_left"): cv.boolean,
            vol.Optional("sound"): vol.In(TIMER_SOUNDS),
            vol.Optional("sound_volume"): vol.All(vol.Coerce(int), vol.Range(min=1, max=30)),
            vol.Optional("ring_for"): cv.positive_time_period,
            vol.Optional("keep_in_recent"): cv.boolean,
        },
        "async_timer_start",
    )
    platform.async_register_entity_service(
        "timer_cancel",
        {
            vol.Optional("name"): vol.All(cv.string, vol.Length(max=64)),
            vol.Optional("id"): vol.All(cv.string, vol.Match(r"^t[0-9]{1,9}$")),
            vol.Optional("all"): cv.boolean,
        },
        "async_timer_cancel",
    )
    # Announcements (remote extension bar91.announce).
    platform.async_register_entity_service(
        "announce",
        {
            vol.Required("media_id"): vol.All(cv.string, vol.Length(min=1, max=URL_MAX)),
            vol.Optional("volume"): vol.All(vol.Coerce(int), vol.Range(min=0, max=ANNOUNCE_VOLUME_MAX)),
            vol.Optional("restore"): cv.boolean,
            vol.Optional("restore_after"): vol.All(vol.Coerce(int), vol.Range(min=0, max=RESTORE_AFTER_MAX)),
            vol.Optional("skip_on_tv"): cv.boolean,
            vol.Optional("title"): vol.All(cv.string, vol.Length(max=64)),
            vol.Optional("wait"): cv.boolean,
        },
        "async_announce",
    )
    platform.async_register_entity_service(
        "timer_extend",
        {
            vol.Optional("duration"): cv.positive_time_period,
            vol.Optional("name"): vol.All(cv.string, vol.Length(max=64)),
            vol.Optional("id"): vol.All(cv.string, vol.Match(r"^t[0-9]{1,9}$")),
        },
        "async_timer_extend",
    )


class JblBarMediaPlayer(JblBarEntity, MediaPlayerEntity):
    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_source_list = [name for name, _ in SOURCES.values()]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Address sent to the bar -> the media id asked for (they differ for a
        # media source or a signed Home Assistant address): the media id is
        # what callers compare (a voice satellite waits for its own answer).
        self._announced: dict[str, str] = {}

    @property
    def supported_features(self) -> F:
        features = F.TURN_ON | F.TURN_OFF | F.VOLUME_SET | F.VOLUME_STEP | F.VOLUME_MUTE | F.SELECT_SOURCE
        controls = self.state_doc.get("media_controls") or []
        for feature, action in PLAYBACK.items():
            if action in controls:
                features |= feature
        if announce_installed(self.state_doc):
            features |= F.PLAY_MEDIA | F.MEDIA_ANNOUNCE | F.BROWSE_MEDIA
        return features

    @property
    def _announce(self) -> dict[str, Any]:
        return announce_state(self.state_doc) or {}

    @property
    def _cast(self) -> dict[str, Any]:
        return ((self.state_doc.get("streaming") or {}).get("cast")) or {}

    @property
    def state(self) -> MediaPlayerState | None:
        # An announcement wakes the bar: it plays before the power reads On.
        status = self._announce.get("status")
        if status == "playing":
            return MediaPlayerState.PLAYING
        if status in ANNOUNCE_STARTING:
            return MediaPlayerState.BUFFERING
        power = self.state_doc.get("power")
        if power == "Standby":
            return MediaPlayerState.OFF
        if power != "On":
            return None
        if status in ANNOUNCE_AFTER and self._cast.get("app_id") in (None, "", CAST_DEFAULT_RECEIVER):
            # Over: the Cast status can still read PLAYING for a moment.
            return MediaPlayerState.IDLE
        player = self._cast.get("player_state")
        if player == "PLAYING":
            return MediaPlayerState.PLAYING
        if player == "PAUSED":
            return MediaPlayerState.PAUSED
        if (self.state_doc.get("streaming") or {}).get("active"):
            return MediaPlayerState.PLAYING
        return MediaPlayerState.ON

    @property
    def volume_level(self) -> float | None:
        volume = self.state_doc.get("volume")
        return None if volume is None else volume / VOLUME_MAX

    @property
    def is_volume_muted(self) -> bool | None:
        return self.state_doc.get("muted")

    @property
    def source(self) -> str | None:
        found = SOURCES.get(self.state_doc.get("input", ""))
        return found[0] if found else self.state_doc.get("input")

    @property
    def app_name(self) -> str | None:
        return (self.state_doc.get("streaming") or {}).get("service")

    @property
    def _announcement(self) -> dict[str, Any] | None:
        """The announcement starting or playing, if any."""
        announce = self._announce
        if announce.get("status") in (*ANNOUNCE_STARTING, "playing") and announce.get("url"):
            return announce
        return None

    @property
    def media_content_id(self) -> str | None:
        announcement = self._announcement
        if announcement is None:
            return None
        return self._announced.get(announcement["url"], announcement["url"])

    @property
    def media_content_type(self) -> str | None:
        return MediaType.MUSIC if self._announcement is not None else None

    @property
    def media_title(self) -> str | None:
        announcement = self._announcement
        if announcement is not None:
            return announcement.get("title")
        return self._cast.get("title")

    @property
    def media_artist(self) -> str | None:
        return self._cast.get("artist")

    @property
    def media_album_name(self) -> str | None:
        return self._cast.get("album")

    async def async_turn_on(self) -> None:
        if self.state_doc.get("power") != "On":
            await self.coordinator.async_action("power")

    async def async_turn_off(self) -> None:
        if self.state_doc.get("power") == "On":
            await self.coordinator.async_action("power")

    async def async_volume_up(self) -> None:
        await self.coordinator.async_action("volume_up")

    async def async_volume_down(self) -> None:
        await self.coordinator.async_action("volume_down")

    async def async_set_volume_level(self, volume: float) -> None:
        target = max(0, min(VOLUME_MAX, round(volume * VOLUME_MAX)))
        await self.coordinator.async_step_to(
            lambda current: "volume_up" if current < target else "volume_down",
            lambda doc: doc.get("volume"),
            target,
            VOLUME_MAX,
        )

    async def async_mute_volume(self, mute: bool) -> None:
        if bool(self.state_doc.get("muted")) != mute:
            await self.coordinator.async_action("mute")

    async def async_select_source(self, source: str) -> None:
        for name, action in SOURCES.values():
            if name == source:
                await self.coordinator.async_action(action)
                return

    async def _playback(self, feature: F) -> None:
        await self.coordinator.async_action(PLAYBACK[feature])

    async def async_media_play(self) -> None:
        await self._playback(F.PLAY)

    async def async_media_pause(self) -> None:
        await self._playback(F.PAUSE)

    async def async_media_stop(self) -> None:
        await self._playback(F.STOP)

    async def async_media_next_track(self) -> None:
        await self._playback(F.NEXT_TRACK)

    async def async_browse_media(self, media_content_type: MediaType | str | None = None, media_content_id: str | None = None) -> BrowseMedia:
        """Sounds from Home Assistant's media sources (spoken text, local media)."""
        return await media_source.async_browse_media(
            self.hass, media_content_id, content_filter=lambda item: item.media_content_type.startswith("audio/")
        )

    async def async_play_media(self, media_type: MediaType | str, media_id: str, **kwargs: Any) -> None:
        """Play a sound once on the bar, as an announcement (with or without announce).

        The bar wakes without switching to Standard or applying the Front EQ,
        the volume is raised to the minimum set in the options, and the bar is
        put back after the chosen delay. Extra values (volume, restore,
        restore_after, skip_on_tv, title) override the options for this call.
        """
        await self._announce_media(media_type, media_id, kwargs.get("extra") or {})

    async def async_announce(
        self,
        media_id: str,
        volume: int | None = None,
        restore: bool | None = None,
        restore_after: int | None = None,
        skip_on_tv: bool | None = None,
        title: str | None = None,
        wait: bool | None = None,
    ) -> None:
        """jbl_bar_91.announce: play a sound once on the bar; wait: until it has played."""
        overrides = {"volume": volume, "restore": restore, "restore_after": restore_after, "skip_on_tv": skip_on_tv, "title": title}
        url = await self._announce_media(MediaType.MUSIC, media_id, overrides)
        if wait:
            await self._wait_announcement(url)

    async def _announce_media(self, media_type: MediaType | str, media_id: str, overrides: dict[str, Any]) -> str:
        if not announce_installed(self.state_doc):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="announce_unsupported")
        requested = media_id
        content_type: str | None = str(media_type) if media_type else None
        if media_source.is_media_source_id(media_id):
            sourced = await media_source.async_resolve_media(self.hass, media_id, self.entity_id)
            media_id, content_type = sourced.url, sourced.mime_type
        url = async_process_play_media_url(self.hass, media_id)
        if len(url) > URL_MAX:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="announce_url_too_long")
        parameters = announce_parameters(url, content_type, dict(self.coordinator.config_entry.options), overrides)
        self._announced[url] = requested
        while len(self._announced) > 8:
            self._announced.pop(next(iter(self._announced)))
        await self.extension_action(ANNOUNCE, "play", parameters, "announce_unsupported")
        return url

    async def _wait_announcement(self, url: str) -> None:
        """Wait until the sound sent to url has played; raise if it failed."""
        loop = asyncio.get_running_loop()
        started, deadline = False, loop.time() + 45
        while loop.time() < deadline:
            announce = self._announce
            status, current = announce.get("status"), announce.get("url") == url
            if current and status == "playing":
                if not started:
                    started, deadline = True, loop.time() + 600
            elif started or (current and status in ANNOUNCE_AFTER) or (status == "idle" and not announce.get("queued")):
                # Over. An error is cleared when a sound starts: one left means
                # this sound did not play.
                if not started and announce.get("error"):
                    raise HomeAssistantError(
                        translation_domain=DOMAIN, translation_key="announce_failed", translation_placeholders={"error": announce["error"]}
                    )
                return
            await asyncio.sleep(0.2)
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="announce_timeout")

    async def async_media_previous_track(self) -> None:
        await self._playback(F.PREVIOUS_TRACK)

    async def async_display_message(
        self,
        message: str,
        id: str | None = None,
        repeat: int | None = None,
        duration: timedelta | None = None,
        forever: bool | None = None,
        clear_on_key: bool | None = None,
        when_on: bool | None = None,
        keep_in_recent: bool | None = None,
    ) -> None:
        """Show a message on the bar's front display (on or in standby, or once the bar is on)."""
        if sum(x is not None and x is not False for x in (repeat, duration, forever)) > 1:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="display_one_length")
        parameters: dict[str, Any] = {"text": message}
        if id:
            parameters["id"] = id
        if repeat is not None:
            parameters["repeat"] = repeat
        if duration is not None:
            seconds = int(duration.total_seconds())
            if not 1 <= seconds <= 86400:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="display_duration")
            parameters["duration_s"] = seconds
        if forever:
            parameters["forever"] = True
        if clear_on_key:
            parameters["stop_on_key"] = True  # any key on the JBL remote clears it
        if when_on:
            if "when_on" not in message_options(self.state_doc):
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="display_when_on_unsupported")
            parameters["when_on"] = True  # held while the bar is in standby
        if keep_in_recent is False:
            self.coordinator.recent.skip_next("message", id or "default")
        await self.display_action("show", parameters)

    async def async_display_cancel(self, id: str | None = None) -> None:
        """Stop a message (by id), or every message."""
        await self.display_action("cancel", {"id": id} if id else None)

    async def async_timer_start(
        self,
        duration: timedelta,
        name: str | None = None,
        show_time_left: bool | None = None,
        sound: str | None = None,
        sound_volume: int | None = None,
        ring_for: timedelta | None = None,
        keep_in_recent: bool | None = None,
    ) -> None:
        """Start a timer on the bar's front display."""
        seconds = int(duration.total_seconds())
        if not 1 <= seconds <= 43200:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="timer_duration")
        parameters: dict[str, Any] = {"duration_s": seconds}
        if name and name.strip():
            parameters["text"] = name
        if show_time_left:
            parameters["countdown"] = True
        sound = sound or "off"
        parameters["sound"] = sound
        if sound != "off":
            parameters["sound_volume"] = sound_volume or TIMER_VOLUME_DEFAULT
            ring = int(ring_for.total_seconds()) if ring_for is not None else TIMER_RING_DEFAULT
            if not 3 <= ring <= 300:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="timer_ring")
            parameters["ring_s"] = ring
        if keep_in_recent is False:
            # Its key among the recent ones: the name as the bar keeps it, whole minutes.
            self.coordinator.recent.skip_next("timer", (fold_name(parameters.get("text") or ""), max(1, round(seconds / 60))))
        await self.extension_action(TIMER, "start", parameters, "timer_unsupported")

    async def async_timer_cancel(self, name: str | None = None, id: str | None = None, all: bool | None = None) -> None:
        """Stop a timer by name or id, or every timer."""
        timers = timer_list(self.state_doc)
        if all:
            ids = [t["id"] for t in timers]
        elif id:
            ids = [id]
        elif name is not None:
            wanted = fold_name(name)
            ids = [t["id"] for t in timers if (t.get("text") or "") == wanted]
            if not ids:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="timer_not_found", translation_placeholders={"name": name})
        else:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="timer_which")
        for timer_id in ids:
            await self.extension_action(TIMER, "cancel", {"id": timer_id}, "timer_unsupported")

    async def async_timer_extend(self, duration: timedelta | None = None, name: str | None = None, id: str | None = None) -> None:
        """Add time to a running timer (1 minute by default): by name or id, else the next one to end."""
        seconds = int(duration.total_seconds()) if duration is not None else 60
        if not 1 <= seconds <= 3600:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="timer_extend_duration")
        running = [t for t in timer_list(self.state_doc) if not t.get("ringing")]
        if id:
            target = id
        elif name is not None:
            wanted = fold_name(name)
            found = [t["id"] for t in running if (t.get("text") or "") == wanted]
            if not found:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="timer_not_found", translation_placeholders={"name": name})
            target = found[0]
        else:
            if not running:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="timer_none_running")
            target = min(running, key=lambda t: int(t.get("remaining_ms") or 0))["id"]
        await self.extension_action(TIMER, "extend", {"id": target, "add_s": seconds}, "timer_extend_unsupported")

