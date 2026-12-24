"""Every command gets the reply that docs/protocol.md promises.

A client matches replies to commands by counting them. Led: did not answer when
it succeeded, so every later reply was taken for the one before it. State.,
Gesture: and an unknown name in Observe: raised an exception in the thread that
serves the client, which closed the connection.
"""
import ctypes
import io
import threading

import pytest

try:
	from scc_cc import sccdaemon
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

	def set_led_level(self, level):
		self.led = level


@pytest.fixture
def daemon(monkeypatch):
	"""A daemon that was never started: no socket, no devices, no files."""
	d = sccdaemon.SCCDaemon.__new__(sccdaemon.SCCDaemon)
	d.lock = threading.Lock()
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
