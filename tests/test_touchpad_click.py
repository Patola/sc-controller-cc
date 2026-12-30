"""click() on pads, through the real mapper.

On the centre touchpad it asked for a button that does not exist, so every touch
raised an error and the binding did nothing. On the pads of the Steam
Controllers, releasing the pad made the pointer jump.
"""
from types import SimpleNamespace

import pytest

from scc_cc.constants import CPAD, LEFT, RIGHT, ControllerFlags, SCButtons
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


class Controller(FakeController):
	def __init__(self, flags):
		super().__init__(0)
		self.flags = flags

	def get_gyro_enabled(self):
		return False


DUALSENSE = ControllerFlags.HAS_CPAD | ControllerFlags.HAS_RSTICK | ControllerFlags.SEPARATE_STICK
SC1 = ControllerFlags(0)
SC2 = ControllerFlags.HAS_RSTICK | ControllerFlags.HAS_RPAD | ControllerFlags.SEPARATE_STICK
AXES = {CPAD: "cpad", LEFT: "lpad", RIGHT: "rpad"}


def state(what, buttons=0, x=0, y=0):
	inputs = ("stick", "rstick", "lpad", "rpad", "cpad")
	values = dict.fromkeys(["ltrig", "rtrig", *(f"{i}_{axis}" for i in inputs for axis in "xy")], 0)
	values |= {AXES[what] + "_x": x, AXES[what] + "_y": y}
	return SimpleNamespace(buttons=buttons, **values)


@pytest.fixture
def pad():
	"""pad(text) binds the touchpad and returns outputs and a function to send a state."""
	def bind(text, what=CPAD, flags=DUALSENSE):
		mapper = Mapper(Profile(ActionParser()), Scheduler(), keyboard=False, mouse=False, gamepad=False)
		out = mapper.keyboard = mapper.mouse = mapper.gamepad = Outputs()
		mapper._testing = True  # raise errors
		mapper.profile.pads[what] = ActionParser().restart(text).parse().compress()
		controller = Controller(flags)
		mapper.set_controller(controller)
		last = [state(what)]

		def send(buttons=0, x=0, y=0):
			old, last[0] = last[0], state(what, buttons, x, y)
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


@pytest.mark.parametrize("flags", [SC1, SC2], ids=["sc", "sc2"])
@pytest.mark.parametrize(("what", "touch", "press"), [
	(LEFT, SCButtons.LPADTOUCH, SCButtons.LPAD),
	(RIGHT, SCButtons.RPADTOUCH, SCButtons.RPAD),
])
class TestSteamControllerPads:
	@pytest.mark.parametrize("text", ["click(mouse())", "XY(click(mouse(Rels.REL_X)), click(mouse(Rels.REL_Y)))"])
	def test_the_pointer_does_not_jump(self, pad, text, flags, what, touch, press):
		out, send = pad(text, what, flags)
		send(touch, 20000, 15000)
		send(touch | press, 20200, 15000)
		send(touch | press, 20300, 15000)
		assert sum(x for x, _ in out.moves) == 100
		out.moves.clear()
		send(touch, 20310, 15000)
		send(touch, -9000, -9000)
		send(touch | press, -9000, -9000)
		assert not any(any(m) for m in out.moves)

	def test_a_finger_that_does_not_move_is_enough(self, pad, flags, what, touch, press):
		out, send = pad(DPAD, what, flags)
		send(touch, 100, 20000)
		assert not out.keys
		send(touch | press, 100, 20000)
		assert out.keys == {Keys.KEY_UP}
		send(touch, 100, 20000)
		assert not out.keys


def test_pressing_the_right_pad_is_not_pressing_the_left_one(pad):
	out, send = pad("XY(click(axis(ABS_X)), click(axis(ABS_Y)))", LEFT, SC2)
	send(SCButtons.LPADTOUCH | SCButtons.RPAD, 20000, 15000)
	send(SCButtons.LPADTOUCH | SCButtons.RPAD, 21000, 15000)
	assert not any(out.axes.values())
