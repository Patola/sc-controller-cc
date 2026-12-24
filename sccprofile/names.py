# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The names an editor can offer: what an action sends, and what triggers it.

`INPUT_NAMES` holds the keys, buttons and axes an action can *send*. They come
from the Linux kernel's input interface; see `generate_input_codes`. All of them
are valid in a profile, but most are of no use to anyone: `OFFERED_INPUTS` is
the part worth putting in a menu.

`CONTROLLER_BUTTONS` and `CONTROLLER_INPUTS` hold the parts of the controller
itself, which a profile binds actions *to*.

Clean-room: the controller's names come from `docs/profile-file.md`,
`docs/action-grammar.md`, the profile corpus and the project's maintainer, who
also chose the names to offer. No reference was made to the implementation in
`scc_cc`.
"""

from dataclasses import dataclass

from ._input_codes import ALIASES, AXES, KEYS, RELS


@dataclass(frozen=True)
class InputName:
	"""A key, button or axis that an action can send."""

	name: str
	code: int
	#: What profiles write before the name: `Keys`, `Axes` or `Rels`.
	namespace: str
	#: The usual name for the same code, if this is another name for it.
	alias_of: str | None = None

	@property
	def text(self) -> str:
		"""The name as profiles write it, such as `Keys.KEY_A`."""
		return f"{self.namespace}.{self.name}"


#: Every key, button and axis, by its name without the namespace.
INPUT_NAMES: dict[str, InputName] = {
	name: InputName(name, code, namespace, ALIASES.get(name))
	for namespace, table in (("Keys", KEYS), ("Axes", AXES), ("Rels", RELS))
	for name, code in table.items()
}


def _offer(prefix: str, names: str) -> tuple[InputName, ...]:
	return tuple(INPUT_NAMES[f"{prefix}_{name}"] for name in names.split())


#: The names an editor should offer, by group, in display order. Any other name
#: in `INPUT_NAMES` is still valid in a profile and must be left alone.
#:
#: The gamepad groups do nothing while the "Emulate a Gamepad" setting is off.
OFFERED_INPUTS: dict[str, tuple[InputName, ...]] = {
	"Keyboard": _offer(
		"KEY",
		"A B C D E F G H I J K L M N O P Q R S T U V W X Y Z "
		"0 1 2 3 4 5 6 7 8 9 "
		"F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 "
		"ESC GRAVE MINUS EQUAL BACKSPACE TAB LEFTBRACE RIGHTBRACE ENTER CAPSLOCK "
		"SEMICOLON APOSTROPHE BACKSLASH 102ND COMMA DOT SLASH SPACE COMPOSE "
		"LEFTSHIFT RIGHTSHIFT LEFTCTRL RIGHTCTRL LEFTALT RIGHTALT LEFTMETA RIGHTMETA "
		"SYSRQ SCROLLLOCK PAUSE INSERT DELETE HOME END PAGEUP PAGEDOWN UP DOWN LEFT RIGHT "
		"NUMLOCK KP0 KP1 KP2 KP3 KP4 KP5 KP6 KP7 KP8 KP9 "
		"KPSLASH KPASTERISK KPMINUS KPPLUS KPENTER KPDOT "
		"CONFIG PLAYPAUSE MUTE VOLUMEDOWN VOLUMEUP HOMEPAGE PREVIOUSSONG NEXTSONG BACK FORWARD",
	),
	"Mouse buttons": _offer("BTN", "LEFT RIGHT MIDDLE SIDE EXTRA"),
	"Gamepad buttons": _offer("BTN", "A B X Y TL TR SELECT START MODE THUMBL THUMBR"),
	"Gamepad axes": _offer("ABS", "X Y RX RY Z RZ HAT0X HAT0Y"),
	"Mouse axes": _offer("REL", "X Y WHEEL HWHEEL"),
}

# Later entries win, so a name on offer comes before the kernel's usual one.
_BY_CODE = {(n.namespace, n.code): n for n in INPUT_NAMES.values() if n.alias_of is None}
_BY_CODE |= {(n.namespace, n.code): n for group in OFFERED_INPUTS.values() for n in group}


def input_name_for_code(namespace: str, code: int) -> InputName | None:
	"""The name for a code: the one on offer if there is one, else the usual one.

	Some profiles contain bare numbers, as in `button(30)`. This also finds the
	menu entry for a name that is not on offer but means the same thing:
	`BTN_SOUTH` has the code of `BTN_A`.
	"""
	return _BY_CODE.get((namespace, code))


#: The controller's buttons, as used for the keys of `buttons` and in `mode`.
CONTROLLER_BUTTONS: dict[str, str] = {
	"A": "A button",
	"B": "B button",
	"X": "X button",
	"Y": "Y button",
	"C": "Steam button",
	"BACK": "Back button",
	"START": "Start button",
	"LB": "Left bumper",
	"RB": "Right bumper",
	"LGRIP": "Left grip",
	"RGRIP": "Right grip",
	"LPAD": "Left pad, pushed in",
	"RPAD": "Right pad, pushed in",
	"STICKPRESS": "Stick, pushed in",
	"LGRIP2": "Second left grip",
	"RGRIP2": "Second right grip",
	"CPADPRESS": "Centre pad, pushed in",
	"RSTICKPRESS": "Right stick, pushed in",
	"DOTS": "Three-dot button",
}

#: The triggers' names inside an action, as in `mode(RT >= 0.7, ...)`.
TRIGGERS: dict[str, str] = {
	"LT": "Left trigger",
	"RT": "Right trigger",
}

#: The controller's touch sensors, as used in `mode`. No controller has all.
TOUCH_SENSORS: dict[str, str] = {
	"LPADTOUCH": "Left pad, touched",
	"RPADTOUCH": "Right pad, touched",
	"CPADTOUCH": "Centre pad, touched",
	"LSTICKTOUCH": "Left stick, touched",
	"RSTICKTOUCH": "Right stick, touched",
	"LGRIPTOUCH": "Left grip, touched",
	"RGRIPTOUCH": "Right grip, touched",
}

#: The controller's moving parts, as used for the root keys of a profile.
CONTROLLER_INPUTS: dict[str, str] = {
	"pad_left": "Left pad",
	"pad_right": "Right pad",
	"stick": "Stick",
	"trigger_left": "Left trigger",
	"trigger_right": "Right trigger",
	"gyro": "Gyroscope",
	"cpad": "Centre pad",
	"dpad": "Directional pad",
	"rstick": "Right stick",
}
