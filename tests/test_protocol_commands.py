"""Every command gets the reply that docs/protocol.md promises.

A client matches replies to commands by counting them. Led: did not answer when
it succeeded, so every later reply was taken for the one before it. State.,
Gesture: and an unknown name in Observe: raised an exception in the thread that
serves the client, which closed the connection.
"""
import ctypes
import io
import json
import threading

import pytest

try:
	from scc_cc import sccdaemon
	from scc_cc.config import Config
	from scc_cc.constants import LEFT, STICK_PAD_MAX, SCButtons
	from scc_cc.controller import Controller
	from scc_cc.mapper import Mapper
	from scc_cc.parser import TalkingActionParser
	from scc_cc.profile import Profile
	from scc_cc.scheduler import Scheduler
except (ImportError, OSError) as e:
	pytest.skip("daemon unavailable: %s" % (e,), allow_module_level=True)


class FakeController(Controller):
	def __init__(self):
		Controller.__init__(self)
		self.led = None

	def get_id(self):
		return "fake"

	def get_type(self):
		return "fake"

	def get_gui_config_file(self):
		return None

	def set_led_level(self, level):
		self.led = level


@pytest.fixture
def daemon(monkeypatch):
	"""A daemon that was never started: no socket, no devices, no files."""
	d = sccdaemon.SCCDaemon.__new__(sccdaemon.SCCDaemon)
	d.lock = threading.Lock()
	d.conflict_watch = sccdaemon.HidrawConflictWatch(d)
	d.default_mapper = Mapper(
		Profile(TalkingActionParser()), Scheduler(), keyboard=False, mouse=False, gamepad=False, poller=None,
	)
	d.default_mapper.set_controller(FakeController())
	d.sniffing = True

	class FakeConfig:
		SOURCE_ALIASES = sccdaemon.Config.SOURCE_ALIASES

		def __getitem__(self, key):
			return {"enable_sniffing": d.sniffing}[key]

	monkeypatch.setattr(sccdaemon, "Config", FakeConfig)
	return d


@pytest.fixture
def client(daemon):
	return sccdaemon.Client(None, daemon.default_mapper, io.BytesIO(), io.BytesIO())


def received(client):
	lines = client.wfile.getvalue().decode("utf-8").splitlines()
	client.wfile.seek(0)
	client.wfile.truncate()
	return lines


def send(daemon, client, message):
	daemon._handle_message(client, message)
	return received(client)


def test_led_is_answered(daemon, client):
	assert send(daemon, client, b"Led: 50") == ["OK."]
	assert client.mapper.get_controller().led == 50
	assert send(daemon, client, b"Led: 900") == ["OK."]
	assert client.mapper.get_controller().led == 100


def test_led_failures_are_answered_once(daemon, client, monkeypatch):
	[reply] = send(daemon, client, b"Led: bright")
	assert reply.startswith("Fail: ")

	def fail(level):
		raise OSError("device is gone")
	monkeypatch.setattr(client.mapper.get_controller(), "set_led_level", fail)
	assert send(daemon, client, b"Led: 50") == ["Fail: device is gone"]


def test_led_without_a_controller(daemon, client):
	client.mapper.set_controller(None)
	assert send(daemon, client, b"Led: 50") == ["OK."]


class Structure(ctypes.Structure):
	_fields_ = [("buttons", ctypes.c_uint32), ("stick_x", ctypes.c_int16), ("pads", ctypes.c_int16 * 2)]


@pytest.mark.parametrize("state, expected", [
	((1, -5), "State: (1, -5)"),
	(Structure(3, -200, (7, 8)), "State: buttons=3 stick_x=-200 pads=[7, 8]"),
	("two\nlines", "State: two lines"),
	(None, "State: None"),
])
def test_state(daemon, client, state, expected):
	client.mapper.state = state
	assert send(daemon, client, b"State.") == [expected]


def test_state_is_refused(daemon, client):
	daemon.sniffing = False
	assert send(daemon, client, b"State.") == ["Fail: Sniffing disabled."]
	daemon.sniffing = True
	client.mapper.set_controller(None)
	assert send(daemon, client, b"State.") == ["Fail: no controller connected"]


def test_observing_an_unknown_name_fails_and_observes_nothing(daemon, client):
	assert send(daemon, client, b"Observe: A NOPE") == ["Fail: Unknown source: NOPE"]
	client.mapper.profile.buttons[SCButtons.A].button_press(client.mapper)
	assert received(client) == []


def test_observing_still_works(daemon, client):
	assert send(daemon, client, b"Observe: A B") == ["OK."]
	client.mapper.profile.buttons[SCButtons.A].button_press(client.mapper)
	assert received(client) == ["Event: fake A 1"]


def test_a_gesture_is_reported_once_and_the_pad_given_back(daemon, client):
	pads = client.mapper.profile.pads
	before = pads[LEFT]
	assert send(daemon, client, b"Gesture: LEFT 0") == ["OK."]
	assert pads[LEFT] is not before
	for x in (-STICK_PAD_MAX, 1, STICK_PAD_MAX):
		pads[LEFT].whole(client.mapper, x, 1, LEFT)
	assert received(client) == []
	pads[LEFT].whole(client.mapper, 0, 0, LEFT)
	assert received(client) == ["Gesture: LEFT RR"]
	assert pads[LEFT] is before


@pytest.mark.parametrize("message", [b"Gesture: A 0", b"Gesture: LEFT", b"Gesture: LEFT up", b"Gesture:"])
def test_a_bad_gesture_request_fails(daemon, client, message):
	[reply] = send(daemon, client, message)
	assert reply.startswith("Fail: bad Gesture request")
	assert not daemon.lock.locked()


@pytest.fixture
def profiles(tmp_path, monkeypatch):
	"""A "Desktop" of the user, and one installed with the program."""
	config, shared = tmp_path / "config", tmp_path / "shared data"
	monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
	monkeypatch.setenv("SCC_CC_SHARED", str(shared) + "/")
	user = config / "scc-cc" / "profiles" / "Desktop.sccprofile"
	installed = shared / "default_profiles" / "Desktop.sccprofile"
	for path, key in (user, "KEY_U"), (installed, "KEY_I"):
		path.parent.mkdir(parents=True)
		bind_a(path, key)
	return user, installed


def bind_a(path, key):
	path.write_text(json.dumps({"version": 1.4, "buttons": {"A": {"action": "button(Keys.%s)" % (key,)}}}))


def bound_to_a(client):
	return client.mapper.profile.buttons[SCButtons.A].to_string()


@pytest.fixture
def connected(daemon, client, profiles, monkeypatch):
	"""A client of a daemon with a controller, and with files of its own."""
	daemon.clients = {client}
	daemon.controllers = [client.mapper.get_controller()]
	daemon.controllers[0].set_mapper(client.mapper)
	daemon.errors = []
	daemon.free_mappers = []
	daemon.default_profile = None
	daemon.osd_daemon = daemon.autoswitch_daemon = None
	monkeypatch.setattr(sccdaemon, "Config", Config)
	return client


def greeting(daemon):
	wfile = io.BytesIO()
	daemon._sshandler(None, io.BytesIO(), wfile)
	return wfile.getvalue().decode("utf-8").splitlines()


def test_the_greeting_says_where_the_shared_data_is(daemon, connected, profiles):
	user, installed = profiles
	lines = greeting(daemon)
	assert [line.split(":")[0] for line in lines] == [
		"SCCDaemon", "Version", "PID", "Shared data", "Controller", "Controller Count",
		"Controller profile", "Current profile", "Ready.",
	]
	assert lines[3] == "Shared data: %s" % (installed.parent.parent,)


def test_the_shared_data_path_is_absolute(daemon, connected, profiles, monkeypatch):
	monkeypatch.chdir(profiles[1].parent)
	monkeypatch.setenv("SCC_CC_SHARED", "..")
	assert "Shared data: %s" % (profiles[1].parent.parent,) in greeting(daemon)


def test_an_installed_profile_hidden_by_the_users_is_chosen_by_path(daemon, connected, profiles):
	[shared] = [line.split(": ", 1)[1] for line in greeting(daemon) if line.startswith("Shared data:")]
	assert send(daemon, connected, b"Profile: Desktop")[-1] == "OK."
	assert bound_to_a(connected) == "button(Keys.KEY_U)"
	path = shared + "/default_profiles/Desktop.sccprofile"
	assert send(daemon, connected, b"Profile: " + path.encode("utf-8")) == [
		"Controller profile: fake " + path, "Current profile: " + path, "OK.",
	]
	assert bound_to_a(connected) == "button(Keys.KEY_I)"


def test_a_changed_profile_is_read_when_it_is_sent_again(daemon, connected, profiles):
	user, installed = profiles
	assert send(daemon, connected, b"Profile: Desktop")[-1] == "OK."
	bind_a(user, "KEY_N")
	assert bound_to_a(connected) == "button(Keys.KEY_U)"
	assert send(daemon, connected, b"Profile: Desktop")[-1] == "OK."
	assert bound_to_a(connected) == "button(Keys.KEY_N)"

	user.write_text("{ broken")
	[reply] = send(daemon, connected, b"Profile: Desktop")
	assert reply.startswith("Fail: ")
	assert bound_to_a(connected) == "button(Keys.KEY_N)"


def test_a_conflict_is_sent_before_ready_and_ends_with_the_controller(daemon, connected, profiles):
	controller = daemon.controllers[0]
	daemon.conflict_watch._conflicts.append(controller)
	assert greeting(daemon)[-2:] == ["Conflict: fake steam", "Ready."]
	daemon.remove_controller(controller)
	assert received(connected)[:2] == ["No conflict: fake", "Controller Count: 0"]
	assert "Conflict: fake steam" not in greeting(daemon)


def reconnect(daemon, client):
	controller = client.mapper.get_controller()
	daemon.remove_controller(controller)
	daemon.add_controller(controller)
	received(client)


def test_a_hidden_installed_profile_is_remembered(daemon, connected, profiles, monkeypatch):
	user, installed = profiles
	assert send(daemon, connected, b"Profile: " + str(installed).encode("utf-8"))[-1] == "OK."
	reconnect(daemon, connected)
	assert bound_to_a(connected) == "button(Keys.KEY_I)"

	# An AppImage has its files in another directory each time it starts
	moved = installed.parent.parent.with_name("moved")
	installed.parent.parent.rename(moved)
	monkeypatch.setenv("SCC_CC_SHARED", str(moved))
	reconnect(daemon, connected)
	assert bound_to_a(connected) == "button(Keys.KEY_I)"

	# A later version may come without it
	(moved / "default_profiles" / installed.name).unlink()
	reconnect(daemon, connected)
	assert bound_to_a(connected) == "button(Keys.KEY_U)"


@pytest.mark.parametrize("by_path", [False, True])
def test_choosing_the_users_profile_again_is_remembered(daemon, connected, profiles, by_path):
	user, installed = profiles
	send(daemon, connected, b"Profile: " + str(installed).encode("utf-8"))
	assert send(daemon, connected, b"Profile: " + (str(user).encode("utf-8") if by_path else b"Desktop"))[-1] == "OK."
	reconnect(daemon, connected)
	assert bound_to_a(connected) == "button(Keys.KEY_U)"


def test_a_copy_saved_later_replaces_an_installed_profile(daemon, connected, profiles):
	"""As when it is edited while the daemon is not running."""
	user, installed = profiles
	user.unlink()
	send(daemon, connected, b"Profile: " + str(installed).encode("utf-8"))
	reconnect(daemon, connected)
	assert bound_to_a(connected) == "button(Keys.KEY_I)"
	bind_a(user, "KEY_U")
	reconnect(daemon, connected)
	assert bound_to_a(connected) == "button(Keys.KEY_U)"


def test_a_configuration_with_only_a_name_still_works(daemon, connected, profiles):
	config = Config()
	config["controllers"] = {"fake": {"profile": "Desktop"}}
	config.save()
	reconnect(daemon, connected)
	assert bound_to_a(connected) == "button(Keys.KEY_U)"
