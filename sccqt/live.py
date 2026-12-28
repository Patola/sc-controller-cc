# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Which inputs of a controller are in use, from the daemon's events. Needs no Qt.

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
#: The sensor for a finger on each pad.
FINGERS = {"pad_left": "LPADTOUCH", "pad_right": "RPADTOUCH", "cpad": "CPADTOUCH"}
#: How far a stick or trigger has to be from rest. They do not always come back
#: to exactly 0.
STICK_REST, TRIGGER_REST = 4000, 8


class Live:
	"""The state of one controller."""

	def __init__(self, look: Look) -> None:
		self._rest: dict[str, int] = {}
		self._inputs: dict[str, str] = {}
		for key in look.inputs - {"gyro"}:
			self._inputs[POSITIONS.get(key, key)] = key
			if key.startswith("trigger"):
				self._rest[key] = TRIGGER_REST
			elif key in ("stick", "rstick") or (key == "pad_right" and not look.has_pads):
				self._rest[key] = STICK_REST
			elif key in FINGERS and (look.has_pads or key == "cpad"):
				self._inputs[FINGERS[key]] = key
		self._used: set[str] = set()

	@property
	def sources(self) -> list[str]:
		"""What to observe."""
		return sorted(self._inputs)

	@property
	def keys(self) -> set[str]:
		"""The inputs in use, by their names in a profile."""
		# A pad is in use if either its position or its sensor says so
		return {self._inputs[source] for source in self._used}

	def event(self, source: str, values: Sequence[int]) -> bool:
		"""Take note of an event. Returns whether other inputs are in use now."""
		source = {"LSTICK": "STICK"}.get(source, source)
		key = self._inputs.get(source)
		if key is None or not values:
			return False
		before = self.keys
		if source in ("LT", "RT"):
			values = values[:1]  # the other is the position before
		if any(abs(v) > self._rest.get(key, 0) for v in values):
			self._used.add(source)
		else:
			self._used.discard(source)
			if source in FINGERS.values():
				self._used.discard(POSITIONS[key])  # nothing holds it there any more
		return self.keys != before
