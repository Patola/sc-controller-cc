"""click() on the centre touchpad, through the real mapper.

It asked for a button that does not exist, so every touch raised an error and
the binding did nothing.
"""
from types import SimpleNamespace

import pytest

from scc_cc.constants import CPAD, ControllerFlags, SCButtons
from scc_cc.drivers.fake import FakeController
from scc_cc.mapper import Mapper
from scc_cc.parser import ActionParser
from scc_cc.profile import Profile
from scc_cc.scheduler import Scheduler
from scc_cc.uinput import Axes, Dummy, Keys

TOUCH, PRESS, R3 = SCButtons.CPADTOUCH, SCButtons.CPADPRESS, SCButtons.RPAD
DPAD = "click(dpad(button(KEY_UP), button(KEY_DOWN), button(KEY_LEFT), button(KEY_RIGHT)))"


class Outputs(Dummy):
	def __init__(self):
		super().__init__()
		self.keys, self.moves, self.axes = set(), [], {}

	def pressEvent(self, keys):
		self.keys.update(keys)

	def releaseEvent(self, keys):
		self.keys.difference_update(keys)

	def moveEvent(self, dx=0, dy=0, time_elapsed=0.0):
		self.moves.append((dx, dy))

	def clearRemainders(self):
		pass

	def axisEvent(self, axis, value):
		self.axes[axis] = value


class DualSense(FakeController):
	flags = ControllerFlags.HAS_CPAD | ControllerFlags.HAS_RSTICK | ControllerFlags.SEPARATE_STICK

	def get_gyro_enabled(self):
		return False


def state(buttons=0, x=0, y=0):
	rest = dict.fromkeys(("stick_x", "stick_y", "lpad_x", "lpad_y", "rpad_x", "rpad_y", "ltrig", "rtrig"), 0)
	return SimpleNamespace(buttons=buttons, cpad_x=x, cpad_y=y, **rest)


@pytest.fixture
def pad():
	"""pad(text) binds the touchpad and returns outputs and a function to send a state."""
	def bind(text):
		mapper = Mapper(Profile(ActionParser()), Scheduler(), keyboard=False, mouse=False, gamepad=False)
		out = mapper.keyboard = mapper.mouse = mapper.gamepad = Outputs()
		mapper._testing = True  # raise errors
		mapper.profile.pads[CPAD] = ActionParser().restart(text).parse().compress()
		controller = DualSense(0)
		mapper.set_controller(controller)
		last = [state()]

		def send(buttons=0, x=0, y=0):
			old, last[0] = last[0], state(buttons, x, y)
			mapper.input(controller, old, last[0])
		return out, send
	return bind


def test_dpad_acts_only_while_the_touchpad_is_pressed(pad):
	out, send = pad(DPAD)
	send(TOUCH, 100, 20000)
	assert not out.keys
	send(TOUCH | PRESS, 200, 20000)
	assert out.keys == {Keys.KEY_UP}
	send(TOUCH | PRESS, 20000, 200)
	assert out.keys == {Keys.KEY_RIGHT}
	send(TOUCH, 20100, 200)
	assert not out.keys


def test_a_finger_that_does_not_move_is_enough(pad):
	"""Otherwise the key is not pressed or, worse, never released."""
	out, send = pad(DPAD)
	send(TOUCH, 100, 20000)
	send(TOUCH | PRESS, 100, 20000)
	assert out.keys == {Keys.KEY_UP}
	send(TOUCH, 100, 20000)
	assert not out.keys


def test_lifting_the_finger_and_releasing_at_once(pad):
	out, send = pad(DPAD)
	send(TOUCH | PRESS, 100, 20000)
	assert out.keys == {Keys.KEY_UP}
	send()
	assert not out.keys


@pytest.mark.parametrize("text", ["click(mouse())", "XY(click(mouse(Rels.REL_X)), click(mouse(Rels.REL_Y)))"])
def test_the_pointer_moves_only_while_pressed_and_never_jumps(pad, text):
	out, send = pad(text)
	send(TOUCH, 20000, 15000)
	send(TOUCH, 20100, 15000)
	send(TOUCH | PRESS, 20200, 15000)
	assert not any(any(m) for m in out.moves)
	send(TOUCH | PRESS, 20300, 15000)
	assert sum(x for x, _ in out.moves) == 100
	out.moves.clear()
	send(TOUCH, 20310, 15000)
	send(TOUCH, -9000, -9000)
	send(TOUCH | PRESS, -9000, -9000)
	assert not any(any(m) for m in out.moves)


def test_relative_stick_starts_where_the_touchpad_is_pressed(pad):
	out, send = pad("click(relXY(axis(ABS_X), axis(ABS_Y)))")
	send(TOUCH, 0, 0)
	send(TOUCH, 15000, 100)
	send(TOUCH | PRESS, 15000, 100)
	assert out.axes[Axes.ABS_X] == 0
	send(TOUCH | PRESS, 25000, 100)
	assert out.axes[Axes.ABS_X] > 5000
	send(TOUCH, 25000, 100)
	assert out.axes[Axes.ABS_X] == 0


def test_pressing_the_right_stick_is_not_pressing_the_touchpad(pad):
	out, send = pad("XY(click(axis(ABS_X)), click(axis(ABS_Y)))")
	send(TOUCH | R3, 20000, 15000)
	send(TOUCH | R3, 21000, 15000)
	assert not any(out.axes.values())
