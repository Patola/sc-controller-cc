# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The connection to the daemon.

Clean-room: written from `docs/protocol.md`, with no reference to the
implementation in `scc_cc`.
"""

import logging
import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalSocket

from sccprofile import CONTROLLER_BUTTONS, TOUCH_SENSORS

log = logging.getLogger(__name__)

#: Called with whether a command succeeded, and the reason if it failed. For
#: `State.`, the text is the state.
Done = Callable[[bool, str], None]

#: The last version with the problems listed at the end of the document.
LAST_OLD_VERSION = (0, 6, 1, 4)
#: The names `Observe:` takes. Older daemons drop the client for any other.
SOURCES = frozenset({
	"STICK", "LSTICK", "RSTICK", "LEFT", "RIGHT", "CPAD", "DPAD", "LT", "RT", *CONTROLLER_BUTTONS, *TOUCH_SENSORS,
})  # fmt: skip


@dataclass(frozen=True)
class ControllerInfo:
	"""One line of the list of controllers."""

	id: str
	type: str
	flags: int
	config_file: str


@dataclass
class _Request:
	"""Commands sent one after the other, up to the first that fails."""

	commands: deque[str]
	done: Done | None
	sent: str = ""
	#: Why a `Led:` failed, while waiting for the reply to what followed it
	led_error: str | None = None


class DaemonClient(QObject):
	"""Connects to the daemon, and again whenever the connection is lost.

	Only one command at a time is on its way, so a reply always belongs to it,
	and `Controller:` cannot fail with the command that depends on it already
	sent. Nothing here waits: results arrive through signals and `Done`.
	"""

	connectedChanged = Signal()
	controllersChanged = Signal()
	profilesChanged = Signal()
	errorsChanged = Signal()
	conflictsChanged = Signal()
	sharedDataChanged = Signal()
	#: The configuration file was changed
	reconfigured = Signal()
	#: Something was used on a controller: its id, the source and the numbers
	inputUsed = Signal(str, str, object)

	def __init__(
		self, path: str | Path, parent: QObject | None = None, retry_ms: int = 2000, reply_ms: int = 10000
	) -> None:
		super().__init__(parent)
		self.path = str(path)
		self.connected = False
		#: Why there is no connection
		self.problem = ""
		self.version = ""
		self.controllers: list[ControllerInfo] = []
		#: Path of the profile of each controller, by id. May have controllers
		#: that are not in the list, since the order of messages is not fixed.
		self.profiles: dict[str, str] = {}
		self.errors: list[str] = []
		#: The other program that acts on a controller too, by the controller's id
		self.conflicts: dict[str, str] = {}
		#: The directory of the files installed with the daemon, or nothing if it
		#: did not say. Another daemon may use another one, so it is not kept.
		self.shared_data = ""

		self._greeted = False
		self._new_list: list[ControllerInfo] = []
		self._queue: deque[_Request] = deque()
		self._request: _Request | None = None

		self._socket = QLocalSocket(self)
		self._socket.readyRead.connect(self._read)
		self._socket.errorOccurred.connect(self._on_socket_error)
		self._socket.disconnected.connect(self._on_disconnected)
		self._retry = QTimer(self, singleShot=True, interval=retry_ms)
		self._retry.timeout.connect(self.start)
		self._reply = QTimer(self, singleShot=True, interval=reply_ms)
		self._reply.timeout.connect(lambda: self._lost("The daemon does not answer."))

	# -- connection ------------------------------------------------------

	def start(self) -> None:
		"""Connect, and keep trying for as long as that fails."""
		self._retry.stop()
		self._greeted = False
		self._reply.start()
		self._socket.connectToServer(self.path)

	def stop(self) -> None:
		"""Disconnect for good."""
		self._lost("Disconnected.")
		self._retry.stop()

	def _on_socket_error(self, error: QLocalSocket.LocalSocketError) -> None:
		errors = QLocalSocket.LocalSocketError
		if error == errors.PeerClosedError:
			self._on_disconnected()
		elif error in (errors.ServerNotFoundError, errors.ConnectionRefusedError):
			# Refused means that the file is left over from an earlier daemon
			self._lost("The daemon is not running.")
		else:
			self._lost(f"Cannot connect to the daemon: {self._socket.errorString()}")

	def _on_disconnected(self) -> None:
		self._read()  # what arrived before the connection was closed
		self._lost("The connection to the daemon was lost.")

	def _lost(self, problem: str) -> None:
		if self._retry.isActive():
			return
		self._retry.start()
		self._reply.stop()
		self._socket.abort()

		if not self.connected and problem == self.problem:
			return  # one more attempt that failed like the last
		requests = [r for r in (self._request, *self._queue) if r]
		self._request = None
		self._queue.clear()
		self._new_list = []
		self.controllers, self.profiles, self.errors, self.conflicts = [], {}, [], {}
		self.version = self.shared_data = ""
		self.connected = False
		self.problem = problem
		self.connectedChanged.emit()
		self.controllersChanged.emit()
		self.profilesChanged.emit()
		self.errorsChanged.emit()
		self.conflictsChanged.emit()
		self.sharedDataChanged.emit()
		for request in requests:
			if request.done:
				request.done(False, problem)

	# -- commands --------------------------------------------------------

	def request(self, command: str, done: Done | None = None, controller: str | None = None) -> None:
		"""Send a command, to one controller if its id is given."""
		problem = self._refuse(command)
		if problem:
			if done:
				done(False, problem)
			return
		commands = deque([command])
		if controller is not None:
			commands.appendleft(f"Controller: {controller}")
		self._queue.append(_Request(commands, done))
		self._send_next()

	def _refuse(self, command: str) -> str:
		"""Why a command must not be sent, or nothing if it can be."""
		if not self.connected:
			return self.problem or "Not connected to the daemon."
		if "\n" in command or "\r" in command:
			return "A command cannot contain a line break."
		if self._is_old():
			name, _, args = command.partition(":")
			if name in ("State.", "Gesture"):
				return "This version of the daemon does not support that."
			unknown = [s for s in args.split() if s not in SOURCES]
			if name == "Observe" and unknown:
				return f"Unknown source: {unknown[0]}"
		return ""

	def _is_old(self) -> bool:
		"""Whether the daemon has the problems of v0.6.1.4 and before.

		A development version of these counts as old, and so does one that
		cannot be read, because the way around the problems is always safe.
		"""
		match = re.match(r"\d+(\.\d+)*", self.version)
		return not match or tuple(int(n) for n in match[0].split("."))[:4] <= LAST_OLD_VERSION

	def _send_next(self) -> None:
		if self._request or not self._queue:
			return
		self._request = self._queue.popleft()
		self._send_command()

	def _send_command(self) -> None:
		request = self._request
		request.sent = request.commands.popleft()
		text = request.sent + "\n"
		if self._led_needs_help():
			# Not answered if it succeeds, so send something that always is.
			# This also chooses the first controller, which is harmless because
			# every request that needs another one chooses it.
			text += "Controller.\n"
		self._reply.start()
		self._socket.write(text.encode("utf-8"))
		if request.sent == "Restart.":
			self._finish(True, "")  # never answered

	def _led_needs_help(self) -> bool:
		return self._request.sent.startswith("Led:") and self._is_old()

	def _on_reply(self, ok: bool, text: str) -> None:
		request = self._request
		if request is None:
			log.warning("The daemon sent a reply to nothing: %s", text)
			return
		if self._led_needs_help():
			if not ok:
				request.led_error = text
				return  # the reply to `Controller.` is still to come
			ok, text = request.led_error is None, request.led_error or ""
		if ok and request.commands:
			self._send_command()
		else:
			self._finish(ok, text)

	def _finish(self, ok: bool, text: str) -> None:
		request, self._request = self._request, None
		self._reply.stop()
		self._send_next()
		if request.done:
			request.done(ok, text)

	# -- messages --------------------------------------------------------

	def _read(self) -> None:
		while self._socket.canReadLine():
			line = self._socket.readLine().data().decode("utf-8", "replace").strip()
			if line:
				self._on_message(line)

	def _on_message(self, line: str) -> None:
		if not self._greeted:
			if line == "SCCDaemon":
				self._greeted = True
			else:
				self._lost("The program that answered is not the daemon.")
			return
		name, _, args = line.partition(":")
		args = args.strip()
		match name:
			case "Version" if not self.connected:
				self._reply.stop()
				self.version, self.problem, self.connected = args, "", True
				self.connectedChanged.emit()
			case "Shared data" if args.startswith("/"):
				self.shared_data = args
				self.sharedDataChanged.emit()
			case "OK.":
				self._on_reply(True, "")
			case "Fail":
				self._on_reply(False, args)
			case "State" if self._request and self._request.sent == "State.":
				self._on_reply(True, args)
			case "Controller":
				self._add_controller(args)
			case "Controller Count":
				self.controllers, self._new_list = self._new_list, []
				self.controllersChanged.emit()
				connected = {c.id for c in self.controllers}
				self._set_conflicts({c: p for c, p in self.conflicts.items() if c in connected})
			case "Controller profile":
				controller, _, path = args.partition(" ")
				self.profiles[controller] = path
				self.profilesChanged.emit()
			case "Event":
				self._on_event(args)
			case "Reconfigured.":
				self.reconfigured.emit()
			case "Conflict":
				controller, _, program = args.partition(" ")
				if program:
					self._set_conflicts(self.conflicts | {controller: program})
				else:
					log.warning("Cannot read this conflict: %s", args)
			case "No conflict":
				self._set_conflicts({c: p for c, p in self.conflicts.items() if c != args})
			case "Error":
				if args not in self.errors:
					self.errors.append(args)
					self.errorsChanged.emit()
			case "Ready.":
				if self.errors:
					self.errors = []
					self.errorsChanged.emit()
			case _:
				log.debug("Ignored: %s", line)

	def _on_event(self, args: str) -> None:
		try:
			controller, source, *values = args.split()
			numbers = [int(v) for v in values]
		except ValueError:
			log.debug("Cannot read this event: %s", args)
			return
		self.inputUsed.emit(controller, source, numbers)

	def _set_conflicts(self, conflicts: dict[str, str]) -> None:
		if conflicts != self.conflicts:
			self.conflicts = conflicts
			self.conflictsChanged.emit()

	def _add_controller(self, args: str) -> None:
		try:
			controller, driver, flags, config_file = args.split(" ", 3)
			info = ControllerInfo(controller, driver, int(flags), "" if config_file == "None" else config_file)
		except ValueError:
			log.warning("Cannot read this controller: %s", args)
			return
		self._new_list.append(info)
