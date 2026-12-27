# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Where profiles are, and opening and saving one. Does not need Qt.

Clean-room: written from `docs/protocol.md` and `docs/profile-file.md`, with no
reference to the implementation in `scc_cc`.
"""

import itertools
import os
from dataclasses import dataclass
from pathlib import Path

from sccprofile import Profile, SCCProfileError
from sccprofile.jsonio import read_text

SUFFIX = ".sccprofile"
#: Added to the whole name for a copy with changes that are not saved yet.
TRIAL_SUFFIX = ".mod"
#: The name of the directory of installed profiles, wherever that is.
INSTALLED_DIR = "default_profiles"


class ProfileFileError(Exception):
	"""A profile cannot be opened or saved. The message is for the user."""


def config_dir() -> Path:
	"""The directory of the user's configuration, which the daemon uses too."""
	return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "scc-cc"


def socket_path() -> Path:
	"""The daemon's socket."""
	return config_dir() / "daemon.socket"


def user_dir() -> Path:
	"""The directory of the user's own profiles."""
	return config_dir() / "profiles"


def user_path(name: str) -> Path:
	"""The file of the user's profile with this name, whether or not it exists."""
	name = name.strip().removesuffix(SUFFIX).rstrip()
	if not name:
		raise ProfileFileError("Enter a name for the profile.")
	if "/" in name or name.startswith(".") or not _can_send(name):
		raise ProfileFileError("The name cannot contain “/” or line breaks, or start with a dot.")
	return user_dir() / (name + SUFFIX)


def installed_dirs(shared_data: str = "") -> list[Path]:
	"""Where profiles installed with the program may be, most important first.

	`shared_data` is the directory given by the daemon. Older ones do not give
	it, and then these are the usual places.
	"""
	if shared_data:
		return [Path(shared_data) / INSTALLED_DIR]
	data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
	return [Path(d) / "scc-cc" / INSTALLED_DIR for d in data_dirs.split(":") if d]


def display_name(path: str | Path) -> str:
	"""What to call a profile: its file name without the extension."""
	return Path(path).name.removesuffix(TRIAL_SUFFIX).removesuffix(SUFFIX)


def is_installed(path: str | Path, shared_data: str = "") -> bool:
	"""Whether this file came with the program, so that it must not be changed.

	Goes by the name of the directory too, so that it also covers an AppImage or
	a source folder that the daemon in use does not run from. Links are followed,
	because saving would follow them too.
	"""
	path = Path(path).absolute()
	real = path.resolve()
	return (
		INSTALLED_DIR in path.parts[:-1]
		or INSTALLED_DIR in real.parts[:-1]
		or any(real.is_relative_to(d.resolve()) for d in (*installed_dirs(shared_data), *installed_dirs()))
	)


@dataclass(frozen=True)
class ProfileEntry:
	"""A profile the daemon can load."""

	path: str
	installed: bool
	#: What to send in `Profile:`. The daemon looks for a name among the user's
	#: profiles first, so an installed one needs its path when both have it.
	target: str

	@property
	def name(self) -> str:
		"""What to call it."""
		return display_name(self.path)


def list_profiles(shared_data: str = "") -> list[ProfileEntry]:
	"""The user's profiles and then the installed ones, each sorted by name."""

	def find(directory: Path) -> list[Path]:
		try:
			found = [p for p in directory.iterdir() if p.name.endswith(SUFFIX) and p.is_file()]
		except OSError:
			return []
		found = [p for p in found if not p.name.startswith(".") and _can_send(p.name)]
		return sorted(found, key=lambda p: (p.name.casefold(), p.name))

	entries = [ProfileEntry(str(p), installed=False, target=str(p)) for p in find(user_dir())]
	taken = {e.name for e in entries}
	for directory in installed_dirs(shared_data):
		for p in find(directory):
			name = display_name(p)
			by_path = name in taken or name != name.strip()
			entries.append(ProfileEntry(str(p), installed=True, target=str(p) if by_path else name))
			taken.add(name)
	return entries


class ProfileFile:
	"""A profile that was opened, and the file it belongs to."""

	def __init__(self, path: str | Path, shared_data: str = "") -> None:
		self.path = Path(path).absolute()
		#: Whether it can only be saved under another name
		self.installed = False
		#: What the file contained when it was opened or last saved
		self._text = ""
		try:
			self._text = read_text(self.path)
			self.profile = Profile.loads(self._text)
		except (OSError, ValueError, RecursionError, SCCProfileError) as exc:
			raise ProfileFileError(f"Cannot open {self.path}: {_reason(exc)}") from exc
		self.check_installed(shared_data)

	@property
	def name(self) -> str:
		"""What to call it."""
		return display_name(self.path)

	def check_installed(self, shared_data: str) -> None:
		"""Look again whether it is installed, now that the daemon gave this directory.

		An installed file stays one when the connection, and with it the
		directory, is lost.
		"""
		self.installed = self.installed or is_installed(self.path, shared_data)

	def save(self, shared_data: str = "") -> None:
		"""Write the profile back to its file.

		Refuses if another program changed the file since it was opened, because
		saving would undo that change.
		"""
		try:
			changed = read_text(self.path) != self._text
		except FileNotFoundError:
			changed = False
		except (OSError, SCCProfileError):
			changed = True
		if changed:
			raise ProfileFileError(
				f"{self.path} was changed by another program. Open it again, or save this one under another name."
			)
		self._write(self.path, shared_data)

	def write_trial(self, ours: bool = False) -> Path | None:
		"""Write a copy to `trial_path` for trying out changes that are not saved.

		Unless the copy there is `ours`, another program left it, maybe with
		changes that were never saved. Then it is renamed, and its new path
		returned. One that is the same as the profile is not worth keeping.
		"""
		path, kept = self.trial_path, None
		try:
			path.parent.mkdir(parents=True, exist_ok=True)
			if not ours and path.is_file() and path.read_bytes() != self.path.read_bytes():
				names = (path.with_name(f"{path.name}.old{n or ''}") for n in itertools.count())
				kept = next(p for p in names if not os.path.lexists(p))
				path.rename(kept)
			self.profile.save(path)
		except (OSError, ValueError, SCCProfileError) as exc:
			raise ProfileFileError(f"Cannot write {path}: {_reason(exc)}") from exc
		return kept

	@property
	def trial_path(self) -> Path:
		"""Where the copy for trying out changes goes.

		It is beside the profile, or among the user's profiles if this one came
		with the program.
		"""
		directory = user_dir() if self.installed else self.path.parent
		return directory / (self.path.name + TRIAL_SUFFIX)

	def save_as(self, name: str, replace: bool = False, shared_data: str = "") -> None:
		"""Write the profile to the user's profiles, and go on with that file."""
		path = user_path(name)
		if not replace and os.path.lexists(path):
			raise ProfileFileError(f"There already is a profile called “{display_name(path)}”.")
		try:
			path.parent.mkdir(parents=True, exist_ok=True)
		except OSError as exc:
			raise ProfileFileError(f"Cannot create {path.parent}: {_reason(exc)}") from exc
		self._write(path, shared_data)

	def _write(self, path: Path, shared_data: str) -> None:
		if (self.installed and path == self.path) or is_installed(path, shared_data):
			raise ProfileFileError("This profile came with the program and is not changed. Save it under another name.")
		try:
			# Writes a new file and then puts it in the place of the old one
			self.profile.save(path)
			self._text = read_text(path)
		except (OSError, ValueError, SCCProfileError) as exc:
			raise ProfileFileError(f"Cannot save {path}: {_reason(exc)}") from exc
		self.path = path
		self.installed = False


def _can_send(name: str) -> bool:
	"""Whether the daemon can be told this name: UTF-8, on one line."""
	try:
		name.encode("utf-8")
	except UnicodeEncodeError:
		return False
	return "\n" not in name and "\r" not in name


def _reason(exc: BaseException) -> str:
	"""An error without the path and number that an OSError would add."""
	return (isinstance(exc, OSError) and exc.strerror) or str(exc)
