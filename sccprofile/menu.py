# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The menu format.

A menu is a JSON list whose entries come in four kinds, one class each below.
It lives either in a file of its own or under an id in a profile's `menus`.

A menu item is an action definition with an extra `id`, so `MenuItem` is a
`Binding` with that key and with `icon`, which the corpus uses 129 times and
the specification does not mention -- see the note at the end of this module.

Clean-room: written from `docs/menu-file.md`, `docs/profile-file.md` and the
menu and profile corpus, with no reference to the implementation in `scc_cc`.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .binding import Binding
from .errors import ProfileError
from .jsonio import dumps_json, read_text, write_text

#: The generators `docs/menu-file.md` documents.
GENERATORS = ("profiles", "recent")


def _split(obj: dict[str, Any], **types: type) -> tuple[dict[str, Any], dict[str, Any]]:
	"""Split `obj` into the documented keys and everything else.

	A documented key whose value is not the documented type counts as
	everything else, so that it is written back rather than dropped.
	"""
	taken = {k: obj[k] for k, t in types.items() if type(obj.get(k)) is t}
	return taken, {k: v for k, v in obj.items() if k not in taken}


@dataclass
class MenuItem(Binding):
	"""One chooseable item: an action definition with an id, and maybe an icon."""

	id: str | None = None
	icon: str | None = None

	@classmethod
	def from_json(cls, obj: dict[str, Any]) -> "MenuItem":
		"""Read a menu item."""
		item = super().from_json({k: v for k, v in obj.items() if k not in ("id", "icon")})
		taken, extra = _split(obj, id=str, icon=str)
		item.id = taken.get("id")
		item.icon = taken.get("icon")
		item.extra.update({k: v for k, v in extra.items() if k in ("id", "icon")})
		return item

	def to_json(self, prefer_source: bool = True) -> dict[str, Any]:
		"""Write this item back as a JSON object."""
		out = super().to_json(prefer_source)
		if self.id is not None:
			out["id"] = self.id
		if self.icon is not None:
			out["icon"] = self.icon
		return out


@dataclass
class Separator:
	"""Empty space that splits a menu into blocks. `name`, if set, is shown."""

	name: str | None = None
	extra: dict[str, Any] = field(default_factory=dict)

	@classmethod
	def from_json(cls, obj: dict[str, Any]) -> "Separator":
		"""Read a separator."""
		taken, extra = _split(obj, name=str)
		return cls(**taken, extra=extra)

	def to_json(self, prefer_source: bool = True) -> dict[str, Any]:  # noqa: ARG002
		"""Write this separator back as a JSON object."""
		out: dict[str, Any] = dict(self.extra)
		out.setdefault("separator", True)
		if self.name is not None:
			out["name"] = self.name
		return out


@dataclass
class Submenu:
	"""A reference to another menu file, loaded and drawn over this one."""

	submenu: str | None = None
	name: str | None = None
	icon: str | None = None
	extra: dict[str, Any] = field(default_factory=dict)

	@classmethod
	def from_json(cls, obj: dict[str, Any]) -> "Submenu":
		"""Read a submenu reference."""
		taken, extra = _split(obj, submenu=str, name=str, icon=str)
		return cls(**taken, extra=extra)

	def to_json(self, prefer_source: bool = True) -> dict[str, Any]:  # noqa: ARG002
		"""Write this submenu reference back as a JSON object."""
		out: dict[str, Any] = dict(self.extra)
		if self.submenu is not None:
			out["submenu"] = self.submenu
		if self.name is not None:
			out["name"] = self.name
		if self.icon is not None:
			out["icon"] = self.icon
		return out


@dataclass
class Generator:
	"""Something that fills in menu items by itself, such as `profiles`."""

	generator: str | None = None
	rows: int | None = None
	name: str | None = None
	icon: str | None = None
	extra: dict[str, Any] = field(default_factory=dict)

	@classmethod
	def from_json(cls, obj: dict[str, Any]) -> "Generator":
		"""Read a generator."""
		taken, extra = _split(obj, generator=str, rows=int, name=str, icon=str)
		return cls(**taken, extra=extra)

	def to_json(self, prefer_source: bool = True) -> dict[str, Any]:  # noqa: ARG002
		"""Write this generator back as a JSON object."""
		out: dict[str, Any] = dict(self.extra)
		if self.generator is not None:
			out["generator"] = self.generator
		if self.rows is not None:
			out["rows"] = self.rows
		if self.name is not None:
			out["name"] = self.name
		if self.icon is not None:
			out["icon"] = self.icon
		return out


#: Anything a menu list may hold.
MenuEntry = MenuItem | Separator | Submenu | Generator


def entry_from_json(obj: Any) -> MenuEntry:
	"""Read one entry of a menu list, choosing its kind by the keys it has.

	The order matters: `separator`, `submenu` and `generator` each name a kind
	that is not an action, so any of them decides the kind, and anything else
	is an item.
	"""
	if not isinstance(obj, dict):
		return obj  # not an entry at all, but not ours to drop
	if obj.get("separator"):
		return Separator.from_json(obj)
	if "submenu" in obj:
		return Submenu.from_json(obj)
	if "generator" in obj:
		return Generator.from_json(obj)
	return MenuItem.from_json(obj)


def menu_from_json(obj: Any) -> list[MenuEntry]:
	"""Read a whole menu: the root list of a menu file, or one of a profile's."""
	if not isinstance(obj, list):
		msg = f"a menu must be a list, not {type(obj).__name__}"
		raise ProfileError(msg)
	return [entry_from_json(i) for i in obj]


def menu_to_json(menu: list[MenuEntry], prefer_source: bool = True) -> list[dict[str, Any]]:
	"""Write a whole menu back as a JSON list."""
	return [e.to_json(prefer_source) if hasattr(e, "to_json") else e for e in menu]


def loads_menu(text: str) -> list[MenuEntry]:
	"""Read a menu file from its text."""
	try:
		return menu_from_json(json.loads(text))
	except json.JSONDecodeError as exc:
		raise ProfileError(f"not valid JSON: {exc}") from exc


def load_menu(path: str | Path) -> list[MenuEntry]:
	"""Read a menu file."""
	return loads_menu(read_text(path))


def dumps_menu(menu: list[MenuEntry], prefer_source: bool = True, legacy_separators: bool = True) -> str:
	"""Write a menu as the text of a menu file."""
	return dumps_json(menu_to_json(menu, prefer_source), legacy_separators=legacy_separators)


def save_menu(
	menu: list[MenuEntry],
	path: str | Path,
	prefer_source: bool = True,
	legacy_separators: bool = True,
) -> None:
	"""Write a menu to a menu file."""
	write_text(path, dumps_menu(menu, prefer_source, legacy_separators))


# `icon` is in no part of `docs/menu-file.md`, and is in 129 menu entries
# across the corpus and in `default_menus/` -- a path such as
# "system/turn-off" or "buttons/1". It is given a field here rather than left
# in `extra` because an editor that lists menu items wants to show it. The
# specification has a gap, not the data.
