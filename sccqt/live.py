# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""What is pressed, touched and moved on a controller, from the daemon's events. Needs no Qt.

Clean-room: written from `docs/protocol.md`, with no reference to the
implementation in `scc_cc`.
"""

from collections.abc import Sequence

from .looks import Look

#: The source for the position of each input, where the names differ.
POSITIONS = {
	"stick": "STICK",
	"rstick": "RSTICK",
	"pad_left": "LEFT",
	"pad_right": "RIGHT",
	"cpad": "CPAD",
	"dpad": "DPAD",
	"trigger_left": "LT",
	"trigger_right": "RT",
}
#: The inputs that have a position in two directions, with the sensor that tells
#: that they are touched, as far as there is one.
TOUCHED = {
	"stick": "LSTICKTOUCH",
	"rstick": "RSTICKTOUCH",
	"pad_left": "LPADTOUCH",
	"pad_right": "RPADTOUCH",
	"cpad": "CPADTOUCH",
	"dpad": "",
}
#: Sticks are never exactly in the middle, so this near to it they are at rest.
STICK_REST = 4000
RANGE = 32768


class Live:
	"""The state of one controller."""

	def __init__(self, look: Look) -> None:
		self._values: dict[str, tuple[int, ...]] = {}
		inputs = look.inputs - {"gyro"}
		self._keys = {POSITIONS.get(key, key): key for key in inputs}
		# On other controllers the right stick takes the place of the right pad
		self._sticks = {"stick", "rstick"} | (set() if look.has_pads else {"pad_right"})
		self._sensors = {
			key: sensor
			for key, sensor in TOUCHED.items()
			if key in inputs and (sensor in inputs or key == "cpad" or (key.startswith("pad_") and look.has_pads))
		}

	@property
	def sources(self) -> list[str]:
		"""What to observe."""
		return sorted({*self._keys, *self._sensors.values()})

	@property
	def pressed(self) -> set[str]:
		"""The buttons and triggers that are pressed, by their names in a profile."""
		sensors = set(self._sensors.values())
		return {
			key
			for source, key in self._keys.items()
			if key not in TOUCHED and source not in sensors and any(self._values.get(source, ()))
		}

	@property
	def dots(self) -> dict[str, tuple[float, float]]:
		"""The sticks and pads that are touched or moved, with where, from -1 to 1."""
		found = {}
		for key in TOUCHED.keys() & set(self._keys.values()):
			position = self._values.get(POSITIONS[key], (0, 0))
			rest = STICK_REST if key in self._sticks else 0
			if key == "cpad":
				shown = POSITIONS[key] in self._values  # only once it is known where the finger is
			else:
				touched = any(self._values.get(self._sensors.get(key, ""), ()))
				shown = touched or any(abs(v) > rest for v in position)
			if shown:
				x, y = (min(max(v / RANGE, -1.0), 1.0) for v in position)  # some go past the end
				found[key] = (x, y)
		return found

	@property
	def touched(self) -> set[str]:
		"""The sticks and pads with a dot, and the sensors in the profile that are touched."""
		sensors = {s for s in self._sensors.values() if s in self._keys and any(self._values.get(s, ()))}
		return self.dots.keys() | sensors

	def event(self, source: str, values: Sequence[int]) -> None:
		"""Take note of an event."""
		source = {"LSTICK": "STICK"}.get(source, source)
		if source not in self.sources:
			return
		wanted = 2 if self._keys.get(source) in TOUCHED else 1
		if len(values) < wanted:
			return
		if source == "CPAD" and not any(values[:2]) and not any(self._values.get("CPADTOUCH", ())):
			self._values.pop(source, None)  # sent after the finger was lifted, and not a position
			return
		self._values[source] = tuple(values[:wanted])  # a trigger also gives its position before
		pad = next((k for k, s in self._sensors.items() if s == source and k not in self._sticks), None)
		if pad and not values[0]:
			self._values.pop(POSITIONS[pad], None)  # nothing holds it there any more
