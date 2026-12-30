"""Steam reading the same DualShock 4 or DualSense over Bluetooth.

Both programs act on the controller then, which looks like a broken profile and
not like a conflict. The daemon has to say when it starts and when it ends.
A folder made like /proc takes the place of the real one.
"""
import os
import threading
import time

import pytest

from scc_cc.controller import Controller
from scc_cc.hidraw_conflict import HidrawConflictWatch, SteamSettings, find_nodes_open_in_steam

NODE = "/dev/hidraw22"


class FakeProc:
	def __init__(self, path):
		self.path = path
		path.mkdir()
		# Things in /proc that are not processes
		(path / "sys").mkdir()
		(path / "uptime").write_text("1 1")

	def __fspath__(self):
		return str(self.path)

	def run(self, pid, name, *files):
		fd = self.path / str(pid) / "fd"
		fd.mkdir(parents=True)
		(self.path / str(pid) / "comm").write_text(name + "\n")
		self.open(pid, "/dev/null", "socket:[1234]", *files)

	def open(self, pid, *files):
		fd = self.path / str(pid) / "fd"
		for file in files:
			(fd / str(len(os.listdir(fd)))).symlink_to(file)

	def close(self, pid, file):
		for link in (self.path / str(pid) / "fd").iterdir():
			if os.readlink(link) == file:
				link.unlink()

	def end(self, pid):
		(self.path / str(pid)).rename(self.path / ("ended-%s" % (pid,)))


class FakeController(Controller):
	def __init__(self, id, node):
		Controller.__init__(self)
		self._id = id
		self._node = node

	def get_shared_node(self):
		return self._node


class FakeDaemon:
	def __init__(self, *controllers):
		self.lock = threading.Lock()
		self.controllers = list(controllers)
		self.sent = []

	def _send_to_all(self, message):
		assert self.lock.locked()
		self.sent.append(message.decode("utf-8"))

	def received(self):
		sent, self.sent = self.sent, []
		return sent


@pytest.fixture
def proc(tmp_path):
	proc = FakeProc(tmp_path / "proc")
	# The daemon itself, and a program that is not Steam
	proc.run(100, "scc-cc-daemon", NODE)
	proc.run(101, "browser", NODE)
	return proc


@pytest.fixture
def daemon():
	return FakeDaemon(FakeController("ds4", NODE))


@pytest.fixture
def steam(tmp_path):
	"""Steam's folder, without any user."""
	(tmp_path / "Steam" / "userdata").mkdir(parents=True)
	return tmp_path / "Steam"


@pytest.fixture
def watch(daemon, proc, steam):
	return HidrawConflictWatch(daemon, proc, SteamSettings([str(steam)]))


def save_setting(steam, value, user="1", time=1000, key="SteamController_PSSupport"):
	config = steam / "userdata" / user / "config"
	config.mkdir(parents=True, exist_ok=True)
	lines = ['"UserLocalConfigStore"', "{", '\t"SteamController_PS4Support"\t\t"1"']
	if value is not None:
		lines.append('\t"%s"\t\t"%s"' % (key, value))
	(config / "localconfig.vdf").write_text("\n".join([*lines, "}", ""]))
	os.utime(config / "localconfig.vdf", (time, time))


def test_steam_with_the_node_open_is_found(proc):
	proc.run(200, "steam", "/dev/hidraw3", NODE)
	assert find_nodes_open_in_steam({NODE, "/dev/hidraw7"}, proc) == {NODE}


def test_a_similar_node_is_not_taken_for_it(proc):
	proc.run(200, "steam", "/dev/hidraw2", "/dev/hidraw221")
	assert find_nodes_open_in_steam({NODE}, proc) == set()


def test_only_steams_files_are_looked_at(proc, monkeypatch):
	proc.run(200, "steam", NODE)
	listed = []
	listdir = os.listdir
	monkeypatch.setattr(os, "listdir", lambda path: listed.append(os.fspath(path)) or listdir(path))
	find_nodes_open_in_steam({NODE}, proc)
	assert listed == [str(proc.path), str(proc.path / "200" / "fd")]


def test_processes_that_cannot_be_read_are_skipped(proc, monkeypatch):
	proc.run(200, "steam", NODE)
	proc.run(201, "steam", NODE)
	(proc.path / "202").mkdir()  # ended: nothing is left in the folder
	listdir, readlink = os.listdir, os.readlink

	def deny_list(path):
		if str(path).endswith("200/fd"):
			raise PermissionError(13, "Permission denied")
		return listdir(path)

	def deny_link(path):
		if str(path).endswith("201/fd/0"):
			raise FileNotFoundError(2, "No such file or directory")
		return readlink(path)

	monkeypatch.setattr(os, "listdir", deny_list)
	monkeypatch.setattr(os, "readlink", deny_link)
	assert find_nodes_open_in_steam({NODE}, proc) == {NODE}


def test_no_conflict_says_nothing(watch, daemon, proc):
	proc.run(200, "steam", "/dev/hidraw3")
	assert watch.check()
	assert daemon.received() == []


def test_a_conflict_that_starts_and_ends_later(watch, daemon, proc):
	watch.check()
	proc.run(200, "steam")
	watch.check()
	assert daemon.received() == []

	proc.open(200, NODE)
	watch.check()
	watch.check()
	assert daemon.received() == ["Conflict: ds4 steam\n"]

	# Support for the controller is turned off in Steam
	proc.close(200, NODE)
	watch.check()
	watch.check()
	assert daemon.received() == ["No conflict: ds4\n"]

	proc.open(200, NODE)
	watch.check()
	assert daemon.received() == ["Conflict: ds4 steam\n"]
	proc.end(200)
	watch.check()
	assert daemon.received() == ["No conflict: ds4\n"]


def test_nothing_is_said_while_the_support_is_off(watch, daemon, proc, steam):
	proc.run(200, "steam", NODE)
	save_setting(steam, 0)
	watch.check()
	assert daemon.received() == []
	save_setting(steam, 1, time=1001)
	watch.check()
	assert daemon.received() == ["Conflict: ds4 steam\n"]
	save_setting(steam, 0, time=1002)
	watch.check()
	assert daemon.received() == ["No conflict: ds4\n"]


def test_the_support_being_on_is_no_conflict_without_steam(watch, daemon, steam):
	save_setting(steam, 1)
	watch.check()
	assert daemon.received() == []


@pytest.mark.parametrize("value, off", [("0", True), ("1", False), ("2", False), (None, False), ("", False)])
def test_the_setting(steam, value, off):
	save_setting(steam, value)
	assert SteamSettings([str(steam)]).playstation_support_is_off() is off


def test_the_file_changed_last_counts(steam):
	save_setting(steam, 0, user="1", time=1000)
	save_setting(steam, 1, user="2", time=2000)
	settings = SteamSettings([str(steam)])
	assert not settings.playstation_support_is_off()
	save_setting(steam, 0, user="1", time=3000)
	assert settings.playstation_support_is_off()


def test_the_support_counts_as_on_if_the_file_is_missing_or_unreadable(tmp_path, steam):
	assert not SteamSettings([str(tmp_path / "missing"), str(steam)]).playstation_support_is_off()
	# A folder in its place cannot be opened, not even by root
	(steam / "userdata" / "1" / "config" / "localconfig.vdf").mkdir(parents=True)
	assert not SteamSettings([str(steam)]).playstation_support_is_off()


def test_an_unchanged_file_is_not_read_again(steam, monkeypatch):
	import scc_cc.hidraw_conflict as module

	save_setting(steam, 0)
	settings = SteamSettings([str(steam)])
	assert settings.playstation_support_is_off()
	monkeypatch.setattr(module, "RE_PS_SUPPORT", None)  # would fail if used
	assert settings.playstation_support_is_off()


def test_each_controller_has_its_own_conflict(watch, daemon, proc):
	daemon.controllers.append(FakeController("ds5", "/dev/hidraw23"))
	proc.run(200, "steam", "/dev/hidraw23")
	watch.check()
	assert daemon.received() == ["Conflict: ds5 steam\n"]
	proc.open(200, NODE)
	watch.check()
	assert daemon.received() == ["Conflict: ds4 steam\n"]


def test_a_new_client_is_told(watch, proc):
	sent = []
	watch.send_all(sent.append)
	assert sent == []
	proc.run(200, "steam", NODE)
	watch.check()
	watch.send_all(sent.append)
	assert sent == [b"Conflict: ds4 steam\n"]


def test_disconnecting_the_controller_ends_the_conflict(watch, daemon, proc):
	proc.run(200, "steam", NODE)
	watch.check()
	daemon.received()
	controller = daemon.controllers.pop()
	with daemon.lock:
		watch.controller_removed(controller, daemon._send_to_all)
		watch.controller_removed(controller, daemon._send_to_all)
	assert daemon.received() == ["No conflict: ds4\n"]


def test_a_controller_lost_during_the_check_is_not_reported(watch, daemon, proc, monkeypatch):
	import scc_cc.hidraw_conflict as module

	def look(nodes, proc):
		daemon.controllers.clear()
		return set(nodes)

	monkeypatch.setattr(module, "find_nodes_open_in_steam", look)
	assert watch.check()
	assert daemon.received() == []


def test_controllers_that_are_not_shared_are_not_watched(daemon, proc):
	"""Over USB, and every other driver: get_shared_node gives None."""
	usb = Controller()
	daemon.controllers = [usb]
	watch = HidrawConflictWatch(daemon, proc)
	watch.controller_added(usb)
	assert watch._thread is None
	assert not watch.check()


def wait_for(condition):
	end = time.monotonic() + 10
	while not condition():
		assert time.monotonic() < end
		time.sleep(0.01)


def test_the_thread_survives_an_error_and_ends_with_the_controller(watch, daemon, proc, monkeypatch, caplog):
	monkeypatch.setattr(watch, "INTERVAL", 0.01)
	hidden = proc.path.with_name("hidden")
	proc.path.rename(hidden)
	with daemon.lock:
		watch.controller_added(daemon.controllers[0])
	thread = watch._thread
	wait_for(lambda: watch._failed)
	time.sleep(0.05)
	assert len([r for r in caplog.records if r.levelname == "ERROR"]) == 1

	hidden.rename(proc.path)
	proc.run(200, "steam", NODE)
	wait_for(lambda: daemon.sent)
	assert daemon.received() == ["Conflict: ds4 steam\n"]

	with daemon.lock:
		watch.controller_removed(daemon.controllers.pop(), daemon._send_to_all)
	thread.join(10)
	assert not thread.is_alive()
	assert watch._thread is None


def test_only_the_bluetooth_drivers_share_their_node():
	try:
		from scc_cc.drivers import ds4drv, ds5drv
	except (ImportError, OSError) as e:
		pytest.skip("drivers unavailable: %s" % (e,))

	class HIDRaw:
		class _device:
			name = NODE

	for cls in (ds4drv.DS4HidRawController, ds5drv.DS5HidRawController):
		controller = cls.__new__(cls)
		controller._hidrawdev = HIDRaw
		assert controller.get_shared_node() == NODE
	for cls in (ds4drv.DS4Controller, ds5drv.DS5Controller):
		assert cls.get_shared_node(cls.__new__(cls)) is None
