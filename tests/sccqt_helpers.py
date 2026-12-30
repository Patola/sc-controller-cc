# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""What the tests of sccqt share: the Qt application and a stand-in daemon.

Import this only after `pytest.importorskip`, because it needs PySide6.
Written from `docs/protocol.md`, with no reference to `scc_cc`.
"""

import json
import os
import time
from pathlib import Path

# No window on the screen, nothing taken from the desktop's settings, and no
# GLib main loop, which the tests of the GTK interface use in this same process
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
os.environ["QT_NO_GLIB"] = "1"
os.environ.pop("QT_QPA_PLATFORMTHEME", None)

from PySide6.QtCore import QEventLoop
from PySide6.QtGui import QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from sccqt.client import SOURCES

app = QGuiApplication.instance() or QGuiApplication(["sccqt-tests"])


def wait_for(condition, timeout=5.0):
	"""Run Qt until something is true, and fail if it never is."""
	end = time.monotonic() + timeout
	while not condition():
		assert time.monotonic() < end, "timed out"
		app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 10)


def run_for(seconds):
	"""Run Qt for a while, to see that something does not happen."""
	end = time.monotonic() + seconds
	while time.monotonic() < end:
		app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 10)


class FakeDaemon:
	"""Answers on a socket the way `docs/protocol.md` describes."""

	def __init__(self, path, version="0.6.1.5", profile_dirs=(), shared_data=None):
		self.path = str(path)
		self.version = version
		self.old = version.startswith("0.6.1.4")
		self.profile_dirs = [str(d) for d in profile_dirs]
		self.shared_data = shared_data  # not sent if None, like older daemons
		self.controllers = {}  # id: (type, flags, config file)
		self.profiles = {}  # id: path
		self.errors = []
		self.conflicts = {}  # id: program
		self.received = []
		self.chosen = {}  # client: id
		self.observed = {}  # client: {(id, source)}
		self.clients = []
		self.silent = False
		self.server = QLocalServer()
		self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
		self.server.newConnection.connect(self._accept)

	def start(self):
		assert self.server.listen(self.path), self.server.errorString()

	def stop(self):
		self.server.close()
		for client in list(self.clients):
			client.abort()

	def plug(self, controller, driver="sc", flags=0, profile="/none/Desktop.sccprofile", config="None"):
		self.controllers[controller] = (driver, flags, config)
		self.profiles[controller] = profile
		self.send(*self._list(), f"Controller profile: {controller} {profile}")

	def conflict(self, controller, program="steam"):
		self.conflicts[controller] = program
		self.send(f"Conflict: {controller} {program}")

	def end_conflict(self, controller):
		del self.conflicts[controller]
		self.send(f"No conflict: {controller}")

	def unplug(self, controller):
		if controller in self.conflicts:
			self.end_conflict(controller)
		del self.controllers[controller], self.profiles[controller]
		self.send(*self._list())

	def send(self, *lines, to=None):
		for client in [to] if to else self.clients:
			client.write("".join(f"{line}\n" for line in lines).encode())

	def use(self, controller, source, *values):
		"""Have something pressed or moved on a controller."""
		for client, observed in self.observed.items():
			if (controller, source) in observed:
				self.send(f"Event: {controller} {source} {' '.join(map(str, values))}", to=client)

	def _is_sniffing(self):
		try:
			return json.loads(Path(self.path).with_name("config.json").read_text())["enable_sniffing"]
		except (OSError, KeyError):
			return False

	def _observe(self, client, sources):
		if not self._is_sniffing():
			return "Fail: Sniffing disabled."
		unknown = [s for s in sources if s not in SOURCES]
		if unknown:
			return f"Fail: Unknown source: {unknown[0]}"
		controller = self.chosen.get(client) or next(iter(self.controllers), None)
		self.observed.setdefault(client, set()).update((controller, s) for s in sources)
		for source in {"LEFT", "RIGHT", "CPAD", "DPAD"} & set(sources):
			self.send(f"Event: {controller} {source} 0 0", to=client)
		return "OK."

	def _list(self):
		lines = [f"Controller: {c} {t} {f} {cfg}" for c, (t, f, cfg) in self.controllers.items()]
		return [*lines, f"Controller Count: {len(self.controllers)}"]

	def _accept(self):
		client = self.server.nextPendingConnection()
		self.clients.append(client)
		client.readyRead.connect(lambda: self._read(client))
		client.disconnected.connect(lambda: self._forget(client))
		if self.silent:
			return
		self.send("SCCDaemon", f"Version: {self.version}", "PID: 1", to=client)
		if self.shared_data is not None:
			self.send(f"Shared data: {self.shared_data}", to=client)
		self.send(*self._list(), to=client)
		self.send(*[f"Controller profile: {c} {p}" for c, p in self.profiles.items()], to=client)
		self.send("Current profile: /none/Desktop.sccprofile", to=client)
		self.send(*[f"Conflict: {c} {p}" for c, p in self.conflicts.items()], to=client)
		self.send(*([f"Error: {e}" for e in self.errors] or ["Ready."]), to=client)

	def _forget(self, client):
		self.clients.remove(client)
		self.observed.pop(client, None)

	def _read(self, client):
		while client.canReadLine():
			line = client.readLine().data().decode().strip()
			self.received.append(line)
			if self.silent:
				continue
			# Something unrelated and something unknown before every reply
			self.send("Event: sc1 STICK -3000 14000", "Surprise: new in a later version", to=client)
			reply = self._handle(client, line)
			if reply:
				self.send(reply, to=client)

	def _handle(self, client, line):
		name, _, args = line.partition(":")
		args = args.strip()
		if name == "Controller":
			if args not in self.controllers:
				return "Fail: no such controller"
			self.chosen[client] = args
		elif name == "Controller.":
			self.chosen.pop(client, None)
		elif name == "Profile":
			path = self._find_profile(args)
			if not path:
				return "Fail: profile not found"
			controller = self.chosen.get(client) or next(iter(self.controllers), None)
			self.profiles[controller] = path
			self.send(f"Controller profile: {controller} {path}")
		elif name == "Led":
			if not args.lstrip("-").isdigit():
				return "Fail: not a number"
			if self.old:
				return None
		elif name == "State.":
			if self.old:
				client.abort()
				return None
			return "State: everything at rest"
		elif name == "Gesture" and self.old:
			client.abort()
			return None
		elif name == "Observe":
			if self.old and set(args.split()) - SOURCES:
				client.abort()
				return None
			return self._observe(client, args.split())
		elif name == "Unlock.":
			self.observed.pop(client, None)
		elif name == "Reconfigure.":
			self.send("OK.", to=client)
			self.send("Reconfigured.")
			return None
		elif name == "Restart.":
			client.abort()
			return None
		elif name != "Rescan.":
			return "Fail: unknown command"
		return "OK."

	def _find_profile(self, wanted):
		for directory in self.profile_dirs:
			path = wanted if wanted.startswith("/") else f"{directory}/{wanted}.sccprofile"
			if os.path.dirname(path) == directory and os.path.isfile(path):
				return path
		return None


def is_open(socket):
	return socket.state() == QLocalSocket.LocalSocketState.ConnectedState
