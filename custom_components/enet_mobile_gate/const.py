"""Constants for eNet Mobile Gate."""

DOMAIN = "enet_mobile_gate"

# Options: channels driven like push buttons (e.g. Gira Funkbus actuators behind
# the radio bus converter). They never report a state, so they are not polled.
CONF_PUSHBUTTON_CHANNELS = "pushbutton_channels"
CONF_RELEASE_DELAY = "release_delay"
DEFAULT_RELEASE_DELAY = 2.0

# Option: create scene entities for the gateway scenes (default: yes).
CONF_IMPORT_SCENES = "import_scenes"


def pushbutton_channels(entry) -> set[int]:
    options = getattr(entry, "options", None) or {}
    return {int(n) for n in options.get(CONF_PUSHBUTTON_CHANNELS, [])}


def release_delay(entry) -> float:
    options = getattr(entry, "options", None) or {}
    return float(options.get(CONF_RELEASE_DELAY, DEFAULT_RELEASE_DELAY))


def import_scenes(entry) -> bool:
    options = getattr(entry, "options", None) or {}
    return bool(options.get(CONF_IMPORT_SCENES, True))
