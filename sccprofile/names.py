# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The names an editor can offer: what an action sends, and what triggers it.

`INPUT_NAMES` holds the keys, buttons and axes an action can *send*. They come
from the Linux kernel's input interface; see `generate_input_codes`. The kernel
defines more names than any one program supports, so a name here is a real name
but the daemon may still not know it.

`CONTROLLER_BUTTONS` and `CONTROLLER_INPUTS` hold the parts of the controller
itself, which a profile binds actions *to*.

Clean-room: the controller's names come from `docs/profile-file.md`,
`docs/action-grammar.md` and the profile corpus, with no reference to the
implementation in `scc_cc`.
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

_BY_CODE = {(n.namespace, n.code): n for n in INPUT_NAMES.values() if n.alias_of is None}


def input_names(prefix: str, aliases: bool = False) -> list[InputName]:
	"""Every input name with one prefix: `KEY`, `BTN`, `ABS` or `REL`.

	Second names for the same thing are left out unless `aliases` is set, so
	that a menu does not list one key twice.
	"""
	return [n for n in INPUT_NAMES.values() if n.name.startswith(prefix + "_") and (aliases or n.alias_of is None)]


def input_name_for_code(namespace: str, code: int) -> InputName | None:
	"""The usual name for a code. Some profiles contain bare numbers, as in `button(30)`."""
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

#: Names that real profiles use in `mode` and no document lists. There may well
#: be others like them.
UNDOCUMENTED_BUTTONS: dict[str, str] = {
	"LGRIPTOUCH": "Left grip, touched",
	"RPADTOUCH": "Right pad, touched",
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
