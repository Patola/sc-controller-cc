# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""What the window shows and what its buttons do.

The QML files only read properties of these objects and call their slots.

Clean-room: written from `docs/protocol.md` and `docs/profile-file.md`, with no
reference to the implementation in `scc_cc`.
"""

import os
from typing import Any

from PySide6.QtCore import Property, QFileSystemWatcher, QObject, QUrl, Signal, Slot

from .client import ControllerInfo, DaemonClient
from .profiles import (
	ProfileEntry,
	ProfileFile,
	ProfileFileError,
	display_name,
	installed_dirs,
	list_profiles,
	user_dir,
	user_path,
)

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


class Controller(QObject):
	"""One connected controller."""

	profileChanged = Signal()

	def __init__(self, info: ControllerInfo, parent: QObject) -> None:
		super().__init__(parent)
		self.info = info
		self._profile = ""

	@Property(str, constant=True)
	def controllerId(self) -> str:
		return self.info.id

	@Property(str, constant=True)
	def name(self) -> str:
		return CONTROLLER_NAMES.get(self.info.type, self.info.type)

	@Property(str, notify=profileChanged)
	def profilePath(self) -> str:
		return self._profile

	@Property(str, notify=profileChanged)
	def profileName(self) -> str:
		return display_name(self._profile)

	def set_profile(self, path: str) -> None:
		"""Take note of the profile the daemon reported."""
		if path != self._profile:
			self._profile = path
			self.profileChanged.emit()


class Backend(QObject):
	"""Everything the window needs."""

	statusChanged = Signal()
	daemonErrorsChanged = Signal()
	controllersChanged = Signal()
	profilesChanged = Signal()
	openedChanged = Signal()
	noticeChanged = Signal()

	def __init__(self, client: DaemonClient, parent: QObject | None = None) -> None:
		super().__init__(parent)
		self._client = client
		self._controllers: list[Controller] = []
		self._profiles: list[ProfileEntry] = []
		self._file: ProfileFile | None = None
		self._notice = ""

		client.connectedChanged.connect(self.statusChanged)
		client.errorsChanged.connect(self.daemonErrorsChanged)
		client.controllersChanged.connect(self._update_controllers)
		client.profilesChanged.connect(self._update_controller_profiles)
		client.sharedDataChanged.connect(self._update_shared_data)
		self._watcher = QFileSystemWatcher(self)
		self._watcher.directoryChanged.connect(self.refreshProfiles)
		self.refreshProfiles()

	# -- the daemon ------------------------------------------------------

	@Property(bool, notify=statusChanged)
	def connected(self) -> bool:
		return self._client.connected

	@Property(str, notify=statusChanged)
	def status(self) -> str:
		if self._client.connected:
			return f"Connected to the daemon, version {self._client.version}"
		return self._client.problem or "Connecting to the daemon…"

	@Property("QStringList", notify=daemonErrorsChanged)
	def daemonErrors(self) -> list[str]:
		return self._client.errors

	@Property("QVariantList", notify=controllersChanged)
	def controllers(self) -> list[Controller]:
		return self._controllers

	def _update_controllers(self) -> None:
		# Keep the objects of controllers that stay, so that an open page of one
		# of them is not disturbed when another comes or goes
		known = {c.info: c for c in self._controllers}
		current = [known.pop(info, None) or Controller(info, self) for info in self._client.controllers]
		if current == self._controllers:
			return
		self._controllers = current
		self._update_controller_profiles()
		self.controllersChanged.emit()
		for gone in known.values():
			gone.deleteLater()

	def _update_controller_profiles(self) -> None:
		for controller in self._controllers:
			controller.set_profile(self._client.profiles.get(controller.info.id, ""))

	# -- profiles --------------------------------------------------------

	@Property("QVariantList", notify=profilesChanged)
	def profiles(self) -> list[dict[str, Any]]:
		return [
			{"path": e.path, "target": e.target, "label": f"{e.name} (installed)" if e.installed else e.name}
			for e in self._profiles
		]

	@Slot()
	def refreshProfiles(self) -> None:
		"""Read the list of profiles again."""
		shared_data = self._client.shared_data
		wanted = {str(d) for d in (user_dir(), *installed_dirs(shared_data))}
		watched = set(self._watcher.directories())
		for directory in watched - wanted:
			self._watcher.removePath(directory)
		for directory in wanted - watched:
			if os.path.isdir(directory):
				self._watcher.addPath(directory)
		found = list_profiles(shared_data)
		if found != self._profiles:
			self._profiles = found
			self.profilesChanged.emit()

	def _update_shared_data(self) -> None:
		self.refreshProfiles()
		if self._file:
			self._file.check_installed(self._client.shared_data)
			self.openedChanged.emit()

	@Slot(str, str)
	def chooseProfile(self, controller_id: str, target: str) -> None:
		"""Have a controller use a profile. The daemon's message updates the window."""

		def done(ok: bool, reason: str) -> None:
			self._set_notice("" if ok else f"Cannot use “{display_name(target)}”: {reason}")

		self._client.request(f"Profile: {target}", done, controller=controller_id)

	# -- the opened profile ----------------------------------------------

	@Property("QVariant", notify=openedChanged)
	def opened(self) -> dict[str, Any] | None:
		"""The opened profile, or null."""
		if self._file is None:
			return None
		profile = self._file.profile
		description = profile.description or ""
		return {
			"name": self._file.name,
			"path": str(self._file.path),
			"installed": self._file.installed,
			"description": description if isinstance(description, str) else "\n".join(map(str, description)),
			"buttons": len(profile.buttons or {}),
			"inputs": len(profile.inputs),
			"menus": len(profile.menus or {}),
		}

	@Slot(str)
	def openPath(self, path: str) -> None:
		"""Open a profile file. If that fails, the one that was open stays."""
		try:
			self._file = ProfileFile(path, self._client.shared_data)
		except ProfileFileError as exc:
			self._set_notice(str(exc))
			return
		self._set_notice("")
		self.openedChanged.emit()

	@Slot(QUrl)
	def openUrl(self, url: QUrl) -> None:
		"""Open the file chosen in a file dialog."""
		if url.isLocalFile():
			self.openPath(url.toLocalFile())
		else:
			self._set_notice("Only files on this computer can be opened.")

	@Slot()
	def save(self) -> None:
		"""Save the opened profile to its file."""
		if self._file is None:
			return
		try:
			self._file.save(self._client.shared_data)
		except ProfileFileError as exc:
			self._set_notice(str(exc))
			return
		self._saved()

	@Slot(str, bool, result=str)
	def saveAs(self, name: str, replace: bool) -> str:
		"""Save among the user's profiles. Returns what went wrong, if anything."""
		if self._file is None:
			return "No profile is open."
		try:
			self._file.save_as(name, replace, self._client.shared_data)
		except ProfileFileError as exc:
			return str(exc)
		self._saved()
		return ""

	@Slot(str, result=bool)
	def nameTaken(self, name: str) -> bool:
		"""Whether saving under this name would replace a profile."""
		try:
			return os.path.lexists(user_path(name))
		except ProfileFileError:
			return False

	def _saved(self) -> None:
		self.refreshProfiles()
		self.openedChanged.emit()
		self._set_notice(f"Saved {self._file.path}")

	# -- messages to the user --------------------------------------------

	@Property(str, notify=noticeChanged)
	def notice(self) -> str:
		"""The result of the last action, if there is something to say."""
		return self._notice

	@Slot()
	def dismissNotice(self) -> None:
		"""Take the message away."""
		self._set_notice("")

	def _set_notice(self, text: str) -> None:
		if text != self._notice:
			self._notice = text
			self.noticeChanged.emit()
