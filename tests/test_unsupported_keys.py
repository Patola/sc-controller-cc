"""A key the virtual keyboard cannot send must not jam the controller.

The parser accepts every key name the kernel defines, but the virtual keyboard
registers only those in Scans. Pressing any other key raised KeyError before the
mapper had emptied its list of pending keys, so the same key was retried, and
failed again, on every later event. Nothing after it was sent, mouse movement
included, until the daemon was restarted.

The editor could write such a binding itself: the "Stop" key on its media row,
and Print Screen when captured from the keyboard.
"""
import logging

import pytest

try:
	# OSError, not ImportError, when libuinput is unbuilt.
	from scc_cc.mapper import Mapper
	from scc_cc.parser import ActionParser
	from scc_cc.uinput import Dummy, Keyboard, Keys, Scans
except (ImportError, OSError) as e:
	pytest.skip("mapper unavailable: %s" % (e,), allow_module_level=True)

UNSUPPORTED = Keys.KEY_F24


class RecordingKeyboard(Keyboard):
	"""The real pressEvent and releaseEvent, without a /dev/uinput device."""

	_lib = None  # nothing for __del__ to destroy

	def __init__(self):
		self._pressed = set()
		self._unsupported = set()
		self.sent = []

	def keyEvent(self, key, val):
		self.sent.append((key, val))

	def scanEvent(self, val):
		pass

	def synEvent(self):
		pass


class RecordingMouse(Dummy):
	def __init__(self):
		self.moves = []

	def moveEvent(self, dx, dy, *a):
		self.moves.append((dx, dy))


@pytest.fixture
def mapper():
	"""Only what generate_events() and a button binding touch."""
	m = Mapper.__new__(Mapper)
	m.keyboard, m.mouse, m.gamepad = RecordingKeyboard(), RecordingMouse(), Dummy()
	m.keypress_list, m.keyrelease_list = [], []
	m.mouse_movements = [0, 0, 0, 0, 0, 0]
	m.pressed, m.syn_list, m.time_elapsed = {}, set(), 0.0
	return m


def tap(mapper, key):
	action = ActionParser().restart("button(Keys.%s)" % (key.name,)).parse()
	action.button_press(mapper)
	mapper.generate_events()
	action.button_release(mapper)
	mapper.generate_events()


def test_the_example_key_is_really_unsupported():
	"""If this key gains support, the tests below need another one."""
	assert UNSUPPORTED not in Scans


def test_an_unsupported_key_is_skipped_and_later_input_still_works(mapper):
	tap(mapper, UNSUPPORTED)
	assert mapper.keyboard.sent == []
	mapper.mouse_movements[0] = 5
	tap(mapper, Keys.KEY_B)
	assert mapper.keyboard.sent == [(Keys.KEY_B, 1), (Keys.KEY_B, 0)]
	assert mapper.mouse.moves, "mouse movement is sent after the keys"


def test_supported_keys_in_the_same_batch_are_sent(mapper):
	mapper.keyboard.pressEvent([UNSUPPORTED, Keys.KEY_A])
	assert mapper.keyboard.sent == [(Keys.KEY_A, 1)]


def test_the_warning_names_the_key_and_is_given_once(mapper, caplog):
	"""Turbo would otherwise repeat it many times a second."""
	with caplog.at_level(logging.WARNING):
		tap(mapper, UNSUPPORTED)
		tap(mapper, UNSUPPORTED)
	assert [UNSUPPORTED.name in r.getMessage() for r in caplog.records] == [True]


@pytest.mark.parametrize("method, pending", [("pressEvent", "keypress_list"), ("releaseEvent", "keyrelease_list")])
def test_a_failed_send_is_not_retried(mapper, monkeypatch, method, pending):
	"""Whatever makes a send fail, it must cost one event and not all of them."""
	def fail(keys):
		raise RuntimeError("send failed")

	monkeypatch.setattr(mapper.keyboard, method, fail)
	getattr(mapper, pending).append(Keys.KEY_A)
	with pytest.raises(RuntimeError):
		mapper.generate_events()
	assert getattr(mapper, pending) == []


@pytest.mark.parametrize("key", [Keys.KEY_STOP, Keys.KEY_PRINT])
def test_keys_the_editor_writes_can_be_sent(mapper, key):
	tap(mapper, key)
	assert mapper.keyboard.sent == [(key, 1), (key, 0)]


def test_no_two_keys_share_a_scan_code():
	assert len(set(Scans.values())) == len(Scans)
