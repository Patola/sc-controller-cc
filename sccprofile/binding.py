# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""What a profile binds to one input: an action definition.

In JSON it is an object with an `action` string, perhaps a `name`, and any of
the keys that adjust or replace the action, all from `docs/profile-file.md`:
`X` and `Y`, `levels`, `dpad`, `ring`, `tilt`, `deadzone`, `sensitivity`,
`rotate`, the four `feedback` kinds, `smooth`, `osd`, `click`, `ball`,
`circular`, `circularabs`, `modes`, `gestures`, `doubleclick` and `hold`.

Each documented key gets a field here, so that an editor can reach it by name
rather than by string lookup, and `None` means the key was absent rather than
present and empty: a `"gyro": {}` in a profile is not the same thing as no
`gyro` key at all, and both must come back the way they went in.

Anything else the file contained is kept in `extra`, verbatim, and written
back. The specification says unknown keys are ignored, which is the right
rule for the daemon and the wrong one for an editor: a key this library does
not know is a key a newer version of the program might, and dropping it on
save destroys configuration silently -- the same argument the grammar
document makes for unparseable actions.

Nothing here executes anything. A `Binding` is a description of an action,
not an action.

Clean-room: written from `docs/profile-file.md`, `docs/menu-file.md` and the
profile corpus, with no reference to the implementation in `scc_cc`.
"""

from dataclasses import dataclass, field
from typing import Any

from .nodes import Node
from .parser import parse_action
from .writer import to_string

#: Documented defaults for the `deadzone` key's subkeys.
DEADZONE_DEFAULTS = {"lower": 0, "upper": 32767, "mode": "CUT"}

#: The modes the `deadzone` key and modifier accept.
DEADZONE_MODES = ("CUT", "ROUND", "LINEAR", "MINIMUM")

#: The sides haptic feedback can be played on.
FEEDBACK_SIDES = ("LEFT", "RIGHT", "BOTH")

#: The documented keys of an action definition, so that everything else can be
#: recognised as unknown and kept in `extra`.
KNOWN_KEYS = frozenset({
	"action",
	"name",
	"X",
	"Y",
	"levels",
	"dpad",
	"ring",
	"tilt",
	"deadzone",
	"sensitivity",
	"rotate",
	"feedback",
	"feedbacktone",
	"feedbacksweep",
	"feedbackscript",
	"smooth",
	"osd",
	"click",
	"ball",
	"circular",
	"circularabs",
	"modes",
	"gestures",
	"doubleclick",
	"hold",
	"time",
})


@dataclass
class Ring:
	"""The `ring` key: an action inside a radius and another outside it."""

	inner: "Binding | None" = None
	outer: "Binding | None" = None
	radius: float | int | None = None
	extra: dict[str, Any] = field(default_factory=dict)

	@classmethod
	def from_json(cls, obj: dict[str, Any]) -> "Ring":
		"""Read a `ring` value. Every key is optional."""
		ring = cls(radius=obj.get("radius"))
		if "radius" in obj and ring.radius is None:
			ring.extra["radius"] = None
		for name in ("inner", "outer"):
			value = obj.get(name)
			if isinstance(value, dict):
				setattr(ring, name, Binding.from_json(value))
			elif name in obj:
				ring.extra[name] = value
		ring.extra.update({k: v for k, v in obj.items() if k not in ("inner", "outer", "radius")})
		return ring

	def to_json(self, prefer_source: bool = True) -> dict[str, Any]:
		"""Write this ring back as the JSON value of a `ring` key."""
		out: dict[str, Any] = dict(self.extra)
		if self.inner is not None:
			out["inner"] = self.inner.to_json(prefer_source)
		if self.outer is not None:
			out["outer"] = self.outer.to_json(prefer_source)
		if self.radius is not None:
			out["radius"] = self.radius
		return out


@dataclass
class Binding:
	"""One action definition, with whatever additional keys wrapped it."""

	action: Node | None = None
	name: str | None = None
	x: "Binding | None" = None
	y: "Binding | None" = None
	levels: list[Any] | None = None
	dpad: "list[Binding | None] | None" = None
	ring: Ring | None = None
	tilt: "list[Binding | None] | None" = None
	deadzone: dict[str, Any] | None = None
	sensitivity: list[Any] | None = None
	rotate: float | int | None = None
	feedback: list[Any] | None = None
	feedbacktone: list[Any] | None = None
	feedbacksweep: list[Any] | None = None
	feedbackscript: list[Any] | None = None
	smooth: list[Any] | None = None
	osd: bool | None = None
	click: bool | None = None
	ball: list[Any] | None = None
	circular: bool | None = None
	circularabs: bool | None = None
	modes: "dict[str, Binding] | None" = None
	gestures: "dict[str, Binding] | None" = None
	doubleclick: "Binding | None" = None
	hold: "Binding | None" = None
	time: float | int | None = None
	extra: dict[str, Any] = field(default_factory=dict)
	#: The action as last read, and its whole text. A node's own source leaves
	#: out what surrounds it, such as outer whitespace or a dangling operator.
	_read: "tuple[Node, str] | None" = field(default=None, compare=False, repr=False, kw_only=True)

	# -- reading ---------------------------------------------------------

	@classmethod
	def from_json(cls, obj: dict[str, Any]) -> "Binding":
		"""Read an action definition.

		Never raises on a surprising value: anything that is not shaped the
		way the specification describes is kept in `extra` as it was, so that
		it survives the trip back out.
		"""
		b = cls()
		for key, value in obj.items():
			if key not in KNOWN_KEYS or not cls._read_key(b, key, value):
				b.extra[key] = value
		return b

	@staticmethod
	def _read_key(b: "Binding", key: str, value: Any) -> bool:
		"""Read one documented key. False means it was not the shape expected."""
		if value is None:
			return False  # a field holding None would mean the key was absent
		if key == "action":
			if not isinstance(value, str):
				return False
			b.set_action_text(value)
		elif key == "name":
			if not isinstance(value, str):
				return False
			b.name = value
		elif key in ("X", "Y", "doubleclick", "hold"):
			if not isinstance(value, dict):
				return False
			setattr(b, {"X": "x", "Y": "y"}.get(key, key), Binding.from_json(value))
		elif key in ("dpad", "tilt"):
			if not isinstance(value, list):
				return False
			setattr(b, key, [Binding.from_json(i) if isinstance(i, dict) else i for i in value])
		elif key == "ring":
			if not isinstance(value, dict):
				return False
			b.ring = Ring.from_json(value)
		elif key in ("modes", "gestures"):
			if not isinstance(value, dict):
				return False
			setattr(b, key, {k: Binding.from_json(v) if isinstance(v, dict) else v for k, v in value.items()})
		else:
			setattr(b, key, value)
		return True

	# -- writing ---------------------------------------------------------

	def to_json(self, prefer_source: bool = True) -> dict[str, Any]:
		"""Write this definition back as a JSON object.

		`prefer_source` writes each action the way it was read, wherever it
		has not been edited; see `sccprofile.writer.to_string`.
		"""
		out: dict[str, Any] = dict(self.extra)
		if self.action is not None:
			out["action"] = self.render_action(prefer_source)
		if self.name is not None:
			out["name"] = self.name
		for attr, key in (("x", "X"), ("y", "Y"), ("doubleclick", "doubleclick"), ("hold", "hold")):
			value = getattr(self, attr)
			if value is not None:
				out[key] = value.to_json(prefer_source)
		for key in ("dpad", "tilt"):
			value = getattr(self, key)
			if value is not None:
				out[key] = [i.to_json(prefer_source) if isinstance(i, Binding) else i for i in value]
		if self.ring is not None:
			out["ring"] = self.ring.to_json(prefer_source)
		for key in ("modes", "gestures"):
			value = getattr(self, key)
			if value is not None:
				out[key] = {
					k: v.to_json(prefer_source) if isinstance(v, Binding) else v for k, v in value.items()
				}
		for key in (
			"levels",
			"deadzone",
			"sensitivity",
			"rotate",
			"feedback",
			"feedbacktone",
			"feedbacksweep",
			"feedbackscript",
			"smooth",
			"osd",
			"click",
			"ball",
			"circular",
			"circularabs",
			"time",
		):
			value = getattr(self, key)
			if value is not None:
				out[key] = value
		return out

	# -- convenience -----------------------------------------------------

	@property
	def is_empty(self) -> bool:
		"""Whether this definition says nothing at all, as `"gyro": {}` does."""
		return self.to_json() == {}

	@property
	def action_text(self) -> str:
		"""The action as text, or the empty string when there is none."""
		return self.render_action()

	def render_action(self, prefer_source: bool = True) -> str:
		"""The action as text, exactly as it was read if it is still that action."""
		if self.action is None:
			return ""
		if prefer_source and self._read is not None and self._read[0] is self.action:
			return self._read[1]
		return to_string(self.action, prefer_source=prefer_source)

	def set_action_text(self, text: str) -> Node:
		"""Replace the action by reading `text`, and return what it read."""
		self.action = parse_action(text)
		self._read = (self.action, text)
		return self.action

	def child_bindings(self) -> "list[Binding]":
		"""Every definition nested directly inside this one."""
		out: list[Binding] = []
		for value in (self.x, self.y, self.doubleclick, self.hold):
			if value is not None:
				out.append(value)
		for seq in (self.dpad, self.tilt):
			if seq is not None:
				out.extend(i for i in seq if isinstance(i, Binding))
		for mapping in (self.modes, self.gestures):
			if mapping is not None:
				out.extend(v for v in mapping.values() if isinstance(v, Binding))
		if self.ring is not None:
			out.extend(v for v in (self.ring.inner, self.ring.outer) if v is not None)
		return out

	def walk(self) -> "list[Binding]":
		"""This definition and every one nested below it, parents first."""
		out = [self]
		for child in self.child_bindings():
			out.extend(child.walk())
		return out

	def actions(self) -> list[Node]:
		"""Every action in this definition and the ones nested below it."""
		return [b.action for b in self.walk() if b.action is not None]
