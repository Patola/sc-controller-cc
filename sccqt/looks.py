# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""How to show a controller: its picture, its images and its inputs. Needs no Qt.

Clean-room: written from `docs/controller-description-files.md` and
`docs/controller-pictures.md`, with no reference to the implementation in
`scc_cc`.
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sccprofile import CONTROLLER_BUTTONS, CONTROLLER_INPUTS, TOUCH_SENSORS

#: What the positions in `gui.buttons` stand for.
POSITIONS = (
	"A", "B", "X", "Y", "BACK", "C", "START", "LB", "RB", "LT", "RT", "STICK", "LPAD", "RPAD", "RGRIP", "LGRIP", "DOTS",
)  # fmt: skip
#: The buttons whose images are put on the picture.
ON_PICTURE = ("A", "B", "X", "Y", "BACK", "C", "START", "DOTS")
DEFAULT_IMAGES = ("A", "B", "X", "Y", "BACK", "C", "START", "LB", "RB", "LT", "RT", "STICK", "LPAD", "RPAD")
DEFAULT_BUTTONS = (
	"A", "B", "X", "Y", "BACK", "C", "START", "LB", "RB", "LT", "RT", "STICKPRESS", "LPAD", "RPAD", "LGRIP", "RGRIP",
)  # fmt: skip
DEFAULT_AXES = ("stick_x", "lpad_x", "rpad_x", "ltrig", "rtrig")
OTHER_NAMES = {"LPADPRESS": "LPAD", "RPADPRESS": "RPAD", "LSTICKPRESS": "STICKPRESS"}
#: Listed wherever they exist, so a controller that does not list one lacks it.
ALWAYS_LISTED = frozenset({"LGRIP2", "RGRIP2", "LGRIPTOUCH", "RGRIPTOUCH", "LSTICKTOUCH", "RSTICKTOUCH"})

#: The input in a profile that each part of a picture belongs to, where the
#: names differ. The same names are used for the images of these inputs.
PARTS = {
	"LT": "trigger_left",
	"RT": "trigger_right",
	"STICK": "stick",
	"RSTICK": "rstick",
	"LPAD": "pad_left",
	"RPAD": "pad_right",
	"CPAD": "cpad",
	"DPAD": "dpad",
}
PART_OF = {key: part for part, key in PARTS.items()} | {"gyro": "GYRO"}
#: What to call each type of controller in `docs/protocol.md`. The same
#: controller has another type when it is connected in another way.
CONTROLLER_NAMES = {
	"sc": "Steam Controller",
	"scbt": "Steam Controller",
	"sc2": "Steam Controller 2",
	"deck": "Steam Deck",
	"ds4": "DualShock 4",
	"ds4bt_hidraw": "DualShock 4",
	"ds4evdev": "DualShock 4",
	"ds5": "DualSense",
	"ds5bt_hidraw": "DualSense",
	"ds5evdev": "DualSense",
	"hid": "Game controller",
	"evdev": "Game controller",
	"rpad": "Network gamepad",
	"fake": "Test controller",
}
#: The first part of the names of its icons, where that is not the type.
ICON_TYPES = {"ds4bt_hidraw": "ds4", "ds5bt_hidraw": "ds5", "ds5evdev": "ds5"}
#: The button for pushing in each stick or pad.
PRESSES = {
	"stick": "STICKPRESS", "rstick": "RSTICKPRESS", "pad_left": "LPAD", "pad_right": "RPAD", "cpad": "CPADPRESS",
}  # fmt: skip

#: Flags of `Controller:` in `docs/protocol.md`.
HAS_RSTICK, HAS_CPAD, NO_GRIPS, HAS_RPAD = 1, 8, 32, 128

#: What the paddles are called on the controllers that print a name on them.
PADDLES = {
	"sc2": {"LGRIP": "L4", "RGRIP": "R4", "LGRIP2": "L5", "RGRIP2": "R5"},
	"deck": {"LGRIP": "L5", "RGRIP": "R5", "LGRIP2": "L4", "RGRIP2": "R4"},
}
SYMBOLS = {"CROSS": "Cross", "CIRCLE": "Circle", "SQUARE": "Square", "TRIANGLE": "Triangle"}

#: The sensor for touching each stick.
TOUCHES = {"stick": "LSTICKTOUCH", "rstick": "RSTICKTOUCH"}
#: Where the inputs are around the picture, from top to bottom or from left to
#: right, as in the GTK interface. C goes where there is more room.
PLACES = {
	"leftTop": ("trigger_left", "LB", "dpad", "LGRIP", "LGRIP2", "BACK", "C"),
	"leftBottom": ("Y", "X"),
	"rightTop": ("trigger_right", "RB", "RGRIP", "RGRIP2", "START", "C", "DOTS"),
	"rightBottom": ("B", "A"),
	"centre": ("cpad", "gyro"),
	"bottom": ("LGRIPTOUCH", "pad_left", "stick", "rstick", "pad_right", "RGRIPTOUCH"),
}


@dataclass(frozen=True)
class Look:
	"""How to show one controller."""

	#: The directory with all pictures, or None if it is not known
	images: Path | None
	background: str = "sc"
	#: The name of the image for each button
	image_names: tuple[tuple[str, str], ...] = tuple(zip(POSITIONS, DEFAULT_IMAGES, strict=False))
	draw_buttons: bool = True
	#: The inputs of the controller, by their names in a profile
	inputs: frozenset[str] = frozenset()
	has_pads: bool = True

	@property
	def picture(self) -> str:
		"""The path of the picture, or nothing."""
		return self._file(f"controller-images/{self.background}.svg")

	def _file(self, name: str) -> str:
		path = self.images / name if self.images else None
		return str(path) if path and path.is_file() else ""

	def button_images(self) -> dict[str, str]:
		"""The image to put on the picture for each button."""
		if not self.draw_buttons:
			return {}
		found = {b: self._file(f"button-images/{n}.svg") for b, n in self.image_names if b in ON_PICTURE}
		return {button: path for button, path in found.items() if path}

	def icon(self, key: str) -> str:
		"""The image to show beside what an input does, or nothing."""
		part = PART_OF.get(key, key)
		name = dict(self.image_names).get(part, part) if part in ON_PICTURE else part
		if key == "pad_right" and not self.has_pads:
			name = "RSTICK"
		name = {"LSTICKTOUCH": "STICK", "RSTICKTOUCH": "RSTICK"}.get(name, name)
		names = [f"{self.background}/{part}", f"button-images/{name}", f"button-images/{name}.bw"]
		return next(filter(None, (self._file(f"{n}.svg") for n in names)), "")

	def places(self) -> dict[str, list[str]]:
		"""The inputs in each place of `PLACES`, without those in `inside`."""
		without_c = "rightTop" if "dpad" in self.inputs else "leftTop"
		return {
			place: [k for k in keys if k in self.inputs and not (k == "C" and place == without_c)]
			for place, keys in PLACES.items()
		}

	def inside(self, key: str) -> dict[str, str]:
		"""The inputs that are part of a stick or pad, with what is done to it."""
		found = {PRESSES.get(key): "Pressed", TOUCHES.get(key): "Touched"}
		return {k: does for k, does in found.items() if k in self.inputs}

	def label(self, key: str) -> str:
		"""What to call an input."""
		if paddle := PADDLES.get(self.background, {}).get(key):
			return f"{paddle} paddle"
		if symbol := SYMBOLS.get(dict(self.image_names).get(key, "")):
			return f"{symbol} button"
		if key == "C" and "CROSS" in dict(self.image_names).values():
			return "PS button"
		if not self.has_pads and key in ("pad_left", "pad_right"):
			return {"pad_left": "Directional pad", "pad_right": "Right stick"}[key]
		if not self.has_pads and key in ("LPAD", "RPAD"):
			return {"LPAD": "Directional pad, pushed in", "RPAD": "Right stick, pushed in"}[key]
		if "rstick" in self.inputs or not self.has_pads:
			if key == "stick":
				return "Left stick"
			if key == "STICKPRESS":
				return "Left stick, pushed in"
		return CONTROLLER_INPUTS.get(key) or CONTROLLER_BUTTONS.get(key) or TOUCH_SENSORS.get(key) or key


def find_images(shared_data: str) -> Path | None:
	"""The directory with the pictures.

	`shared_data` is the directory given by the daemon. Without it, these are
	the usual places.
	"""
	data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
	places = [shared_data] if shared_data else [f"{d}/scc-cc" for d in data_dirs.split(":") if d]
	return next((p for p in (Path(place) / "images" for place in places) if p.is_dir()), None)


def read_look(config_file: str = "", flags: int = 0, shared_data: str = "") -> Look:
	"""How to show a controller, from its description file and its flags.

	What the file does not say, or gets wrong, has a default.
	"""
	images = find_images(shared_data)
	config = _read(images, config_file)
	gui = _part(config, "gui", dict)
	background = gui.get("background")
	if not isinstance(background, str) or not background or "/" in background:
		background = "sc"
	names = gui.get("buttons")
	names = names if isinstance(names, list) and names else DEFAULT_IMAGES
	image_names = tuple((b, n) for b, n in zip(POSITIONS, names, strict=False) if isinstance(n, str) and "/" not in n)
	return Look(
		images=images,
		background=background,
		image_names=image_names,
		draw_buttons=gui.get("no_buttons_in_gui") is not True,
		inputs=_inputs(config, flags, background),
		has_pads=not flags & HAS_RSTICK or bool(flags & HAS_RPAD),
	)


def chosen_icons(config: dict[str, Any]) -> dict[str, str]:
	"""The name of the icon of each controller, by its id, as far as chosen in the configuration."""
	controllers = _part(config, "controllers", dict)
	icons = {key: _part(controllers, key, dict).get("icon") for key in controllers}
	return {key: icon for key, icon in icons.items() if isinstance(icon, str) and icon and "/" not in icon}


def find_icon(
	name: str, kind: str, config_dir: Path, shared_data: str = "", taken: frozenset[str] = frozenset()
) -> str:
	"""The path of the icon of a controller, or nothing.

	Without a name it is the first for this type that is not taken. The number
	in a name stands for the colour of the light, as in `docs/config-file.md`.
	"""
	images = find_images(shared_data)
	places = [config_dir / "controller-icons", *([images / "controller-icons"] if images else [])]
	numbered = [f"{ICON_TYPES.get(kind, kind)}-{n}.svg" for n in range(7)]
	free = [n for n in numbered if n not in taken]
	names = [*([name] if name else []), *free, *numbered, "unknown.svg"]
	return next((str(place / n) for n in names for place in places if (place / n).is_file()), "")


def _read(images: Path | None, config_file: str) -> dict[str, Any]:
	if not config_file or (images is None and not config_file.startswith("/")):
		return {}
	try:
		config = json.loads(((images or Path("/")) / config_file).read_text(encoding="utf-8"))
	except (OSError, ValueError, RecursionError):
		return {}
	return config if isinstance(config, dict) else {}


def _part(config: dict[str, Any], key: str, kind: type | tuple[type, ...]) -> Any:
	value = config.get(key)
	return value if isinstance(value, kind) else {}


def _names(config: dict[str, Any], key: str, default: tuple[str, ...]) -> set[str]:
	"""The names in a list, or in an object that has them as values."""
	if not isinstance(config.get(key), dict | list):
		return set(default)
	found = config[key].values() if isinstance(config[key], dict) else config[key]
	found = [i.get("axis") if isinstance(i, dict) else i for i in found]
	return {OTHER_NAMES.get(n, n) for n in found if isinstance(n, str)}


def _inputs(config: dict[str, Any], flags: int, background: str) -> frozenset[str]:
	buttons = _names(config, "buttons", DEFAULT_BUTTONS)
	axes = {a.removesuffix("_x").removesuffix("_y") for a in _names(config, "axes", DEFAULT_AXES)}
	kinds = {
		"stick": "stick", "rstick": "rstick", "lpad": "pad_left", "rpad": "pad_right", "dpad": "dpad",
		"ltrig": "trigger_left", "rtrig": "trigger_right",
	}  # fmt: skip
	inputs = {key for axis, key in kinds.items() if axis in axes}
	if "CPAD" in buttons or flags & HAS_CPAD:
		inputs.add("cpad")
	gyros = config.get("gyros")
	if gyros if isinstance(gyros, bool) else background == "sc":
		inputs.add("gyro")
	inputs |= {press for key, press in PRESSES.items() if key in inputs}
	# The list leaves out many buttons that exist, so only some can be missed
	inputs |= {"A", "B", "X", "Y", "BACK", "C", "START", "LB", "RB"}
	inputs |= buttons & (ALWAYS_LISTED | {"DOTS"} | PRESSES.keys() | set(PRESSES.values()))
	if not flags & NO_GRIPS:
		inputs |= {"LGRIP", "RGRIP"}
	return frozenset(inputs)
