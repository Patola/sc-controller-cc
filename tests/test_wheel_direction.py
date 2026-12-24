"""Which way a button turns the scroll wheel.

`mouse(REL_WHEEL, 1)` on a button is wheel up: the editor writes it for the
upper half of the wheel in its picture, and the Steam importer for scroll_up.
It scrolled down, because pads need the vertical wheel turned around and
buttons went through the same code.
"""
import pytest

try:
	from scc_cc.actions import MouseAction
	from scc_cc.constants import FE_STICK, LEFT, SCButtons
	from scc_cc.foreign.vdf import VDFProfile
	from scc_cc.gui.area_to_action import AREA_TO_ACTION
	from scc_cc.parser import ActionParser
	from scc_cc.uinput import Mouse, Rels
except (ImportError, OSError) as e:
	pytest.skip("daemon unavailable: %s" % (e,), allow_module_level=True)


class RecordingMouse(Mouse):
	"""Everything of the real one, except for the device."""

	def __init__(self):
		self.sent = []
		self.updateParams()
		self.updateScrollParams()
		self.reset()

	def __del__(self):
		pass

	def relEvent(self, rel, val):
		self.sent.append((rel, val))

	def synEvent(self):
		pass


class FakeMapper:
	"""Sends the wheel on at once, as the real one does at the end of a frame."""

	def __init__(self):
		self.mouse = RecordingMouse()
		self.force_event = set()
		self.touched = True

	def mouse_wheel(self, wx, wy):
		self.mouse.scrollEvent(wx, wy)

	def is_touched(self, what):
		return self.touched

	was_touched = is_touched


@pytest.fixture
def mapper():
	return FakeMapper()


def parse(text):
	return ActionParser().restart(text).parse()


def press(mapper, action):
	action.button_press(mapper)
	action.button_release(mapper)
	return mapper.mouse.sent


@pytest.mark.parametrize("text, expected", [
	("mouse(Rels.REL_WHEEL, 1)", (Rels.REL_WHEEL, 1)),
	("mouse(Rels.REL_WHEEL)", (Rels.REL_WHEEL, 1)),
	("mouse(Rels.REL_WHEEL, -1)", (Rels.REL_WHEEL, -1)),
	("mouse(Rels.REL_HWHEEL, 1)", (Rels.REL_HWHEEL, 1)),
	("mouse(Rels.REL_HWHEEL, -1)", (Rels.REL_HWHEEL, -1)),
])
def test_a_button_turns_the_wheel_one_step_the_way_it_says(mapper, text, expected):
	assert press(mapper, parse(text)) == [expected]


def test_the_editor_picture(mapper):
	"""MOUSE4 is drawn above the middle button, MOUSE5 below it."""
	for area, direction in (("MOUSE4", 1), ("MOUSE5", -1)):
		cls, *params = AREA_TO_ACTION[area]
		assert press(FakeMapper(), cls(*params)) == [(Rels.REL_WHEEL, direction)]


def test_a_steam_profile():
	for binding, direction in (("scroll_up", 1), ("scroll_down", -1)):
		action = VDFProfile().parse_action("mouse_wheel " + binding)
		assert press(FakeMapper(), action) == [(Rels.REL_WHEEL, direction)]


def test_pads_and_sticks_are_unchanged(mapper):
	"""Only buttons were wrong. These directions are the ones they always had."""
	action = MouseAction(Rels.REL_WHEEL)
	action.pad(mapper, 0, LEFT)
	action.pad(mapper, 20000, LEFT)
	assert {val for rel, val in mapper.mouse.sent} == {-1}

	stick = FakeMapper()
	for _ in range(100):
		MouseAction(Rels.REL_WHEEL).axis(stick, 32000, FE_STICK)
	assert {val for rel, val in stick.mouse.sent} == {-1}
