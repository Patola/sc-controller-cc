"""SC Controller - Steam reading the same controller

A DualShock 4 or DualSense over Bluetooth is read from /dev/hidrawN, which
several programs can read at once. If Steam does, both act on the controller:
the touchpad moves the pointer and clicks, whatever the profile says. We cannot
prevent it, only say so.

There is a conflict if Steam has the controller's node open. Its PlayStation
Controller Support setting says nothing: with it turned off, Steam still used a
DualShock 4 to move the pointer.
"""

import logging
import os
import threading

log = logging.getLogger("HidrawConflict")

STEAM = "steam"
PROC = "/proc"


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


class HidrawConflictWatch:
	"""Tells the daemon's clients when Steam starts or stops reading a controller.

	Steam can be started or closed at any time, and may take a while to open it, so
	this looks again every few seconds. It does so in a thread of its own, to
	keep the time it takes out of the daemon's main loop, and only while a
	controller that can be shared is connected.

	Everything but `check` has to be called with the daemon's lock held.
	"""

	INTERVAL = 5.0  # seconds

	def __init__(self, daemon, proc=PROC):
		self._daemon = daemon
		self._proc = proc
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
