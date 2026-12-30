"""SC Controller - Steam reading the same controller

A DualShock 4 or DualSense over Bluetooth is read from /dev/hidrawN, which
several programs can read at once. If Steam does, both act on the controller:
the touchpad moves the pointer and clicks, whatever the profile says. We cannot
prevent it, only say so.

There is a conflict if Steam has the controller's node open and its PlayStation
Controller Support is not turned off. The open node shows that Steam is running
and reading; the setting alone would be there with Steam closed as well.
"""

import logging
import os
import re
import threading

log = logging.getLogger("HidrawConflict")

STEAM = "steam"
PROC = "/proc"

# Where Steam keeps its files: installed normally, as a Flatpak and as a Snap
STEAM_DIRS = (
	"~/.local/share/Steam",
	"~/.steam/steam",
	"~/.var/app/com.valvesoftware.Steam/.local/share/Steam",
	"~/snap/steam/common/.local/share/Steam",
)
# "0" is taken to mean that the support is off. The file also has an older key,
# SteamController_PS4Support, which kept another value and is ignored.
RE_PS_SUPPORT = re.compile(rb'^\s*"SteamController_PSSupport"\s+"(\d+)"', re.MULTILINE)


def find_nodes_open_in_steam(nodes, proc=PROC) -> set:
	"""Returns those of `nodes`, paths such as "/dev/hidraw4", that Steam has open.

	Reads the name of every process, and the list of open files only of those
	named like Steam. Processes that end meanwhile, or that we may not read, are
	left out.
	"""
	found = set()
	for pid in os.listdir(proc):
		if not pid.isdigit():
			continue
		try:
			with open(os.path.join(proc, pid, "comm"), "rb") as f:
				# "steam", and helpers such as "steamwebhelper"
				if not f.read().startswith(STEAM.encode()):
					continue
			fds = os.listdir(os.path.join(proc, pid, "fd"))
		except OSError:
			continue
		for fd in fds:
			try:
				target = os.readlink(os.path.join(proc, pid, "fd", fd))
			except OSError:
				continue
			if target in nodes:
				found.add(target)
	return found


class SteamSettings:
	"""Reads one setting from the file that Steam keeps for each of its users.

	The file has several megabytes, so it is read again only after it changed.
	"""

	def __init__(self, dirs=STEAM_DIRS):
		self._dirs = dirs
		self._read = None  # (path, time, size) of the file as last read
		self._off = False

	def _find_file(self):
		"""Returns (path, time, size) of the file changed last, which belongs to
		the user who is or was logged in. None if there is none."""
		found = []
		for d in self._dirs:
			userdata = os.path.join(os.path.expanduser(d), "userdata")
			try:
				users = os.listdir(userdata)
			except OSError:
				continue
			for user in users:
				path = os.path.join(userdata, user, "config", "localconfig.vdf")
				try:
					st = os.stat(path)
				except OSError:
					continue
				found.append((path, st.st_mtime_ns, st.st_size))
		return max(found, key=lambda f: f[1], default=None)

	def playstation_support_is_off(self) -> bool:
		"""Returns True only if Steam's file says so. If it cannot be read, or
		does not have the setting, the support has to be taken as on."""
		file = self._find_file()
		if file is None:
			return False
		if file != self._read:
			try:
				with open(file[0], "rb") as f:
					match = RE_PS_SUPPORT.search(f.read())
			except OSError:
				return False
			self._read, self._off = file, bool(match) and int(match.group(1)) == 0
		return self._off


class HidrawConflictWatch:
	"""Tells the daemon's clients when Steam starts or stops reading a controller.

	Steam can be started or closed, and its settings changed, at any time, so
	this looks again every few seconds. It does so in a thread of its own, to
	keep the time it takes out of the daemon's main loop, and only while a
	controller that can be shared is connected.

	Everything but `check` has to be called with the daemon's lock held.
	"""

	INTERVAL = 5.0  # seconds

	def __init__(self, daemon, proc=PROC, settings=None):
		self._daemon = daemon
		self._proc = proc
		self._settings = settings or SteamSettings()
		self._thread = None
		self._failed = False
		self._conflicts = []  # controllers that Steam is reading

	def controller_added(self, controller) -> None:
		if controller.get_shared_node() and self._thread is None:
			self._thread = threading.Thread(target=self._run, name="hidraw-conflict", daemon=True)
			self._thread.start()

	def controller_removed(self, controller, method) -> None:
		if controller in self._conflicts:
			self._set(controller, False, method)

	def send_all(self, method) -> None:
		"""Describes the current conflicts to a new client."""
		for c in self._conflicts:
			self._send(c, True, method)

	def check(self) -> bool:
		"""Looks once and reports what changed. Returns False if there is no
		controller to watch, after which the thread ends."""
		with self._daemon.lock:
			nodes = {c: c.get_shared_node() for c in self._daemon.controllers}
			nodes = {c: node for c, node in nodes.items() if node}
			if not nodes:
				self._thread = None
				return False
		found = find_nodes_open_in_steam(set(nodes.values()), self._proc)
		if found and self._settings.playstation_support_is_off():
			found = set()
		with self._daemon.lock:
			for c, node in nodes.items():
				# It could have been disconnected while we were looking
				if c in self._daemon.controllers and (node in found) != (c in self._conflicts):
					self._set(c, node in found, self._daemon._send_to_all)
		return True

	def _run(self) -> None:
		pause = threading.Event()
		while True:
			try:
				if not self.check():
					return
			except Exception as e:
				# The warning is lost, but nothing else is. Said only once
				if not self._failed:
					self._failed = True
					log.exception("Cannot tell whether Steam is reading a controller: %s", e)
			pause.wait(self.INTERVAL)

	def _set(self, controller, conflict, method) -> None:
		if conflict:
			log.warning("Steam is also reading %s; both will act on it", controller.get_id())
			self._conflicts.append(controller)
		else:
			log.info("Steam is no longer reading %s", controller.get_id())
			self._conflicts.remove(controller)
		self._send(controller, conflict, method)

	@staticmethod
	def _send(controller, conflict, method) -> None:
		if conflict:
			method(("Conflict: %s %s\n" % (controller.get_id(), STEAM)).encode("utf-8"))
		else:
			method(("No conflict: %s\n" % (controller.get_id(),)).encode("utf-8"))
