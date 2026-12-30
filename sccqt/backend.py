# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""What the window shows and what its buttons do.

The QML files only read properties of these objects and call their slots.

Clean-room: written from `docs/protocol.md`, `docs/profile-file.md` and
`docs/qt-interface-notes.md`, with no reference to the implementation in
`scc_cc`.
"""

import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QFileSystemWatcher, QObject, QTimer, QUrl, Signal, Slot

from sccprofile import INPUT_KEYS, Binding, Profile

from .client import ControllerInfo, DaemonClient
from .config import ConfigError, change_config, read_config
from .editing import OUTPUTS, Draft, History, binding_text, keys_text, read_input
from .live import Live
from .looks import CONTROLLER_NAMES, PART_OF, Look, chosen_icons, find_icon, read_look
from .profiles import (
	TRIAL_SUFFIX,
	ProfileEntry,
	ProfileFile,
	ProfileFileError,
	config_dir,
	display_name,
	installed_dirs,
	list_profiles,
	user_dir,
	user_path,
)
from .words import NOTHING, describe_binding


def _url(path: str) -> str:
	"""The address of a file, for the QML files."""
	return bytes(QUrl.fromLocalFile(path).toEncoded().data()).decode() if path else ""


class Controller(QObject):
	"""One connected controller."""

	profileChanged = Signal()
	iconChanged = Signal()
	warningChanged = Signal()

	def __init__(self, info: ControllerInfo, parent: QObject) -> None:
		super().__init__(parent)
		self.info = info
		self._profile = ""
		self._icon = ""
		self._conflict = ""
		self._dismissed = False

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

	@Property(str, notify=iconChanged)
	def icon(self) -> str:
		"""The address of its icon, or nothing."""
		return self._icon

	def set_icon(self, path: str) -> None:
		"""Show another icon."""
		if _url(path) != self._icon:
			self._icon = _url(path)
			self.iconChanged.emit()

	def set_profile(self, path: str) -> None:
		"""Take note of the profile the daemon reported."""
		if path != self._profile:
			self._profile = path
			self.profileChanged.emit()

	@Property(str, notify=warningChanged)
	def conflict(self) -> str:
		"""The other program that acts on it too, or nothing if there is none to warn about."""
		return "" if self._dismissed else self._conflict

	@Slot()
	def dismissConflict(self) -> None:
		"""Do not warn about this conflict again. The next one is shown."""
		self._dismissed = True
		self.warningChanged.emit()

	def set_conflict(self, program: str) -> None:
		"""Take note of the conflict the daemon reported, or that there is none."""
		if program != self._conflict:
			self._conflict, self._dismissed = program, False
			self.warningChanged.emit()


class Editor(QObject):
	"""The binding in the open dialog. The profile changes only with `Backend.applyEdit`."""

	changed = Signal()

	def __init__(self, key: str, look: Look, value: Any, parent: QObject) -> None:
		super().__init__(parent)
		self.key = key
		self.draft = Draft(value)
		self._label = look.label(key)
		self._now = _summary(value)
		self._reading = self.draft.read()
		self._outputs_file = str(look.images / "buttons.svg") if look.images else ""

	def _update(self) -> None:
		self._reading = self.draft.read()
		self.changed.emit()

	@Property(str, constant=True)
	def label(self) -> str:
		return self._label

	@Property(str, constant=True)
	def now(self) -> str:
		"""What the input does before any change."""
		return self._now

	@Property(bool, constant=True)
	def isButton(self) -> bool:
		"""Whether keys and buttons can be chosen for it."""
		return self.key not in INPUT_KEYS

	@Property(str, constant=True)
	def outputsPicture(self) -> str:
		"""The picture to choose a gamepad or mouse button on."""
		return self._outputs_file

	@Property(str, notify=changed)
	def text(self) -> str:
		return self.draft.text

	@Property(str, notify=changed)
	def name(self) -> str:
		return self.draft.name

	@Property(bool, notify=changed)
	def isJson(self) -> bool:
		return self.draft.is_json

	@Property(bool, notify=changed)
	def isKeys(self) -> bool:
		"""Whether the page for keys and buttons can show what it is."""
		return self.draft.is_keys()

	@Property("QStringList", notify=changed)
	def outputs(self) -> list[str]:
		"""The parts of the picture that are chosen now."""
		return self.draft.outputs()

	@Property(str, notify=changed)
	def words(self) -> str:
		"""What the text means, or nothing if it has mistakes."""
		return "" if self._reading.error else describe_binding_or_raw(self._reading.value)

	@Property(str, notify=changed)
	def error(self) -> str:
		return self._reading.error

	@Property(str, notify=changed)
	def warning(self) -> str:
		return self._reading.warning

	@Slot(str)
	def setText(self, text: str) -> None:
		"""Take over what was typed."""
		self.draft.set_text(text)
		self._update()

	@Slot(str)
	def setName(self, name: str) -> None:
		"""Take over the name that was typed."""
		self.draft.name = name
		self._update()

	@Slot(str)
	def choose(self, output: str) -> None:
		"""Choose a part of the picture. Choosing what is chosen changes nothing."""
		if output in OUTPUTS and self.draft.outputs() != [output]:
			self.draft.choose(OUTPUTS[output])
			self._update()

	@Slot("QVariantList", result=bool)
	def grab(self, scan_codes: list[int]) -> bool:
		"""Choose the keys that were pressed together, by the codes Qt gives.

		On X11 and Wayland these are 8 more than the kernel's.
		"""
		text = keys_text([int(code) - 8 for code in scan_codes])
		if text:
			self.draft.choose(text)
			self._update()
		return bool(text)

	@Slot()
	def clear(self) -> None:
		"""Have the input do nothing."""
		if self.draft.text.strip():
			self.draft.choose("")
		self.draft.name = ""
		self._update()


def describe_binding_or_raw(value: Any) -> str:
	"""What a binding does. Something that is not a binding is shown as it is."""
	return describe_binding(value) if value is None or isinstance(value, Binding) else binding_text(value)


def _summary(value: Any) -> str:
	words = describe_binding_or_raw(value)
	name = value.name if isinstance(value, Binding) else None
	return f"{name}: {words}" if name else words


class Backend(QObject):
	"""Everything the window needs."""

	statusChanged = Signal()
	daemonErrorsChanged = Signal()
	controllersChanged = Signal()
	currentChanged = Signal()
	profilesChanged = Signal()
	openedChanged = Signal()
	lookChanged = Signal()
	bindingsChanged = Signal()
	usageChanged = Signal()
	editorChanged = Signal()
	noticeChanged = Signal()
	sniffingChanged = Signal()
	pressedChanged = Signal()
	dotsChanged = Signal()
	#: No controller uses a trial copy any more, so the program can end
	left = Signal()

	def __init__(self, client: DaemonClient, parent: QObject | None = None) -> None:
		super().__init__(parent)
		self._client = client
		self._controllers: list[Controller] = []
		self._current: Controller | None = None
		self._profiles: list[ProfileEntry] = []
		self._file: ProfileFile | None = None
		self._history = History(Profile())
		self._look = read_look()
		self._look_of: ControllerInfo | None = None
		self._editor: Editor | None = None
		self._notice = ""
		#: The profile that was last seen on the chosen controller, and which one
		self._followed: tuple[str, str] | None = None
		#: The path last asked for each controller, until the daemon answers
		self._asked: dict[str, str] = {}
		self._pending = 0
		#: The copy with changes that are not saved, if it was written
		self._trial: Path | None = None
		self._trying = False
		self._leaving = False
		#: Whether the daemon tells programs what is used on a controller
		self._sniffing = read_config().get("enable_sniffing") is True
		self._watches = False
		#: What the daemon was asked to observe: the controller and the sources
		self._observed: tuple[ControllerInfo, list[str]] | None = None
		self._live = Live(self._look)
		self._pressed: list[str] = []
		self._touched: list[str] = []
		self._dots: dict[str, list[float]] = {}
		self._live_timer = QTimer(self, singleShot=True, interval=12)
		self._live_timer.timeout.connect(self._show_live)

		client.connectedChanged.connect(self.statusChanged)
		client.errorsChanged.connect(self.daemonErrorsChanged)
		client.controllersChanged.connect(self._update_controllers)
		client.profilesChanged.connect(self._update_controller_profiles)
		client.conflictsChanged.connect(self._update_conflicts)
		client.sharedDataChanged.connect(self._update_shared_data)
		client.connectedChanged.connect(self._on_connection)
		client.reconfigured.connect(self._on_reconfigured)
		client.inputUsed.connect(self._on_input)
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

	@Property(QObject, notify=currentChanged)
	def current(self) -> Controller | None:
		"""The controller that is shown, or null."""
		return self._current

	@Slot(str)
	def selectController(self, controller_id: str) -> None:
		"""Show another controller, and open the profile it uses."""
		self._set_current(next((c for c in self._controllers if c.info.id == controller_id), None))

	def _set_current(self, controller: Controller | None) -> None:
		if controller is not self._current:
			self._current = controller
			self._followed = None
			self.currentChanged.emit()
			self._update_look()
			self._observe()
			self._follow()

	def _update_controllers(self) -> None:
		# Keep the objects of controllers that stay, so that an open page of one
		# of them is not disturbed when another comes or goes
		known = {c.info: c for c in self._controllers}
		current = [known.pop(info, None) or Controller(info, self) for info in self._client.controllers]
		if current == self._controllers:
			return
		self._controllers = current
		self._update_controller_profiles()
		self._update_icons()
		self._update_conflicts()
		self.controllersChanged.emit()
		if self._current not in current:
			self._set_current(current[0] if current else None)
		for gone in known.values():
			gone.deleteLater()

	def _update_icons(self) -> None:
		"""Read which icons were chosen. A controller that has none gets one that is free."""
		chosen = chosen_icons(read_config())
		taken = {chosen[c.info.id] for c in self._controllers if c.info.id in chosen}
		for controller in self._controllers:
			name = chosen.get(controller.info.id, "")
			path = find_icon(name, controller.info.type, config_dir(), self._client.shared_data, frozenset(taken))
			taken.add(os.path.basename(path))
			controller.set_icon(path)

	def _update_controller_profiles(self) -> None:
		for controller in self._controllers:
			controller.set_profile(self._client.profiles.get(controller.info.id, ""))
		self._follow()

	def _update_conflicts(self) -> None:
		for controller in self._controllers:
			controller.set_conflict(self._client.conflicts.get(controller.info.id, ""))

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
		self._update_icons()
		if self._client.shared_data:
			self._update_look()
		if self._file:
			self._file.check_installed(self._client.shared_data)
			self.openedChanged.emit()

	@Slot(str)
	def chooseProfile(self, target: str) -> None:
		"""Have the chosen controller use a profile. It opens when the daemon says so."""
		if self._current:
			self._ask(self._current, target, f"Cannot use “{display_name(target)}”")

	def _ask(self, controller: Controller, target: str, problem: str) -> None:
		"""Have a controller load a profile, even if it is the one it has."""
		controller_id = controller.info.id
		self._asked[controller_id] = target
		self._pending += 1

		def done(ok: bool, reason: str) -> None:
			self._pending -= 1
			if self._asked.get(controller_id) == target:
				del self._asked[controller_id]
			if ok and not self._pending:
				self._set_notice("" if self._notice.startswith("Cannot") else self._notice)
			elif not ok:
				self._set_notice(f"{problem}: {reason}")
			if not self._pending:
				self._settled()

		self._client.request(f"Profile: {target}", done, controller=controller_id)

	def _follow(self) -> None:
		"""Open the profile of the chosen controller, when that is another one now."""
		self.usageChanged.emit()
		if self._current is None or not self._current.profilePath:
			return
		path = self._current.profilePath
		if self._followed == (self._current.info.id, path):
			return
		self._followed = (self._current.info.id, path)
		if self._file and path in (str(self._file.path), str(self._file.trial_path)):
			if self._history.modified and path == str(self._file.path) and not self._asked.get(self._current.info.id):
				self._sync()  # it came back, and does not have the changes yet
			return
		if self._history.modified:
			return  # never lose changes; `usage` tells the user
		is_trial = path.endswith(TRIAL_SUFFIX)
		self.openPath(self._real_path(path))
		if is_trial and self._file:
			self._set_notice(
				f"The controller is trying out changes to “{self._file.name}” that were never saved and are not "
				"shown here. To go back, choose the profile again."
			)

	def _real_path(self, path: str) -> str:
		"""The profile that a trial copy belongs to."""
		if not path.endswith(TRIAL_SUFFIX):
			return path
		path = path.removesuffix(TRIAL_SUFFIX)
		if os.path.exists(path):
			return path
		return next((e.path for e in self._profiles if e.name == display_name(path)), path)

	@Property(str, notify=usageChanged)
	def usage(self) -> str:
		"""What to know if the opened profile is not the one in use, or nothing."""
		if self._file is None or self._current is None or not self._current.profilePath:
			return ""
		if self._current in self._users():
			return ""
		return f"The controller is using “{self._current.profileName}”, not this profile."

	@Property(str, notify=usageChanged)
	def pathInUse(self) -> str:
		"""The profile that the chosen controller uses, with or without changes on trial."""
		if self._current is None:
			return ""
		if self._current in self._users():
			return str(self._file.path)
		return self._real_path(self._current.profilePath)

	# -- the opened profile ----------------------------------------------

	@Property("QVariant", notify=openedChanged)
	def opened(self) -> dict[str, Any] | None:
		"""The opened profile, or null."""
		if self._file is None:
			return None
		return {
			"name": self._file.name,
			"path": str(self._file.path),
			"installed": self._file.installed,
			"modified": self._history.modified,
			"canUndo": self._history.can_undo,
			"canRedo": self._history.can_redo,
		}

	@Slot(str)
	def openPath(self, path: str) -> None:
		"""Open a profile file. If that fails, the one that was open stays."""
		try:
			file = ProfileFile(path, self._client.shared_data)
		except ProfileFileError as exc:
			self._set_notice(str(exc))
			return
		self._stop_trying()
		self._file = file
		self._history = History(file.profile)
		self._set_notice("")
		self.cancelEdit()
		self._profile_changed()

	@Slot(QUrl)
	def openUrl(self, url: QUrl) -> None:
		"""Open the file chosen in a file dialog."""
		if url.isLocalFile():
			self.openPath(url.toLocalFile())
		else:
			self._set_notice("Only files on this computer can be opened.")

	@Slot()
	def openInUse(self) -> None:
		"""Open the profile that the chosen controller uses."""
		if self._current:
			self.openPath(self._real_path(self._current.profilePath))

	@Slot()
	def discard(self) -> None:
		"""Drop the changes that are not saved."""
		if self._file and self._history.modified:
			changed = self._file
			self.openPath(str(changed.path))
			if self._file is changed:  # the file cannot be read any more
				self._stop_trying()
				self._file, self._history = None, History(Profile())
				self._profile_changed()

	@Slot(result=bool)
	def save(self) -> bool:
		"""Save the opened profile to its file, and have it used."""
		if self._file is None:
			return False
		try:
			self._file.save(self._client.shared_data)
		except ProfileFileError as exc:
			self._set_notice(str(exc))
			return False
		self._saved(self._users())
		return True

	@Slot(str, bool, result=str)
	def saveAs(self, name: str, replace: bool) -> str:
		"""Save among the user's profiles. Returns what went wrong, if anything."""
		if self._file is None:
			return "No profile is open."
		users = self._users()
		try:
			self._file.save_as(name, replace, self._client.shared_data)
		except ProfileFileError as exc:
			return str(exc)
		self._saved(users)
		return ""

	@Slot(str, result=bool)
	def nameTaken(self, name: str) -> bool:
		"""Whether saving under this name would replace a profile."""
		try:
			return os.path.lexists(user_path(name))
		except ProfileFileError:
			return False

	def _saved(self, users: list[Controller]) -> None:
		self._history.saved()
		self.refreshProfiles()
		self._set_notice(f"Saved {self._file.path}")
		# The daemon only reads a file again when it is told to. Any other
		# controller that uses this file, under its name before or after, too.
		self._trying = False
		for controller in {*users, *self._users()}:
			self._ask(controller, str(self._file.path), "Saved, but the controller cannot use it")
		self._profile_changed()
		if not self._pending:
			self._settled()

	# -- trying out changes ----------------------------------------------

	def _used_path(self, controller: Controller) -> str:
		return self._asked.get(controller.info.id) or controller.profilePath

	def _users(self) -> list[Controller]:
		"""The controllers that use the opened profile, or the trial copy of it."""
		if self._file is None:
			return []
		paths = {str(self._file.path), str(self._file.trial_path)} | ({str(self._trial)} if self._trial else set())
		return [c for c in self._controllers if self._used_path(c) in paths]

	def _sync(self) -> None:
		"""Have the controllers that use the opened profile do what the window shows."""
		users = self._users()
		if not users or not self._history.modified:
			self._stop_trying()
			return
		try:
			kept = self._file.write_trial(ours=self._trial == self._file.trial_path)
		except ProfileFileError as exc:
			self._set_notice(str(exc))
			return
		if kept:
			self._set_notice(f"Changes that were never saved were found, and kept in {kept}")
		self._trial = self._file.trial_path
		self._trying = True
		for controller in users:
			self._ask(controller, str(self._trial), "Cannot try out the changes")

	def _stop_trying(self) -> None:
		"""Have the controllers go back to the profile as it is in its file."""
		self._trying = False
		if self._trial:
			for controller in self._controllers:
				if self._used_path(controller) == str(self._trial):
					self._ask(controller, str(self._file.path), "Cannot go back to the saved profile")
		if not self._pending:
			self._settled()

	def _settled(self) -> None:
		"""Everything that was asked has been answered."""
		if not self._trying and self._trial:
			self._trial.unlink(missing_ok=True)
			self._trial = None
		if self._leaving:
			self._leaving = False
			self.left.emit()

	@Slot()
	def leave(self) -> None:
		"""Get ready for the end of the program, and emit `left`."""
		self._leaving = True
		self._stop_trying()

	# -- the inputs ------------------------------------------------------

	def _update_look(self) -> None:
		"""Show the chosen controller. The last one stays when it is gone."""
		if self._current:
			self._look_of = self._current.info
		info = self._look_of
		look = read_look(*((info.config_file, info.flags) if info else ("", 0)), self._client.shared_data)
		if look != self._look:
			self._look = look
			self.lookChanged.emit()
			self._observe()
			self.bindingsChanged.emit()

	def _profile_changed(self) -> None:
		self.openedChanged.emit()
		self.bindingsChanged.emit()
		self.usageChanged.emit()

	@Property("QVariantMap", notify=lookChanged)
	def look(self) -> dict[str, Any]:
		"""The picture, and which inputs to show in each place around it."""

		def describe(key: str, does: str = "") -> dict[str, Any]:
			return {
				"key": key,
				"label": self._look.label(key),
				"icon": _url(self._look.icon(key)),
				"part": PART_OF.get(key, key),
				"does": does,
				"inside": [describe(k, d) for k, d in self._look.inside(key).items()],
			}

		return {
			"picture": self._look.picture,
			"images": self._look.button_images(),
			**{place: [describe(k) for k in keys] for place, keys in self._look.places().items()},
		}

	@Property("QVariantMap", notify=bindingsChanged)
	def bindings(self) -> dict[str, dict[str, str]]:
		"""What each input does: its name if it has one, in words, and its text."""
		if self._file is None:
			return {}
		found = {}
		for key in self._look.inputs:
			value = read_input(self._file.profile, key)
			words = describe_binding_or_raw(value)
			name = value.name if isinstance(value, Binding) and value.name else ""
			found[key] = {
				"name": name,
				"words": words,
				"text": binding_text(value),
				"isSet": bool(name) or words != NOTHING,
			}
		return found

	@Slot(str, result=str)
	def inputOfPart(self, part: str) -> str:
		"""The input that a part of the picture is for, or nothing."""
		part = {"LTRIG": "LT", "RTRIG": "RT"}.get(part, part)
		key = next((k for k, p in PART_OF.items() if p == part), part)
		return key if key in self._look.inputs else ""

	@Slot(str, result=str)
	def outputOfPart(self, part: str) -> str:
		"""The same name if this part of `buttons.svg` can be chosen, or nothing."""
		# The directions of the sticks lie on the sticks themselves
		part = {"LSTICK": "THUMBL", "RSTICK": "THUMBR"}.get(part.split("_")[0], part)
		return part if part in OUTPUTS else ""

	# -- editing ---------------------------------------------------------

	@Property(QObject, notify=editorChanged)
	def editor(self) -> Editor | None:
		"""The binding that is being edited, or null."""
		return self._editor

	@Slot(str)
	def edit(self, key: str) -> None:
		"""Start editing what an input does."""
		if self._file and key:
			self._set_editor(Editor(key, self._look, read_input(self._file.profile, key), self))

	@Slot(result=bool)
	def applyEdit(self) -> bool:
		"""Take over the edited binding. Refuses if it has mistakes."""
		if self._editor is None:
			return False
		reading = self._editor.draft.read()
		if reading.error:
			return False
		if self._editor.draft.changed:
			self._history.change(self._editor.key, reading.value)
			self._profile_changed()
			self._sync()
		self._set_editor(None)
		return True

	@Slot()
	def cancelEdit(self) -> None:
		"""Leave the binding as it is."""
		self._set_editor(None)

	def _set_editor(self, editor: Editor | None) -> None:
		old, self._editor = self._editor, editor
		if old is not editor:
			self.editorChanged.emit()
			if old:
				old.deleteLater()

	@Slot()
	def undo(self) -> None:
		"""Take back the last change."""
		if self._history.can_undo:
			self._history.undo()
			self._profile_changed()
			self._sync()

	@Slot()
	def redo(self) -> None:
		"""Make again the change that was taken back last."""
		if self._history.can_redo:
			self._history.redo()
			self._profile_changed()
			self._sync()

	# -- showing what is used ---------------------------------------------

	@Property(bool, notify=sniffingChanged)
	def sniffing(self) -> bool:
		"""Whether the setting is on that lets programs see the user's input."""
		return self._sniffing

	@Slot(bool)
	def setSniffing(self, on: bool) -> None:
		"""Change that setting."""
		try:
			change_config(enable_sniffing=on)
		except ConfigError as exc:
			self._set_notice(str(exc))
			return
		self._sniffing = on
		self.sniffingChanged.emit()
		if not on:
			self._observe()

		def done(ok: bool, reason: str) -> None:
			if not ok:
				self._set_notice(f"The daemon could not read the settings again: {reason}")
			self._read_sniffing()

		if self._client.connected:
			self._client.request("Reconfigure.", done)

	@Property("QStringList", notify=pressedChanged)
	def pressed(self) -> list[str]:
		"""The buttons and triggers that are pressed now."""
		return self._pressed

	@Property("QStringList", notify=pressedChanged)
	def touched(self) -> list[str]:
		"""The sticks, pads and sensors that are touched or moved now."""
		return self._touched

	@Property("QVariantMap", notify=dotsChanged)
	def dots(self) -> dict[str, list[float]]:
		"""Where each stick or pad is touched or moved to, from -1 to 1."""
		return self._dots

	@Slot(bool)
	def watch(self, on: bool) -> None:
		"""Say whether the picture can be seen. Nothing is observed without need."""
		self._watches = on
		self._observe()

	def _on_connection(self) -> None:
		self._observed = None  # the daemon forgets it with the connection
		self._set_live(Live(self._look))
		self._read_sniffing()

	def _on_reconfigured(self) -> None:
		self._update_icons()
		self._read_sniffing()

	def _read_sniffing(self) -> None:
		on = read_config().get("enable_sniffing") is True
		if on != self._sniffing:
			self._sniffing = on
			self.sniffingChanged.emit()
		self._observe()

	def _observe(self) -> None:
		"""Have the daemon send what is used on the chosen controller, or stop that."""
		live = Live(self._look)
		wanted = None
		if self._watches and self._sniffing and self._current and self._client.connected:
			wanted = (self._current.info, live.sources)
		if wanted == self._observed:
			return
		if self._observed:
			self._client.request("Unlock.")
		self._observed = wanted
		self._set_live(live)
		if wanted is None:
			return

		def done(ok: bool, reason: str) -> None:
			if not ok and self._observed is wanted and self._client.connected:
				self._set_notice(f"Cannot show what you press: {reason}")

		self._client.request("Observe: " + " ".join(live.sources), done, controller=wanted[0].id)

	def _set_live(self, live: Live) -> None:
		self._live = live
		self._show_live()

	def _on_input(self, controller_id: str, source: str, values: list[int]) -> None:
		if self._observed and self._observed[0].id == controller_id:
			self._live.event(source, values)
			# Movements come faster than the screen can show them
			if not self._live_timer.isActive():
				self._live_timer.start()

	def _show_live(self) -> None:
		pressed, touched = sorted(self._live.pressed), sorted(self._live.touched)
		if (pressed, touched) != (self._pressed, self._touched):
			self._pressed, self._touched = pressed, touched
			self.pressedChanged.emit()
		dots = {key: list(position) for key, position in self._live.dots.items()}
		if dots != self._dots:
			self._dots = dots
			self.dotsChanged.emit()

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
