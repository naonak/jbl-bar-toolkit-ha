# JBL Bar Toolkit for Home Assistant

Control a **JBL Bar 9.1 True Wireless Surround** from Home Assistant through the soundbar's local browser remote from [kisinga/jbl-bar-toolkit](https://github.com/kisinga/jbl-bar-toolkit). No cloud, no extra hardware: Home Assistant talks to the remote on your LAN. Only the Bar 9.1 is supported, like the toolkit's packaged remote: setup checks the model the remote reports (`GET /api/features`, `bar91`) and refuses another bar, whose controls differ. Remotes that predate that endpoint are accepted.

> **Renamed.** This repository was `naonak/jbl-bar-9.1-ha`, following the toolkit's own rename (`kisinga/jbl-bar-9.1` → `kisinga/jbl-bar-toolkit`). Existing installations keep working: the integration's domain (`jbl_bar_91`), devices and entities are unchanged. In HACS, replace the custom repository URL with `https://github.com/naonak/jbl-bar-toolkit-ha`.

Not affiliated with JBL or Harman. Experimental, like the remote it relies on.

## Requirements

- The **browser remote** from [kisinga/jbl-bar-toolkit](https://github.com/kisinga/jbl-bar-toolkit) installed on the bar (the toolkit USB with the web remote, or an owner build) and reachable at `http://<bar-ip>` or `http://<bar-ip>:8080`.
- Home Assistant **2025.1** or newer.
- Home Assistant's IP address inside the remote's trusted network (`allowed_cidr` in the toolkit's `config.txt`, or `tools/build_web.py --allowed-cidr`). Otherwise setup reports that the remote refused Home Assistant.

## Installation

**HACS:** HACS → ⋮ → *Custom repositories* → add this repository's URL with category *Integration*, then install **JBL Bar Toolkit (Bar 9.1)** and restart Home Assistant.

**Manual:** copy `custom_components/jbl_bar_91` into your Home Assistant `config/custom_components/` folder and restart.

Then: *Settings → Devices & services → Add integration → JBL Bar Toolkit (Bar 9.1)*, and enter the bar's IP address (`192.168.1.50`, `192.168.1.50:80` or `192.168.1.50:8080`).

## Entities

| Entity | What it does |
| --- | --- |
| Media player | Power, volume (0–32 shown as 0–100 %), mute, source (TV, HDMI, Bluetooth), play/pause/next/previous/stop when the current source supports them, now playing (title, artist, album, app) |
| Bass level | 1–5 |
| Center level | 1–6 like the web page: 1 = original, up to +12 dB at 6 (the option values stay `0`–`5`, so automations are unchanged). Only when the remote includes the center-level control |
| Bass offset | −3 to +3 dB in 0.5 dB steps on every native bass level, saved on the bar for startup (the toolkit's experimental bass offset); attributes `status`, `error` (for example `WAITING_FOR_FRONT_EQ`: paused while a Front EQ is applied). Only when the remote includes it |
| Atmos height | Low, Mid, High |
| Rear speakers | Low, Mid, High, Muted (rear speakers must be undocked) |
| Front EQ preset | The remote's presets: Original, Less bass, Clear dialogue, Softer treble, Warm, Bright, Vocal focus. Attributes `status`, `error` and, with a remote that keeps the EQ until Reset, `kept` |
| Front EQ status | Sensor, like the web page's badge: `active` (heard now), `waiting` (kept, applied when Standard audio plays; attribute `reason`), `off`, `reset_needed`; attributes `gains_db` and `pending` (a curve saved for later still waits) |
| Cancel saved EQ | Button, available while a curve saved for later waits (`pending`): goes back to the EQ setting from before that save (the EQ kept before, or none; an EQ the bar still plays stays), like the web page's *Cancel saved EQ*. Needs a toolkit remote with `eq_cancel` |
| Front EQ 125 Hz … 8 kHz | −6 to 0 dB per band; each change applies the full curve |
| Night mode | Switch |
| Smart mode | Switch: on = Smart, off = Standard (the bar returns to Smart at power-on). Needs a remote with the advanced controls |
| Audio sync | Lip-sync delay, 0–250 ms in 10 ms steps, TV and HDMI inputs only (one request per change: about 10 s plus one second per 10 ms step). Needs a remote with the advanced controls |
| Bluetooth pairing | Button |
| Command running | Binary sensor: on while a command runs, sent from Home Assistant (`source: home_assistant`) or elsewhere (`source: remote`: the web page, another client, a calibration); `action` names it |
| Calibrate surround | Button: starts the next step of the wireless surround calibration (both rear speakers undocked; step 1 near your listening position, step 2 at their final places; about 35 s each). Needs a remote with the setup controls |
| Pair subwoofer | Button: opens subwoofer pairing on the bar for up to three minutes; then hold the button on the back of the subwoofer until it flashes white quickly. Needs a remote with the setup controls |
| Audio format | Sensor: what the bar last showed for the incoming stream, e.g. `DOLBY SURROUND DD+` (while on). Needs a remote with the setup controls |
| Calibration, Subwoofer | Diagnostic sensors: calibration progress (Idle, Measuring, Step 1 done…) and subwoofer pairing/connection messages |
| Mode after standby | Diagnostic sensor: Standard or Smart, the mode the bar returns to after the next wake. Only when the remote restores the mode chosen before standby (`smart_mode_memory`) |
| Standard mode | Button, only with older remotes (replaced by the Smart mode switch) |
| Sound mode, Bluetooth device, Bluetooth audio | Sensors |
| Rear speakers docked, Bluetooth connected | Binary sensors |
| Rear left battery, Rear right battery | Battery level of each rear speaker (%), as last reported: it may lag while the speakers are off. For low-battery automations |
| Timer events, Message events | Event entities for automations: `started`, `ringing`, `finished` (it rang) and `cancelled` (stopped before ringing) for timers; `shown` and `ended` for messages. Data: `id` and `name` (timers), `id`, `text`, `named` (messages). Nothing fires for what is already there at start |
| Clock shows | Select `select.jbl_display_clock_when`: *In standby* (only while the bar is in standby) or *Always* (also with the bar on, in place of its idle screen). With a toolkit remote that reports it |
| Clock | Switch `switch.jbl_display_clock`: the time on the front display (`18 54`), in standby or always (*Clock shows*), below every message, timer and screen of the bar's own; turning it on sends Home Assistant's time zone. Only with a toolkit remote that has the clock (`bar91.display-clock`). The messages package can run it on a schedule: *Clock on a schedule*, *Clock from*, *Clock until* (every day; over midnight works; the same time twice = all day). It acts at those times only, never when Home Assistant starts. Turning the clock off by hand (dashboard, the bar's page) also turns the schedule off, so that it does not come back at the next time |
| Recent timer 1–4, Recent message 1–4 | Buttons `button.jbl_recent_timer_N` / `button.jbl_recent_message_N`: the last timers and messages seen on the bar, wherever they came from (the page, Home Assistant, an automation), as they started (full length, whole count or duration), most recent first, without repeats; one still running is left out until it is over (it has its line); pressing one starts it again; the `jbl_bar_91.forget_recent` service (target: one of these buttons) takes it off the list until it runs again. A timer or message started with `keep_in_recent: false` (`timer_start`, `display_message`) never gets on it: for an automation's *fridge open* you would never start again by hand. Kept across restarts; what already runs when Home Assistant starts is not counted. The cards list them under *Recent* |
| Timer line 1–8, Message line 1–8 | Buttons `button.jbl_timer_line_N` / `button.jbl_message_line_N`: line N is the Nth timer (first to end first, a ringing one on top) or message, named after it (`Pizza – ends at 18:54`, `CALL GRANDMA – until cleared`); pressing it cancels that timer or clears that message. A timer line also has the timer's `name`, `ringing`, `ends_at` and `duration_s` (start to end, added time included), for a live countdown or a progress bar. Unavailable when empty, so a dashboard hides it. Like the recent ones, they stay out of the entity registry, so that dashboards show their live name (a registered entity is named from the registry, after its device): they are not on the device page and cannot be renamed |
| CPU, Memory used, Temperature, Wi-Fi signal, Uptime | Diagnostics (the last two disabled by default) |
| Ethernet, Ethernet link speed | Diagnostics, when the toolkit remote reports the ETHERNET port: connectivity (attributes `ip`, `speed_mbps`, `duplex` while a cable is connected) and the negotiated speed in Mbit/s. With a cable the bar turns Wi-Fi off |

## Messages on the display

Two services show your own text on the bar's front display, on or in standby, without waking it. Both target the bar's media player. They need a toolkit remote with display messages (`bar91.display-message`, November 2026); an older remote is reported clearly.

- `jbl_bar_91.display_message`:
  - `message`: up to 31 characters once converted. The display shows capital letters without accents, so `Frigo fermé` shows as `FRIGO FERME`.
  - How long, one of:
    - `repeat`: 1–99 passes (default: one pass);
    - `duration`: up to 24 h; the last pass is shown to its end;
    - `forever`: until the message is cancelled or replaced.
  - `id`: a message with the same id replaces it. Messages with different ids take turns, pass by pass, each with its own repeat, duration or forever: `Hello` ×3 and `Goodbye` ×2 show Hello, Goodbye, Hello, Goodbye, Hello.
- `jbl_bar_91.display_cancel` stops the message with `id`, or every message (timers are not affected). A message sent without an `id`, by `display_message` or the notify entity, has the id `default`: there is one at a time, and `id: default` clears it.
- `clear_on_key: true` on `display_message` lets whoever reads the message clear it with any key on the JBL remote (toolkit remotes with the Messages panel). With `forever: true`, the message stays until it is seen.
- `when_on: true` on `display_message` keeps the message while the bar is in standby and shows it when someone turns the bar on (at once if it is on), so that someone using the bar sees it; its duration counts from then. Its line says *when the bar is on* meanwhile, and the messages package has a *Wait until the bar is on* switch. Toolkit remotes that offer it (they list `when_on` among the message options); others refuse it with a message.
- The button **Clear all messages** clears them all; the **Message line** buttons clear one each.
- **Dashboard template.** [`dashboards/messages-card.yaml`](dashboards/messages-card.yaml) lists the messages on the bar, one line each (the **Message line** buttons: pressing one clears that message), leaves one (text, how long, clear with a key) and clears them all. It needs [`dashboards/messages-package.yaml`](dashboards/messages-package.yaml): see [Dashboard templates](#dashboard-templates).
- With a toolkit remote that lists them (the Messages panel), the **Messages** sensor gives how many messages are on the display or waiting, and the `messages` attribute each one: `id`, `name` (empty for the unnamed one), `text` as shown, `mode` (`passes`, `duration` or `forever`), `passes_left`, `ends_at` and `showing`.

The bar's own messages (volume, `HELLO` at wake-up…) come first: yours waits, then shows the interrupted pass again. A 1.5 s blank separates passes. Example, the fridge door:

```yaml
- alias: Fridge open
  triggers:
    - trigger: state
      entity_id: binary_sensor.fridge_door
      to: "on"
      for: "00:02:00"
  actions:
    - action: jbl_bar_91.display_message
      target:
        entity_id: media_player.jbl_bar_9_1
      data: {message: "Frigo ouvert", id: fridge, forever: true}
- alias: Fridge closed
  triggers:
    - trigger: state
      entity_id: binary_sensor.fridge_door
      to: "off"
  actions:
    - action: jbl_bar_91.display_message
      target:
        entity_id: media_player.jbl_bar_9_1
      data: {message: "Frigo fermé", id: fridge}
```

The second message replaces the first, so the endless one stops.

**As a notification target.** The bar also has a notify entity, *Display* (`notify.jbl_bar_9_1_display`, `notify.jbl_bar_9_1_ecran` with Home Assistant in French). `notify.send_message` shows the message in two passes. When a title is given, it goes in front of the message if both fit in 31 characters. The entity can be part of a notify group, next to your phone. For repeats, a duration or replacement by id, use `jbl_bar_91.display_message`.

```yaml
action: notify.send_message
target:
  entity_id: notify.jbl_bar_9_1_display
data:
  message: "Colis livré"
```

Details: [toolkit docs](https://github.com/kisinga/jbl-bar-toolkit/blob/main/docs/DISPLAY_MESSAGES.md).

## Timers

With a toolkit remote that has timers (`bar91.timer`, November 2026), the bar can be a kitchen timer, driven from Home Assistant.

- `jbl_bar_91.timer_start` starts a timer. It takes `duration` (1 s to 12 h, required) and, optionally:
  - `name` (e.g. `Pizza`);
  - `show_time_left`: on the bar, second by second when it is the only timer, `PIZZA 4'34` once a minute when several run;
  - `sound`: `off`, `unless_tv` (not while the bar plays TV, optical or HDMI) or `always`;
  - `sound_volume` (at least, 1–30, default 10);
  - `ring_for` (default 30 s).

  When the time is up, `TIME'S UP PIZZA` scrolls on the display, on or in standby, until any key on the JBL remote is pressed (10 minutes at most). With a sound, the bar plays a chime through its Chromecast for `ring_for`, then returns to its volume, source or standby.
- `jbl_bar_91.timer_cancel` stops a timer by `name`, by `id`, or `all: true`.
- `jbl_bar_91.timer_extend` adds time to a running timer, 1 minute by default (`duration`, up to 1 hour): by `name` or `id`, otherwise the next one to end. A ringing timer is not extended. It needs a toolkit remote with `bar91.timer.extend`.
- Entities:
  - **Timers**: the number of timers, with each one in the `timers` attribute (`id`, `name`, `ends_at`, `ringing`, `countdown`, `sound`, and `duration_s` from start to end, time added included);
  - **Next timer**: a timestamp, so dashboards show it as a countdown;
  - **Timer ringing**: on while one rings; handy to tell a phone too.
  - **Timer events**: `started`, `ringing`, `finished`, `cancelled`, with the timer's `name`. For example, tell a phone when a timer rings:

```yaml
triggers:
  - trigger: state
    entity_id: event.jbl_bar_9_1_timer_events
conditions:
  - condition: state
    entity_id: event.jbl_bar_9_1_timer_events
    attribute: event_type
    state: ringing
actions:
  - action: notify.mobile_app_my_phone
    data:
      message: "{{ state_attr('event.jbl_bar_9_1_timer_events', 'name') or 'Timer' }} is ringing"
```

**Dashboard template.** [`dashboards/timers-card.yaml`](dashboards/timers-card.yaml) is a card with:
- the running timers, one line each with its end time, or *ringing*: the **Timer line** buttons, pressing one cancels that timer at once (Home Assistant names the action *Press*);
- 1/5/10/15-minute buttons;
- a custom timer (name, minutes, sound, time left);
- *+1 min* for the next timer, and *Stop all timers*, with a confirmation.

It needs [`dashboards/timers-package.yaml`](dashboards/timers-package.yaml): see [Dashboard templates](#dashboard-templates). The lines come from the integration (0.11.0); the card lists eight, and says how many more run beyond them.

## Announcements

With a toolkit remote that plays announcements (`bar91.announce`, December 2026), the bar's media player plays a sound once, such as a voice assistant's spoken answer, without the cuts of a Cast from elsewhere. Played through the bar's Cast entity, an answer that woke the bar was cut twice: the bar wakes in Smart Mode, so the remote switched it to Standard (holding Mute), then applied the kept Front EQ again (about 2 s muted). Here the remote plays the sound itself:

- from standby the bar wakes without switching to Standard or applying the Front EQ (the device details read *Woken by an announcement*), and plays it in Smart Mode;
- the volume is raised to a minimum first (never lowered; the bar is unmuted), and the sound starts once the bar is on;
- after a delay of your choice (0 for at once), volume, then standby or the previous source, go back as they were. A sound within the delay plays at once, and the bar goes back once: an assistant that asks a question gets the answer without a new wake. If you pick a source meanwhile, the bar stays on it, then switches to Standard as after any wake.

How to play one:
- `tts.speak` with `media_player_entity_id: media_player.jbl_bar_9_1`;
- `media_player.play_media` on `media_player.jbl_bar_9_1`, with or without `announce` (every sound is played this way: announcements, not music; use the Cast entity for music). `extra` takes `volume`, `restore`, `restore_after`, `skip_on_tv`, `title` for this call;
- `jbl_bar_91.announce`: `media_id` (an address the bar can reach, or `media-source://…`), and optionally `volume` (0–30, 0 leaves it), `restore`, `restore_after` (seconds), `skip_on_tv`, `title`, and `wait` to end the action once the sound has played.

The defaults are in the integration's options (**Configure**): *Volume at least* (10), *Put the bar back afterwards* (on), *Delay before putting it back* (10 s), *Not while the bar plays TV or HDMI* (off).

While the sound plays, the media player reads `playing`, with the address that was asked for as `media_content_id`; the integration follows the bar's event stream meanwhile, even from standby. A voice satellite without a speaker that waits for its answer to end on the speaker (to listen again after a question) works unchanged with this entity as its target. For example, an ESPHome voice assistant:

```yaml
voice_assistant:
  on_tts_end:
    - homeassistant.action:
        action: media_player.play_media
        data:
          entity_id: media_player.jbl_bar_9_1
          media_content_type: music
          media_content_id: !lambda return x;
```

Limits: launching the bar's Cast receiver ends music cast to the bar from a phone, without resuming it; a sound plays 10 minutes at most.

## Ready

With a toolkit remote that reports its readiness (`ready`, December 2026), the binary sensor **Ready** says when the bar is on and settled: the remote has nothing left to do that would cut or change the sound. After a wake that takes a while: the sound mode settles, the remote may switch to Standard (holding Mute), apply the kept Front EQ again (about 2 s muted), write the center level 4 s and 15 s after the wake, and set the bass offset.

- Attributes:
  - `pending`: what still runs or is due, among `power`, `mode`, `wake`, `control`, `announcement`, `timer_sound`, `eq`, `center`, `bass`, `settling` (nothing pending for less than 3 s);
  - `after_play`: what still happens once audio plays (`eq`: the kept Front EQ waits for Standard audio, then is applied about 6 s later, about 2 s muted; `bass`);
  - `since`: since when the bar has been settled.
- **Bar events** fires `ready` each time the bar becomes ready (with `after_play`), for example after a wake.
- A command sent by Home Assistant and not answered yet also holds it off.

The firmware itself gives no such signal, and nothing known tells when the wireless rears and subwoofer have joined: Ready covers what the remote sees and does. For a voice assistant's answers, use [announcements](#announcements) rather than waiting for Ready: they do not wait for the wake, and are not cut.

```yaml
actions:
  - action: media_player.turn_on
    target:
      entity_id: media_player.jbl_bar_9_1
  - wait_template: "{{ is_state('binary_sensor.jbl_bar_9_1_ready', 'on') }}"
    timeout: "00:00:40"
```

## Dashboard templates

Two ready-made cards, each with a *package*: a YAML file that adds the helpers (text fields, lists, switches) and scripts its card uses.

| Card | Package | Adds |
| --- | --- | --- |
| [`timers-card.yaml`](dashboards/timers-card.yaml) | [`timers-package.yaml`](dashboards/timers-package.yaml) | quick and custom timers, cancel one, +1 min, stop all |
| [`messages-card.yaml`](dashboards/messages-card.yaml) | [`messages-package.yaml`](dashboards/messages-package.yaml) | the messages on the bar, clear one, leave one, clear all |

Neither names an entity of the bar: they find it with `integration_entities('jbl_bar_91')`, so they work whatever Home Assistant's language and the bar's entity ids. With several bars, they use the first one.

**1. Turn on packages, once.** In `configuration.yaml`, add (or complete) the `homeassistant:` section:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Then create the folder `packages` next to `configuration.yaml` (`/config/packages`), with the File editor, Studio Code Server or Samba add-on.

**2. Add the packages.** Copy each package you want into that folder, under a name of your own, one file per package:

```
/config/
├── configuration.yaml
└── packages/
    ├── jbl_timers.yaml      ← contents of timers-package.yaml
    └── jbl_messages.yaml    ← contents of messages-package.yaml
```

Do not paste both into one file, and do not replace one with the other: each file is its own package.

**3. Restart Home Assistant** (Settings › System › ⋮ › Restart). Before that, Developer tools › YAML › *Check configuration* should report no error. Afterwards, Settings › Devices & services › Helpers lists the new helpers (`jbl_timer_…`, `jbl_message_…`).

**4. Add the cards.** On a dashboard: Edit › Add card › *Manual*, then paste the contents of the card file. To show both in one card, put the `cards` of both under a single `vertical-stack`.

If a card shows *Entity not found*, or *The timers package is missing*, its package is not loaded: check the file is in `/config/packages`, the configuration check, then restart again. If it shows *No Timers entity* or *No Messages entity*, the integration or the toolkit remote on the bar is older than the feature. When the bar's remote is updated while Home Assistant runs, the integration reloads by itself to add the new entities. Updating from the templates of 0.10.x? Their packages made the lines themselves; from 0.11.0 the integration does. Replace both packages and the cards with the new ones, restart, then delete the old `sensor.jbl_timer_line_N`, `sensor.jbl_message_line_N` (and `sensor.jbl_timer_N`, `sensor.jbl_message_N`) left in Settings › Entities. If the new buttons are named `…_line_1_2`, an old package was still loaded: replace it, restart, and rename them.

## Restart

The **Restart** button (in the device's configuration) restarts the soundbar, for when it stops responding. The sound stops; the bar is back in about a minute, and the integration reconnects by itself. It needs a toolkit remote with `bar91.system.reboot`. Home Assistant does not ask before pressing a button, so on a dashboard add a confirmation:

```yaml
type: button
entity: button.jbl_bar_9_1_restart
name: Restart the soundbar
tap_action:
  action: perform-action
  perform_action: button.press
  target:
    entity_id: button.jbl_bar_9_1_restart
  confirmation:
    text: Restart the soundbar? The sound stops for about a minute.
```

## How it behaves

- **Live updates.** While the bar is on, the integration listens to the remote's event stream, so changes from the physical remote or the web page appear immediately. The stream makes the remote sample the bar every second, so it is closed in standby; a light state request every 15 s then detects the wake. An announcement opens the stream at once, from standby too, until it is over.
- **Same rules as the web page.** One control at a time. Levels that the bar can only cycle (bass, center, Atmos, rear, volume) are stepped one press at a time with read-back before the next. Switches and mute only send a toggle when the read-back state differs.
- **One command after the other.** A command waits (up to 90 s) while another control runs on the bar, whoever sent it, and is sent once the bar is free; "Another control is running" is refused by the remote before it acts, so that one refusal is followed by a new attempt. In scripts each step already waits for the bar's confirmation; to wait for commands sent elsewhere, use `wait_template: "{{ is_state('binary_sensor.jbl_bar_9_1_command_running', 'off') }}"`.
- **Refusals are shown, never retried.** If the remote refuses a control (for example a playback command the source does not support, rear levels while the speakers are docked, or another control already running), Home Assistant shows the remote's message. A stale security token after a remote restart is refreshed and the request is sent once more, because the remote rejects such requests before acting.
- **Front EQ** follows the remote: cuts only, front left/right only. With a remote that keeps the EQ until Reset, the preset keeps showing your choice while the bar waits to apply it again after a source change, Smart Mode or a restart (`status: waiting`, bands unavailable meanwhile); select *Original* to reset it. You can also change the preset or bands while the EQ cannot apply (standby, Smart Mode, another input or audio route): the remote saves the new curve and applies it once Standard audio plays; until then **Cancel saved EQ** goes back to the previous setting. Older remotes refuse it then, and reset the EQ when the bar restarts.
- **Bass offset and Front EQ** do not run together: the remote pauses the bass offset while a Front EQ is applied.

## Troubleshooting

- *The remote refused Home Assistant*: rebuild the remote with an `allowed_cidr` that includes Home Assistant's address, and use the bar's IP address rather than `jbl.local`.
- *Cannot reach the browser remote*: check `http://<bar-ip>` (or `:8080`) in a browser on the same network.
- Diagnostics (*Download diagnostics* on the device page) contain the last state with the security token and names removed.

## Development

```sh
pip install pytest-homeassistant-custom-component
pytest -q
```

Tests run Home Assistant against a fake remote that enforces the real API rules (JSON content type, CSRF token, `409` refusals, event stream).

## Français

Intégration Home Assistant pour la **JBL Bar 9.1**, via la télécommande web locale de [kisinga/jbl-bar-toolkit](https://github.com/kisinga/jbl-bar-toolkit) (dépôt anciennement `naonak/jbl-bar-9.1-ha` : mettez à jour l'URL du dépôt personnalisé dans HACS, les entités ne changent pas). Installez d'abord cette télécommande sur la barre, avec un `allowed_cidr` qui inclut l'adresse de Home Assistant. Ajoutez ensuite ce dépôt dans HACS (*Dépôts personnalisés*, catégorie *Intégration*), installez-le, redémarrez, puis ajoutez l'intégration en saisissant l'IP de la barre. Seule la Bar 9.1 est prise en charge : l'intégration vérifie le modèle annoncé par la télécommande et refuse une autre barre. L'interface est traduite en français.

**Messages sur l'écran.** Les services `jbl_bar_91.display_message` et `jbl_bar_91.display_cancel` affichent un texte sur l'écran de la barre, allumée ou en veille, sans la réveiller. Le message accepte 31 caractères ; il est converti en majuscules sans accent. On peut le répéter (`repeat`), l'afficher pendant une durée (`duration`) ou jusqu'à annulation (`forever`). Un message avec le même `id` remplace le précédent : « Frigo fermé » remplace ainsi « Frigo ouvert ». Des messages d'`id` différents s'affichent à tour de rôle, passage par passage, chacun avec ses propres répétitions, sa durée ou son « jusqu'à annulation ». Un message sans `id` (y compris ceux de l'entité de notification) a l'identifiant `default` : `display_cancel` avec `id: default` l'efface, et sans `id` tous les messages (pas les minuteurs). Avec `clear_on_key: true`, n'importe quelle touche de la télécommande JBL efface le message, signe qu'il a été vu. Avec `when_on: true`, le message attend tant que la barre est en veille et s'affiche quand quelqu'un l'allume (tout de suite si elle l'est), pour qu'une personne qui utilise la barre le voie ; sa durée compte à partir de là. Sa ligne indique « à l'allumage » en attendant, et le package des messages a un interrupteur *Attendre que la barre soit allumée*. Il faut une télécommande de la toolkit qui le propose. Le bouton **Effacer tous les messages** les efface tous, chaque bouton **Ligne de message** un seul, et le capteur **Messages** liste ceux en cours, avec une télécommande récente.

**Minuteurs.** `jbl_bar_91.timer_start` lance un minuteur sur la barre (durée, nom, temps restant affiché, son à la fin, volume minimum, durée de sonnerie). `jbl_bar_91.timer_cancel` l'arrête par nom, par identifiant ou tous. `jbl_bar_91.timer_extend` ajoute du temps à un minuteur en cours (1 minute par défaut), par nom ou identifiant, sinon au prochain à se terminer. À la fin, `TIME'S UP` et le nom défilent jusqu'à l'appui sur une touche de la télécommande JBL. Les entités *Minuteurs*, *Prochain minuteur* (compte à rebours) et *Minuteur qui sonne* servent au suivi. Un modèle de tableau de bord est fourni dans `dashboards/` : il trouve lui-même les entités de la barre, quelle que soit la langue. Chaque minuteur en cours y a sa ligne avec un bouton **Appuyer** qui l'annule, et chaque message de la carte des messages un bouton **Appuyer** qui l'efface, sans confirmation : ce sont les boutons **Ligne de minuteur** et **Ligne de message** de l'intégration (`button.jbl_timer_line_N`, `button.jbl_message_line_N`, 8 de chaque). Exemple ci-dessus. L'entité de notification *Écran* (`notify.jbl_bar_9_1_ecran`) sert de cible à `notify.send_message` : chaque notification passe deux fois, et le titre est placé devant le message s'il tient dans les 31 caractères. Elle peut entrer dans un groupe de notifications, avec votre téléphone par exemple.

**Modèles de tableau de bord.** Chaque carte (`dashboards/timers-card.yaml`, `dashboards/messages-card.yaml`) a besoin de son *package* (`timers-package.yaml`, `messages-package.yaml`) :
1. dans `configuration.yaml`, ajoutez une seule fois `packages: !include_dir_named packages` sous `homeassistant:`, puis créez le dossier `/config/packages` ;
2. copiez chaque package dans ce dossier, un fichier par package (par exemple `jbl_timers.yaml` et `jbl_messages.yaml`), sans les fusionner ni les remplacer l'un par l'autre ;
3. vérifiez la configuration (Outils de développement › YAML), puis redémarrez Home Assistant ;
4. dans un tableau de bord, Modifier › Ajouter une carte › Manuel, et collez la carte.

Quand la télécommande de la barre est mise à jour pendant que Home Assistant tourne (minuteurs, messages…), l'intégration se recharge d'elle-même pour ajouter les nouvelles entités.

**Événements et batteries.** Les entités *Événements des minuteurs* (`started` lancé, `ringing` sonne, `finished` terminé après avoir sonné, `cancelled` annulé avant) et *Événements des messages* (`shown` affiché, `ended` terminé) servent de déclencheurs d'automatisation, par exemple une notification sur le téléphone quand la pizza sonne. *Batterie arrière gauche* et *droite* donnent la charge des enceintes arrière (dernière valeur connue).

**Récents.** Les boutons *Minuteur récent* et *Message récent* (4 de chaque) relancent les derniers minuteurs et messages vus sur la barre, d'où qu'ils viennent (page, Home Assistant, automatisation), tels qu'ils ont commencé, une fois terminés (un minuteur ou un message en cours a déjà sa ligne). Le service `jbl_bar_91.forget_recent` (cible : un de ces boutons) en retire un de la liste, jusqu'à ce qu'il soit relancé. Un minuteur ou un message lancé avec `keep_in_recent: false` (`timer_start`, `display_message`) n'y entre jamais : c'est fait pour le « frigo ouvert » d'une automatisation, qu'on ne relancera jamais à la main. Ils sont gardés après un redémarrage, et les cartes les montrent sous *Récents*.

**Horloge.** L'interrupteur *Horloge* (`switch.jbl_display_clock`) affiche l'heure sur l'écran de la barre (`18 54` : l'écran n'a pas de deux-points, et une espace évite qu'un segment reste allumé toute la nuit). Elle passe après tout le reste : messages, minuteurs et écrans de la barre. En l'allumant, Home Assistant envoie son fuseau horaire. Il faut une télécommande de la barre qui gère l'horloge. Le choix *Horloge affichée* (`select.jbl_display_clock_when`) dit où : *En veille*, ou *Toujours* (aussi barre allumée, à la place de l'écran de repos). Le package des messages ajoute une plage horaire : *Horloge programmée*, *Horloge de* et *Horloge jusqu'à* (tous les jours ; le passage de minuit marche ; la même heure aux deux = toute la journée). Elle n'agit qu'à ces heures-là, jamais au démarrage de Home Assistant. Éteindre l'horloge à la main (tableau de bord, page de la barre) désactive aussi la plage, pour qu'elle ne la rallume pas à la prochaine heure.

« Entité non trouvée » sur une carte veut dire que son package n'est pas chargé. Des versions françaises de ces fichiers, avec des libellés français, se font en traduisant les `name:` et textes ; les identifiants ne changent pas.

**EQ et Ethernet.** Un EQ choisi alors qu'il ne peut pas s'appliquer (veille, mode Smart, autre source) est enregistré pour plus tard ; tant qu'il attend, le bouton **Annuler l'EQ enregistré** revient au réglage d'avant, comme *Cancel saved EQ* sur la page web (attribut `pending` du capteur *État de l'EQ avant*). Avec une télécommande qui signale le port ETHERNET, le capteur binaire *Ethernet* (adresse, vitesse, duplex en attributs) et *Vitesse du lien Ethernet* apparaissent dans les diagnostics ; avec un câble, la barre coupe son Wi-Fi.

**Annonces.** Avec une télécommande qui joue les annonces (`bar91.announce`, décembre 2026), le lecteur `media_player.jbl_bar_9_1` joue un son une fois, comme la réponse parlée d'un assistant vocal, sans coupure. Lue par l'entité Chromecast de la barre, une réponse qui réveillait la barre était coupée deux fois : le passage en Standard après le réveil, puis l'EQ avant réappliqué en muet. Ici, la télécommande de la barre joue le son elle-même : depuis la veille, la barre se réveille sans passer en Standard ni réappliquer l'EQ (elle joue le son en Smart) ; le volume est monté à un minimum d'abord (jamais baissé, sourdine retirée), puis le son part une fois la barre allumée ; après un délai au choix (0 pour tout de suite), le volume puis la veille ou la source d'avant reviennent. Un son pendant ce délai est joué tout de suite et la barre n'est remise qu'une fois : un assistant qui pose une question reçoit la réponse sans nouveau réveil. Pour en jouer un : `tts.speak` avec ce lecteur, `media_player.play_media` (avec ou sans `announce` ; `extra` accepte `volume`, `restore`, `restore_after`, `skip_on_tv`, `title`), ou `jbl_bar_91.announce` (avec `wait` pour attendre la fin). Les valeurs par défaut sont dans les options de l'intégration (**Configurer**) : *Volume au moins* (10), *Remettre la barre comme avant ensuite* (oui), *Délai avant de la remettre* (10 s), *Pas pendant la TV ou le HDMI* (non). Pendant la lecture, le lecteur est `playing` avec l'adresse demandée dans `media_content_id` : un assistant ESPHome sans haut-parleur qui suit la fin de sa réponse pour réécouter marche sans changement, en visant ce lecteur au lieu de l'entité Chromecast. Limites : le lancement du récepteur Cast arrête une musique castée depuis un téléphone, sans la reprendre ; un son dure 10 minutes au plus.

**Prête.** Avec une télécommande qui indique si elle est prête (`ready`, décembre 2026), le capteur binaire **Prête** dit quand la barre est allumée et stable : la télécommande n'a plus rien à faire qui couperait ou changerait le son. Après un réveil, cela prend un moment : le mode sonore se stabilise, la télécommande peut repasser en Standard (en maintenant Mute), réappliquer l'EQ avant gardé (environ 2 s muet), écrire le niveau du centre 4 s et 15 s après le réveil et régler le décalage des basses. Attributs : `pending`, ce qui tourne encore ou va venir (`power`, `mode`, `wake`, `control`, `announcement`, `timer_sound`, `eq`, `center`, `bass`, `settling` : rien en attente depuis moins de 3 s) ; `after_play`, ce qui se passera une fois l'audio lancé (`eq` : l'EQ gardé attend l'audio Standard, puis s'applique environ 6 s après, environ 2 s muet ; `bass`) ; `since`, depuis quand la barre est stable. L'entité **Événements de la barre** déclenche `ready` à chaque fois que la barre devient prête, par exemple après un réveil. Une commande envoyée par Home Assistant et pas encore confirmée la met aussi à non. Le firmware ne donne pas ce signal, et rien de connu ne dit quand les enceintes arrière et le caisson sont reliés : *Prête* couvre ce que la télécommande voit et fait. Pour les réponses d'un assistant vocal, préférez les annonces : elles n'attendent pas le réveil et ne sont pas coupées.

**Redémarrer.** Le bouton **Redémarrer** (dans la configuration de l'appareil, `button.jbl_bar_9_1_redemarrer` en français) redémarre la barre quand elle ne répond plus ; le son s'arrête environ une minute. Home Assistant ne demande pas de confirmation pour un bouton : sur un tableau de bord, ajoutez `confirmation` comme dans l'exemple ci-dessus.

## License

MIT
