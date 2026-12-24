# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The JSON layout profiles and menus are written in.

Kept in one place so that a menu saved on its own looks like one saved inside
a profile, and so that the reason for each choice is written down once.

Clean-room: written from the profile and menu corpus, with no reference to
the implementation in `scc_cc`.
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .errors import ProfileError


def dumps_json(obj: Any, legacy_separators: bool = True) -> str:
	"""Write a decoded profile or menu in the layout the existing editor uses.

	Keys sorted, four-space indent, non-ASCII escaped, and no newline at the
	end: the two programs will be editing the same files, and a difference in
	layout would show up as a diff on every line of every file either of them
	touches. Only two of the 346 profiles in the corpus end in a newline.

	`legacy_separators` keeps the space that editor leaves after each comma,
	which lands at the end of the line. It is trailing whitespace, which is
	reason enough for a new program to want rid of it, so it is a parameter;
	leaving it on is what matches the files already on disk.
	"""
	return json.dumps(
		obj,
		sort_keys=True,
		indent=4,
		separators=(", ", ": ") if legacy_separators else (",", ": "),
		ensure_ascii=True,
	)


def read_text(path: str | Path) -> str:
	"""Read a file that should be UTF-8."""
	try:
		return Path(path).read_text(encoding="utf-8")
	except UnicodeDecodeError as exc:
		raise ProfileError(f"not valid UTF-8: {exc}") from exc


def write_text(path: str | Path, text: str) -> None:
	"""Replace a file in one step.

	Written beside the target and renamed over it, so an interrupted save
	leaves the old profile rather than half of the new one. A symbolic link is
	followed, and an existing file keeps its permissions.
	"""
	target = Path(path).resolve()
	try:
		mode = target.stat().st_mode & 0o777
	except FileNotFoundError:
		umask = os.umask(0)
		os.umask(umask)
		mode = 0o666 & ~umask
	fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
	try:
		with os.fdopen(fd, "w", encoding="utf-8") as f:
			f.write(text)
			f.flush()
			os.fsync(f.fileno())
		os.chmod(tmp, mode)
		os.replace(tmp, target)
	except BaseException:
		os.unlink(tmp)
		raise
