"""Editing what pressing a stick or pad does must show up on its widget.

A press has no widget of its own: it is the second line of the stick's or the
pad's. The right stick's was saved but not redrawn, so the main window went on
saying "Pressed: (not set)" until the profile was loaded again.
"""
import os

import pytest

pytestmark = pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)


@pytest.fixture
def editor():
	gi = pytest.importorskip("gi")
	gi.require_version("Gtk", "3.0")
	gi.require_version("Rsvg", "2.0")
	from gi.repository import Gtk

	from scc_cc.gui.binding_editor import BindingEditor
	from scc_cc.parser import TalkingActionParser
	from scc_cc.profile import Profile

	buttons = {"bt" + name: Gtk.Button() for name in ("STICK", "RSTICK", "LPAD", "RPAD", "CPAD")}

	class Builder:
		def get_object(self, name):
			return buttons.get(name)

	class Editor(BindingEditor):
		def __init__(self):
			super().__init__(self)
			self.imagepath = "images"
			self.builder = Builder()
			self.current = Profile(TalkingActionParser())
			self.create_binding_buttons()

	return Editor()


@pytest.mark.parametrize(("press", "widget"), [
	("STICKPRESS", "STICK"),
	("RSTICKPRESS", "RSTICK"),
	("LPAD", "LPAD"),
	("RPAD", "RPAD"),
	("CPADPRESS", "CPAD"),
])
def test_editing_a_press_redraws_the_widget_showing_it(editor, press, widget):
	from scc_cc.actions import ButtonAction, NoAction
	from scc_cc.constants import SCButtons
	from scc_cc.uinput import Keys

	label = editor.button_widgets[widget].pressed
	unset = label.get_text()
	button = getattr(SCButtons, press)

	before = editor.set_action(editor.current, button, ButtonAction(Keys.KEY_U))
	assert label.get_text() == "Pressed: U"

	# Undo goes the same way.
	assert isinstance(before, NoAction)
	editor.set_action(editor.current, button, before)
	assert label.get_text() == unset
