# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The profile file: the JSON container around the action expressions.

`docs/profile-file.md` describes the root keys and the per-input action
definitions. A profile read here keeps every key it was given, including the
ones this library does not know about, and `None` distinguishes an absent key
from one that was present and empty.

Nothing here executes anything, and nothing here touches hardware or the
daemon. Loading a profile reads a file; saving one writes a file.

Clean-room: written from `docs/profile-file.md`, `docs/action-grammar.md`,
`docs/menu-file.md` and the profile corpus, with no reference to the
implementation in `scc_cc`.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .binding import Binding
from .errors import ProfileError
from .jsonio import dumps_json, read_text, write_text
from .menu import MenuEntry, menu_from_json, menu_to_json

#: The version the editor writes. This library reports a profile's
#: version, or None if it has none, and never converts between versions.
CURRENT_VERSION = 1.4

#: The inputs a profile can bind, in the order `docs/profile-file.md` lists
#: them: the six it requires, then the three the editor also writes.
INPUT_KEYS = (
	"pad_left",
	"pad_right",
	"stick",
	"trigger_left",
	"trigger_right",
	"gyro",
	"cpad",
	"dpad",
	"rstick",
)

#: The buttons `docs/profile-file.md` documents. Not a closed set: a button key
#: outside this tuple is kept, not rejected.
DOCUMENTED_BUTTONS = (
	"A",
	"B",
	"X",
	"Y",
	"C",
	"BACK",
	"START",
	"LB",
	"RB",
	"LGRIP",
	"RGRIP",
	"LPAD",
	"RPAD",
	"STICKPRESS",
	"LGRIP2",
	"RGRIP2",
	"CPADPRESS",
	"RSTICKPRESS",
	"DOTS",
)

#: Other names for a button, each with the one profiles normally use. A file
#: keeps the name it has; `Profile.button` finds the button by either.
BUTTON_ALIASES = {"STICK": "STICKPRESS"}

#: Root keys this library understands. Anything else is kept in `extra`.
KNOWN_ROOT_KEYS = frozenset({"_", "buttons", "menus", "version", "is_template", *INPUT_KEYS})


@dataclass
class Profile:
	"""One profile file.

	`inputs` and `buttons` are keyed by the names the file uses, so that a
	key being present is the same thing as the file having had it.
	"""

	description: str | list[str] | None = None
	buttons: dict[str, Binding] | None = None
	inputs: dict[str, Binding] = field(default_factory=dict)
	menus: dict[str, list[MenuEntry]] | None = None
	version: int | float | None = None
	is_template: bool | None = None
	extra: dict[str, Any] = field(default_factory=dict)

	# -- reading ---------------------------------------------------------

	@classmethod
	def from_json(cls, obj: Any) -> "Profile":
		"""Read a profile from an already-decoded JSON object."""
		if not isinstance(obj, dict):
			msg = f"a profile must be a JSON object, not {type(obj).__name__}"
			raise ProfileError(msg)
		p = cls()
		for key, value in obj.items():
			if key == "_" and isinstance(value, (str, list)):
				p.description = value
			elif key == "buttons" and isinstance(value, dict):
				p.buttons = {
					k: Binding.from_json(v) if isinstance(v, dict) else v  # type: ignore[misc]
					for k, v in value.items()
				}
			elif key in INPUT_KEYS and isinstance(value, dict):
				p.inputs[key] = Binding.from_json(value)
			elif key == "menus" and isinstance(value, dict):
				p.menus = {k: menu_from_json(v) if isinstance(v, list) else v for k, v in value.items()}
			elif key == "version" and isinstance(value, (int, float)) and not isinstance(value, bool):
				p.version = value
			elif key == "is_template" and isinstance(value, bool):
				p.is_template = value
			else:
				p.extra[key] = value
		return p

	@classmethod
	def loads(cls, text: str) -> "Profile":
		"""Read a profile from the text of a file.

		Only strict JSON is accepted, so a trailing comma is an error. The
		message says where it is.
		"""
		try:
			return cls.from_json(json.loads(text))
		except json.JSONDecodeError as exc:
			raise ProfileError(f"not valid JSON: {exc}") from exc

	@classmethod
	def load(cls, path: str | Path) -> "Profile":
		"""Read a profile from a file."""
		return cls.loads(read_text(path))

	# -- writing ---------------------------------------------------------

	def to_json(self, prefer_source: bool = True) -> dict[str, Any]:
		"""Write this profile back as a JSON object."""
		out: dict[str, Any] = dict(self.extra)
		if self.description is not None:
			out["_"] = self.description
		if self.buttons is not None:
			out["buttons"] = {
				k: v.to_json(prefer_source) if isinstance(v, Binding) else v for k, v in self.buttons.items()
			}
		for key, binding in self.inputs.items():
			out[key] = binding.to_json(prefer_source)
		if self.menus is not None:
			out["menus"] = {
				k: menu_to_json(v, prefer_source) if isinstance(v, list) else v for k, v in self.menus.items()
			}
		if self.is_template is not None:
			out["is_template"] = self.is_template
		if self.version is not None:
			out["version"] = self.version
		return out

	def dumps(self, prefer_source: bool = True, legacy_separators: bool = True) -> str:
		"""Write this profile as the text of a file.

		The layout is the one the existing editor writes, because the two
		programs will be editing the same files and a difference in layout
		would show up as a diff on every line of every profile either of them
		touches: keys sorted, four-space indent, non-ASCII escaped, and no
		newline at the end. See `sccprofile.jsonio.dumps_json`.
		"""
		return dumps_json(self.to_json(prefer_source), legacy_separators=legacy_separators)

	def save(self, path: str | Path, prefer_source: bool = True, legacy_separators: bool = True) -> None:
		"""Write this profile to a file."""
		write_text(path, self.dumps(prefer_source, legacy_separators))

	# -- convenience -----------------------------------------------------

	def button_keys(self, name: str) -> list[str]:
		"""The keys in `buttons` that stand for the button `name`.

		Usually one, or none if the button is not bound. A file that uses both
		names of a button gives both, `name` itself first. Neither is dropped
		or merged, because the specification does not say which one counts; an
		editor can tell the user when there is more than one.

		To replace a binding, assign to `buttons` under the key found here, so
		that the file does not end up with both names.
		"""
		usual = BUTTON_ALIASES.get(name, name)
		names = [name, usual, *(alias for alias, target in BUTTON_ALIASES.items() if target == usual)]
		return [k for k in dict.fromkeys(names) if k in (self.buttons or {})]

	def button(self, name: str) -> Binding | None:
		"""What the button `name` is bound to, whichever of its names the file uses.

		If the file uses both, the binding under exactly `name` is returned;
		see `button_keys`.
		"""
		for key in self.button_keys(name):
			binding = (self.buttons or {})[key]
			if isinstance(binding, Binding):
				return binding
		return None

	def bindings(self) -> list[Binding]:
		"""Every action definition in the profile, nested ones included."""
		out: list[Binding] = []
		for binding in self.inputs.values():
			out.extend(binding.walk())
		for binding in (self.buttons or {}).values():
			if isinstance(binding, Binding):
				out.extend(binding.walk())
		for menu in (self.menus or {}).values():
			for entry in menu if isinstance(menu, list) else ():
				if isinstance(entry, Binding):
					out.extend(entry.walk())
		return out

	def action_texts(self, prefer_source: bool = True) -> list[str]:
		"""Every action in the profile, as text."""
		return [b.render_action(prefer_source) for b in self.bindings() if b.action is not None]
