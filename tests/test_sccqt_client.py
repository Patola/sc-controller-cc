# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The Qt interface's connection to the daemon, against a stand-in daemon.

Written without reference to `scc_cc`.
"""

import socket
from pathlib import Path

import pytest

pytest.importorskip("PySide6.QtNetwork", exc_type=ImportError)
pytest.importorskip("PySide6.QtGui", exc_type=ImportError)

from sccqt_helpers import FakeDaemon, run_for, wait_for

from sccqt.client import DaemonClient

OLD = "0.6.1.4"


@pytest.fixture
def path(tmp_path):
	return tmp_path / "s"


@pytest.fixture
def make(path):
	"""Start a daemon and a client, and stop them at the end."""
	things = []

	def _make(daemon=True, start=True, **options):
		client = DaemonClient(path, retry_ms=20, reply_ms=options.pop("reply_ms", 5000))
		things.append(client)
		if not daemon:
			return client
		fake = FakeDaemon(path, **options)
		things.append(fake)
		if start:
			fake.start()
			client.start()
			wait_for(lambda: client.connected and fake.clients)
			run_for(0.05)
		return fake, client

	yield _make
	for thing in things:
		thing.stop()


def ask(client, command, controller=None):
	"""Send a command and wait for its result."""
	results = []
	client.request(command, lambda *result: results.append(result), controller)
	wait_for(lambda: results)
	return results[0]


def test_greeting(make, path):
	fake, client = make(start=False)
	fake.controllers = {"a": ("sc", 4, "None"), "b": ("ds5", 137, "ds5 config.json")}
	fake.profiles = {"a": "/p/My Game.sccprofile", "b": "/p/x.sccprofile"}
	fake.start()
	client.start()
	wait_for(lambda: len(client.controllers) == 2 and len(client.profiles) == 2)
	assert client.connected and client.version == "0.6.1.5"
	assert [(c.id, c.type, c.flags, c.config_file) for c in client.controllers] == [
		("a", "sc", 4, ""), ("b", "ds5", 137, "ds5 config.json"),
	]  # fmt: skip
	assert client.profiles == fake.profiles


@pytest.mark.parametrize(
	("version", "sent", "known"),
	[
		("0.6.1.5", "/opt/My Games/scc-cc", "/opt/My Games/scc-cc"),
		(OLD, None, ""),
		("0.6.1.5.dev1", None, ""),  # the version does not tell
		(OLD + ".dev3+gabc", "/src", "/src"),
		("0.6.1.5", "", ""),
		("0.6.1.5", "not/absolute", ""),
	],
)
def test_shared_data(make, version, sent, known):
	fake, client = make(start=False, version=version, shared_data=sent)
	fake.controllers = {"a": ("sc", 0, "None")}
	seen = []
	client.controllersChanged.connect(lambda: seen.append(client.shared_data))
	fake.start()
	client.start()
	wait_for(lambda: client.controllers)
	assert seen == [known]  # already there when the first controller is


def test_shared_data_is_forgotten_with_the_connection(make):
	fake, client = make(shared_data="/tmp/.mount_1")
	changes = []
	client.sharedDataChanged.connect(lambda: changes.append(client.shared_data))
	for shared_data in ("/tmp/.mount_2", None):
		fake.stop()
		wait_for(lambda: not client.connected)
		assert client.shared_data == ""
		fake.shared_data = shared_data
		fake.start()
		wait_for(lambda: client.connected)
		run_for(0.05)
		assert client.shared_data == (shared_data or "")
	assert changes == ["", "/tmp/.mount_2", ""]


def test_controllers_come_and_go(make):
	fake, client = make()
	assert client.controllers == []
	fake.plug("a")
	fake.plug("b")
	wait_for(lambda: [c.id for c in client.controllers] == ["a", "b"])
	fake.unplug("a")
	wait_for(lambda: [c.id for c in client.controllers] == ["b"])
	fake.unplug("b")
	wait_for(lambda: not client.controllers)


def test_replies_go_to_their_commands(make):
	"""In order, with `Event:` and an unknown message before each."""
	fake, client = make()
	fake.plug("a")
	results = []
	for command, controller in (("Rescan.", None), ("Nonsense.", None), ("State.", "a"), ("Rescan.", "gone")):
		client.request(command, lambda *r, c=command: results.append((c, *r)), controller)
	wait_for(lambda: len(results) == 4)
	assert results == [
		("Rescan.", True, ""),
		("Nonsense.", False, "unknown command"),
		("State.", True, "everything at rest"),
		("Rescan.", False, "no such controller"),
	]


def test_command_for_a_missing_controller_does_not_reach_another(make):
	fake, client = make()
	fake.plug("a")
	assert ask(client, "Turnoff.", "gone") == (False, "no such controller")
	assert fake.received == ["Controller: gone"]


def test_a_message_in_pieces(make):
	fake, client = make()
	wire = fake.clients[0]
	for piece in (b"Error: caf\xc3", b"\xa9 is clo", b"sed\n\nContr", b"oller: broken\nController Count: 0\n"):
		wire.write(piece)
		run_for(0.03)
	assert client.errors == ["café is closed"]
	assert client.controllers == []


def test_errors(make, path):
	fake, client = make(start=False)
	fake.errors = ["one", "two"]
	fake.start()
	client.start()
	wait_for(lambda: client.errors == ["one", "two"])
	assert ask(client, "Rescan.")[0]
	fake.send("Error: two", "Error: three")
	wait_for(lambda: client.errors == ["one", "two", "three"])
	fake.send("Ready.")
	wait_for(lambda: not client.errors)


def test_conflicts(make):
	fake, client = make(start=False)
	fake.controllers = {"a": ("ds4bt_hidraw", 0, "None"), "b": ("ds5bt_hidraw", 0, "None")}
	fake.conflicts = {"a": "steam"}
	fake.start()
	client.start()
	wait_for(lambda: client.conflicts == {"a": "steam"})
	assert client.errors == []
	fake.conflict("b", "some other program")
	wait_for(lambda: client.conflicts == {"a": "steam", "b": "some other program"})
	fake.end_conflict("a")
	wait_for(lambda: client.conflicts == {"b": "some other program"})
	fake.send("No conflict: a", "Conflict: a")  # nothing to end, and no program
	assert ask(client, "Rescan.")[0]
	assert client.conflicts == {"b": "some other program"}


def test_conflict_of_a_controller_that_is_gone(make):
	fake, client = make()
	fake.plug("a")
	fake.plug("b")
	fake.conflict("a")
	fake.conflict("b")
	wait_for(lambda: len(client.conflicts) == 2)
	del fake.conflicts["a"]  # so that only the new list tells
	fake.unplug("a")
	wait_for(lambda: client.conflicts == {"b": "steam"})


def test_conflicts_are_forgotten_with_the_connection(make):
	fake, client = make()
	fake.plug("a")
	fake.conflict("a")
	wait_for(lambda: client.conflicts)
	fake.stop()
	wait_for(lambda: not client.connected)
	assert client.conflicts == {}
	fake.conflicts = {}
	fake.start()
	wait_for(lambda: client.controllers)
	assert ask(client, "Rescan.")[0]
	assert client.conflicts == {}


def test_connects_when_the_daemon_starts(make, path):
	client = make(daemon=False)
	client.start()
	wait_for(lambda: client.problem)
	assert client.problem == "The daemon is not running."
	assert ask(client, "Rescan.") == (False, "The daemon is not running.")
	fake = FakeDaemon(path)
	fake.start()
	try:
		wait_for(lambda: client.connected)
	finally:
		fake.stop()


def test_socket_left_over(make, path):
	left = socket.socket(socket.AF_UNIX)
	left.bind(str(path))
	left.close()
	client = make(daemon=False)
	client.start()
	wait_for(lambda: client.problem)
	assert client.problem == "The daemon is not running."


def test_connection_lost_and_back(make, path):
	fake, client = make()
	fake.plug("a")
	wait_for(lambda: client.controllers)
	fake.silent = True
	results = []
	client.request("Rescan.", lambda *r: results.append(r))
	client.request("Rescan.", lambda *r: results.append(r))
	wait_for(lambda: fake.received)
	fake.stop()
	wait_for(lambda: not client.connected)
	assert client.controllers == [] and client.profiles == {}
	assert results == [(False, "The connection to the daemon was lost.")] * 2
	again = FakeDaemon(path)
	again.start()
	try:
		wait_for(lambda: client.connected)
		assert ask(client, "Rescan.") == (True, "")
	finally:
		again.stop()


def test_daemon_that_does_not_answer(make):
	fake, client = make(reply_ms=100)
	run_for(0.2)
	assert client.connected  # silence is fine when nothing was asked
	fake.silent = True
	assert ask(client, "Rescan.") == (False, "The daemon does not answer.")
	wait_for(lambda: len(fake.clients) == 1)
	run_for(0.2)
	assert not client.connected  # it accepts, but there is no greeting either


def test_something_else_answers(make):
	fake, client = make(start=False)
	fake.silent = True
	fake.start()
	client.start()
	wait_for(lambda: fake.clients)
	fake.send("HTTP/1.1 400 Bad Request", "Version: 9")
	wait_for(lambda: client.problem)
	assert client.problem == "The program that answered is not the daemon."
	assert not client.connected


def test_restart_is_not_answered(make):
	fake, client = make()
	assert ask(client, "Restart.") == (True, "")
	wait_for(lambda: not client.connected)
	wait_for(lambda: client.connected)


def test_line_break_is_refused(make):
	fake, client = make()
	assert not ask(client, "Profile: x\nRestart.")[0]
	run_for(0.05)
	assert fake.received == []


@pytest.mark.parametrize("version", ["0.6.1.5", OLD, OLD + ".dev3+gabc"])
def test_led(make, version):
	"""Older daemons do not answer when it succeeds."""
	fake, client = make(version=version, reply_ms=300)
	fake.plug("a")
	fake.plug("b")
	assert ask(client, "Led: 50", "b") == (True, "")
	assert ask(client, "Led: x", "b") == (False, "not a number")
	assert ask(client, "Nonsense.") == (False, "unknown command")
	run_for(0.4)
	assert client.connected


def test_commands_that_make_an_old_daemon_disconnect(make):
	fake, client = make(version=OLD)
	assert not ask(client, "State.")[0]
	assert not ask(client, "Gesture: LEFT 0")[0]
	assert ask(client, "Observe: A WRONG") == (False, "Unknown source: WRONG")
	run_for(0.05)
	assert fake.received == []


def test_they_are_sent_to_a_new_daemon(make, path):
	fake, client = make()
	Path(path).with_name("config.json").write_text('{"enable_sniffing": true}')
	fake.plug("a")
	assert ask(client, "State.") == (True, "everything at rest")
	assert ask(client, "Observe: A B") == (True, "")
	assert client.connected


@pytest.mark.parametrize(
	("version", "old"),
	[("0.6.1.4", True), ("0.6.1", True), ("0.6.1.4.1", True), ("", True), ("0.6.1.5.dev1", False), ("0.7", False)],
)
def test_which_versions_are_old(version, old):
	client = DaemonClient("/nowhere")
	client.version = version
	assert client._is_old() == old


def test_events(make, path):
	fake, client = make()
	found = []
	client.inputUsed.connect(lambda *event: event[0] == "a" and found.append(event))
	client.reconfigured.connect(lambda: found.append("reconfigured"))
	fake.plug("a")
	assert ask(client, "Observe: A STICK") == (False, "Sniffing disabled.")
	Path(path).with_name("config.json").write_text('{"enable_sniffing": true}')
	assert ask(client, "Reconfigure.") == (True, "")
	assert ask(client, "Observe: A STICK", "a") == (True, "")
	fake.use("a", "A", 1)
	fake.use("a", "STICK", -3000, 14000)
	fake.use("a", "B", 1)  # not observed
	fake.send("Event: a A", "Event: a", "Event: a A one", "Event:")
	wait_for(lambda: len(found) == 4)
	assert ask(client, "Unlock.") == (True, "")
	fake.use("a", "A", 0)
	run_for(0.05)
	assert found == ["reconfigured", ("a", "A", [1]), ("a", "STICK", [-3000, 14000]), ("a", "A", [])]
