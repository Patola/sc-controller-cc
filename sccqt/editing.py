# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Changing what an input does, and taking changes back. Needs no Qt.

A binding is replaced as a whole and never changed in place, so taking a change
back puts the very same object, and with it the same text, where it was.

Clean-room: written from `docs/profile-file.md`, `docs/actions.md` and
`docs/qt-interface-notes.md`, with no reference to the implementation in
`scc_cc`.
"""

import json
from dataclasses import dataclass
from typing import Any

from sccprofile import (
	INPUT_KEYS,
	INPUT_NAMES,
	Binding,
	Call,
	Constant,
	MultiAction,
	Node,
	Opaque,
	ParseError,
	ProblemLevel,
	Profile,
	check_action,
	input_name_for_code,
	parse_action,
	parse_action_strict,
)

#: What clicking each part of `buttons.svg` does. Other parts of it, such as the
#: directions of the sticks, are not offered.
OUTPUTS = {
	**{name: f"button(Keys.BTN_{name})" for name in ("A", "B", "X", "Y", "TL", "TR", "START", "SELECT", "MODE")},
	**{name: f"button(Keys.BTN_{name})" for name in ("THUMBL", "THUMBR")},
	"ABS_Z": "axis(Axes.ABS_Z)",
	"ABS_RZ": "axis(Axes.ABS_RZ)",
	"DPAD_UP": "hatup(Axes.ABS_HAT0Y)",
	"DPAD_DOWN": "hatdown(Axes.ABS_HAT0Y)",
	"DPAD_LEFT": "hatleft(Axes.ABS_HAT0X)",
	"DPAD_RIGHT": "hatright(Axes.ABS_HAT0X)",
	"MOUSE1": "button(Keys.BTN_LEFT)",
	"MOUSE2": "button(Keys.BTN_MIDDLE)",
	"MOUSE3": "button(Keys.BTN_RIGHT)",
	"MOUSE4": "mouse(Rels.REL_WHEEL, 1)",
	"MOUSE5": "mouse(Rels.REL_WHEEL, -1)",
	"MOUSE8": "button(Keys.BTN_SIDE)",
	"MOUSE9": "button(Keys.BTN_EXTRA)",
	**{
		name: f"button(Keys.{name})"
		for name in (
			"KEY_PREVIOUSSONG", "KEY_STOP", "KEY_PLAYPAUSE", "KEY_NEXTSONG", "KEY_VOLUMEDOWN", "KEY_VOLUMEUP",
		)
	},
}  # fmt: skip


def place_of(profile: Profile, key: str) -> str:
	"""The name a profile uses for an input. Some buttons have two."""
	return key if key in INPUT_KEYS else next(iter(profile.button_keys(key)), key)


def read_input(profile: Profile, key: str) -> Any:
	"""What a profile has for an input: usually a `Binding`, or None if nothing."""
	if key in INPUT_KEYS:
		return profile.inputs.get(key, profile.extra.get(key))
	return (profile.buttons or {}).get(place_of(profile, key))


def _write(profile: Profile, place: str, value: Any) -> None:
	"""Have a profile hold this under a name. None takes the name out."""
	if place in INPUT_KEYS:
		# Anything that is not a binding was never taken out of `extra`
		value = value if isinstance(value, Binding) else None
		holder = profile.inputs
	else:
		if profile.buttons is None:
			profile.buttons = {}
		holder = profile.buttons
	if value is None:
		holder.pop(place, None)
	else:
		holder[place] = value


def is_plain(value: Any) -> bool:
	"""Whether a binding is an action and perhaps a name, and nothing more."""
	return value is None or (isinstance(value, Binding) and value.to_json().keys() <= {"action", "name"})


def binding_text(value: Any) -> str:
	"""The text to edit: the action, or JSON if there is more than that."""
	if value is None:
		return ""
	if is_plain(value):
		return value.action_text
	return json.dumps(value.to_json() if isinstance(value, Binding) else value, indent=2, ensure_ascii=False)


@dataclass(frozen=True)
class Reading:
	"""What typed text means, or what is wrong with it."""

	value: Binding | None = None
	#: Why it cannot be used, or nothing
	error: str = ""
	#: What to be careful about, or nothing
	warning: str = ""


def read_text(text: str, name: str = "") -> Reading:
	"""Read an action, or a whole binding in JSON. The name is for an action."""
	if text.lstrip().startswith("{"):
		return _read_json(text)
	name = name.strip()
	if not text.strip():
		return Reading(Binding(name=name) if name else None)
	reading = _check(text)
	if reading.error:
		return reading
	binding = Binding(name=name or None)
	binding.set_action_text(text)
	return Reading(binding, warning=reading.warning)


def _read_json(text: str) -> Reading:
	try:
		value = json.loads(text)
	except json.JSONDecodeError as exc:
		return Reading(error=f"Line {exc.lineno}, column {exc.colno}: {exc.msg}")
	except RecursionError:
		return Reading(error="This is nested too deeply.")
	binding = Binding.from_json(value)
	warnings = []
	for part in binding.walk():
		if part.action is not None:
			reading = _check(part.action_text)
			if reading.error:
				return Reading(error=f"In “{part.action_text}”: {reading.error}")
			warnings.append(reading.warning)
	if binding.extra:
		warnings.append(f"Not known here, and kept as it is: {', '.join(sorted(binding.extra))}")
	return Reading(binding, warning="\n".join(dict.fromkeys(filter(None, warnings))))


def _check(text: str) -> Reading:
	"""Look for mistakes in an action."""
	try:
		action = parse_action_strict(text)
	except ParseError as exc:
		if text.lstrip().startswith("OSK."):
			return Reading(warning="This is an action of the on-screen keyboard and is not checked.")
		return Reading(error=f"{exc.message[:1].upper()}{exc.message[1:]}, at character {exc.position + 1}.")
	except RecursionError:
		return Reading(error="This is nested too deeply.")
	wrong = [p.message for p in check_action(action) if p.level is ProblemLevel.INVALID]
	if wrong:
		return Reading(error="\n".join(f"{m[:1].upper()}{m[1:]}" for m in dict.fromkeys(wrong)))
	unknown = [node.text for node in action.walk() if isinstance(node, Opaque)]
	if unknown:
		return Reading(warning=f"Not an action known here, so it may do nothing: {', '.join(unknown)}")
	return Reading()


class Draft:
	"""A binding while its dialog is open. The profile does not change with it."""

	def __init__(self, value: Any) -> None:
		self.original = value
		self.original_text = binding_text(value)
		self.original_name = (isinstance(value, Binding) and is_plain(value) and value.name) or ""
		self.text = self.original_text
		self.name = self.original_name

	@property
	def is_json(self) -> bool:
		"""Whether the text is a whole binding, which has the name in it."""
		return self.text.lstrip().startswith("{")

	@property
	def changed(self) -> bool:
		"""Whether anything is different from what it was."""
		return self.text != self.original_text or (not self.is_json and self.name != self.original_name)

	def set_text(self, text: str) -> None:
		"""Take over what a text field contains.

		A text field gives some characters back as others. That is not a change.
		"""
		if text != _as_shown(self.text):
			self.text = self.original_text if text == _as_shown(self.original_text) else text

	def read(self) -> Reading:
		"""What the draft means. If it was not changed, there is nothing wrong with it."""
		if not self.changed:
			return Reading(self.original)
		if self.text == self.original_text and isinstance(self.original, Binding):
			# Only the name is new, so whatever the action is, it stays
			binding = Binding.from_json(self.original.to_json())
			binding.name = self.name.strip() or None
			return Reading(binding)
		return read_text(self.text, self.name)

	def action(self) -> Node | None:
		"""The action, or None if there is none or there is more to it."""
		return parse_action(self.text) if self.text.strip() and not self.is_json else None

	def choose(self, text: str) -> None:
		"""Have another action, in place of everything there was."""
		if self.is_json and isinstance(self.original, Binding):
			self.name = self.original.name or ""
		self.text = text

	def outputs(self) -> list[str]:
		"""The parts of `buttons.svg` that it uses, or none if it does more than that."""
		action = self.action()
		wanted = [_meaning(a) for a in (action.actions if isinstance(action, MultiAction) else [action])]
		known = {_meaning(parse_action(text)): name for name, text in OUTPUTS.items()}
		return [known[w] for w in wanted] if all(w in known for w in wanted) else []

	def is_keys(self) -> bool:
		"""Whether it can be shown on the page for keys and buttons."""
		action = self.action()
		if action is None:
			return not self.text.strip()
		actions = action.actions if isinstance(action, MultiAction) else [action]
		return bool(self.outputs()) or all(
			isinstance(a, Call) and a.keyword == "button" and len(a.args) == 1 for a in actions
		)


def _as_shown(text: str) -> str:
	for char in ("\r\n", "\r", "\u2028", "\u2029"):
		text = text.replace(char, "\n")
	return text.replace("\xa0", " ")


def _meaning(node: Node | None) -> Any:
	"""Something that is equal for actions that differ only in how names are written."""
	if isinstance(node, Call):
		return (node.keyword, *map(_meaning, node.args))
	if isinstance(node, Constant) and node.name in INPUT_NAMES:
		known = INPUT_NAMES[node.name]
		return (known.namespace, known.code)
	return node.render() if node else None


def keys_text(codes: list[int]) -> str:
	"""The action for pressing these keys together, by their numbers in the kernel."""
	names = [input_name_for_code("Keys", code) for code in dict.fromkeys(codes)]
	return " and ".join(f"button({name.text})" for name in names if name)


class History:
	"""The changes to a profile since it was opened."""

	def __init__(self, profile: Profile) -> None:
		self.profile = profile
		#: The input and what it had before and after, for each change
		self._changes: list[tuple[str, Any, Any]] = []
		self._done = 0
		#: How many of them are in the file, or None if that was undone and lost
		self._saved: int | None = 0

	@property
	def can_undo(self) -> bool:
		"""Whether there is a change to take back."""
		return self._done > 0

	@property
	def can_redo(self) -> bool:
		"""Whether there is a change to make again."""
		return self._done < len(self._changes)

	@property
	def modified(self) -> bool:
		"""Whether the profile differs from its file."""
		return self._done != self._saved

	def change(self, key: str, value: Any) -> None:
		"""Give an input another binding."""
		if self._saved is not None and self._saved > self._done:
			self._saved = None
		del self._changes[self._done :]
		if value is None and key in INPUT_KEYS:
			value = Binding()  # these are always in the file, if only as {}
		self._changes.append((place_of(self.profile, key), read_input(self.profile, key), value))
		self.redo()

	def undo(self) -> None:
		"""Take the last change back."""
		self._done -= 1
		place, before, _ = self._changes[self._done]
		_write(self.profile, place, before)

	def redo(self) -> None:
		"""Make the next change again."""
		place, _, after = self._changes[self._done]
		self._done += 1
		_write(self.profile, place, after)

	def saved(self) -> None:
		"""Take note that the file now has the profile as it is."""
		self._saved = self._done
