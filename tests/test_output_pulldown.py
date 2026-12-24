"""The output pulldowns must not show a choice that is not in use.

Switching from a D-pad binding to "Joystick / Mouse" showed "Left Stick", the
first entry, while the binding was still the D-pad. Choosing "Left Stick" then
did nothing, because it was already selected and GTK reports only changes, and
OK saved the D-pad. The gyro page did the same with "Mouse (Desktop)".
"""
import os

import pytest
from test_action_editor import make_editor

pytestmark = pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)

DPAD = "dpad(button(Keys.KEY_UP), button(Keys.KEY_DOWN))"
LSTICK = "XY(axis(Axes.ABS_X), raxis(Axes.ABS_Y))"


def open_page(id, text, page):
	"""Opens a binding, then switches to another page, as clicking its tab does."""
	editor = make_editor()
	from scc_cc.parser import ActionParser

	editor.set_input(id, ActionParser().restart(text).parse())
	return editor, switch(editor, page)


def switch(editor, page):
	component = next(c for c in editor.c_buttons if c.NAME == page)
	editor.c_buttons[component].set_active(True)
	return component


def shown(component, combo):
	cb = component.builder.get_object(combo)
	return None if cb.get_active_iter() is None else cb.get_model().get_value(cb.get_active_iter(), 2)


def choose(component, combo, key):
	"""What a click on an entry does: nothing at all if it is already active."""
	cb = component.builder.get_object(combo)
	cb.set_active_iter(next(row.iter for row in cb.get_model() if row[2] == key))


@pytest.mark.parametrize("id", ["RSTICK", "STICK", "RPAD"])
@pytest.mark.parametrize("text", [DPAD, "gestures('UD', button(Keys.KEY_A))", "XY(axis(Axes.ABS_X), axis(Axes.ABS_Z))"])
def test_left_stick_can_be_chosen_after_another_kind_of_binding(id, text):
	editor, page = open_page(id, text, "axis_action")
	before = editor._action.to_string()
	assert shown(page, "cbAxisOutput") is None
	assert editor._action.to_string() == before, "looking at the page must not change the binding"
	choose(page, "cbAxisOutput", "lstick")
	assert editor._action.to_string() == LSTICK
	assert editor.builder.get_object("cbPreview").get_sensitive()


def test_an_action_without_an_entry_of_its_own_shows_none():
	"""The page accepts this one, but the list has nothing for it."""
	hat = "XY(axis(Axes.ABS_HAT0X), axis(Axes.ABS_HAT0Y))"
	editor, page = open_page("RPAD", hat, "axis_action")
	assert shown(page, "cbAxisOutput") is None
	assert editor._action.to_string() == hat


@pytest.mark.parametrize("key, text", [
	("lstick", LSTICK), ("rstick", "XY(axis(Axes.ABS_RX), raxis(Axes.ABS_RY))"), ("none", "None"), ("mouse", "mouse()"),
])
def test_a_matching_action_is_still_shown(key, text):
	editor, page = open_page("RPAD", text, "axis_action")
	assert shown(page, "cbAxisOutput") == key


def test_coming_back_does_not_rewrite_the_binding():
	"""Built on the "Per Axis" page, this has an unreversed Y, unlike the entry."""
	from scc_cc.parser import ActionParser

	text = "XY(axis(Axes.ABS_X), axis(Axes.ABS_Y))"
	editor, page = open_page("RPAD", DPAD, "axis_action")
	switch(editor, "per_axis")
	editor.set_action(ActionParser().restart(text).parse())
	switch(editor, "axis_action")
	assert editor._action.to_string() == text


@pytest.mark.parametrize("text", [
	"XY(mouse(Rels.REL_HWHEEL), mouse(Rels.REL_WHEEL))",  # the entry adds ball()
	"XY(axis(Axes.ABS_RX), axis(Axes.ABS_RY))",  # the entry reverses Y
])
def test_opening_a_binding_does_not_rewrite_it(text):
	"""Showing the matching entry also applied it, so OK saved a different action."""
	editor, page = open_page("RPAD", text, "axis_action")
	assert shown(page, "cbAxisOutput") is not None
	assert editor.generate_modifiers(editor._action, False).to_string() == text


@pytest.mark.parametrize("text", ["tilt(button(Keys.KEY_A))", "gyro(Axes.ABS_X)"])
def test_gyro_mouse_can_be_chosen_after_another_kind_of_binding(text):
	editor, page = open_page("GYRO", text, "gyro_action")
	before = editor._action.to_string()
	assert shown(page, "cbMode") is None
	page.builder.get_object("cbYawRoll").set_active(1)
	page.modifier_updated()
	assert editor._action.to_string() == before, "nothing is chosen yet"
	choose(page, "cbMode", "mouse")
	assert "mouse(" in editor._action.to_string()


def test_a_matching_gyro_action_is_still_shown():
	editor, page = open_page("GYRO", "gyro(Axes.ABS_X, None, Axes.ABS_Y)", "gyro_action")
	assert shown(page, "cbMode") == "left"
