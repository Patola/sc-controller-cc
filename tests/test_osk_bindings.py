"""Editing the on-screen keyboard's bindings must not erase them.

The page for them selected the entry for the current action and then selected
"None" on top of it, for everything but the two mouse buttons. Selecting an
entry applies it, so opening a binding and pressing OK removed it.
"""
import os
import sys

import pytest
from test_action_editor import make_editor

pytestmark = pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)

PROFILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
	"default_profiles", ".scc-osd.keyboard.sccprofile")
ENTRIES = [
	"OSK.close()", "OSK.move()", "OSK.cursor(LEFT)", "OSK.cursor(RIGHT)", "OSK.press(LEFT)", "OSK.press(RIGHT)",
	"button(Keys.BTN_LEFT)", "button(Keys.BTN_RIGHT)", "None",
]


@pytest.fixture
def parse():
	"""Global Settings and --osd register these actions before the editor opens."""
	make_editor()  # settles the Gtk version
	import scc_cc.osd.osk_actions  # noqa: F401
	from scc_cc.actions import Action
	from scc_cc.gui.parser import GuiActionParser

	Action.register_all(sys.modules["scc_cc.osd.osk_actions"], prefix="OSK")
	yield lambda text: GuiActionParser().restart(text).parse()
	Action.unregister_prefix("OSK")


def open_binding(id, action):
	from scc_cc.actions import Action

	editor, sent = make_editor(), []
	editor.ac_callback = lambda id, action, mark_changed=True: sent.append(action.to_string())
	editor.set_input(id, action, mode=Action.AC_OSK)
	return editor, sent


def page_of(editor):
	return next(c for c in editor.c_buttons if c.NAME == "osk_action")


def shown(editor):
	cb = page_of(editor).builder.get_object("cbActionType")
	return None if cb.get_active_iter() is None else cb.get_model().get_value(cb.get_active_iter(), 0)


@pytest.mark.parametrize("text", ENTRIES[:-1])
def test_opening_and_confirming_keeps_the_binding(parse, text):
	editor, sent = open_binding("STICK", parse(text))
	assert editor._selected_component is page_of(editor)
	assert shown(editor) == text
	editor.on_btOK_clicked()
	assert sent == [parse(text).to_string()]


def test_the_shipped_keyboard_profile_survives_editing(parse):
	from scc_cc.gui.parser import GuiActionParser
	from scc_cc.profile import Profile

	profile = Profile(GuiActionParser())
	profile.load(PROFILE)
	bound = {id: action for id, action in profile.buttons.items() if action}
	assert any("OSK." in action.to_string() for action in bound.values())
	for id, action in bound.items():
		text = action.to_string()
		editor, sent = open_binding(id, action)
		editor.on_btOK_clicked()
		assert sent == [text], id


def test_a_key_shows_no_entry_and_any_entry_can_be_chosen(parse):
	for text in ENTRIES:
		editor, sent = open_binding("STICK", parse("button(Keys.KEY_A)"))
		page = page_of(editor)
		editor.c_buttons[page].set_active(True)
		assert shown(editor) is None
		assert editor._action.to_string() == "button(Keys.KEY_A)"
		cb = page.builder.get_object("cbActionType")
		cb.set_active_iter(next(row.iter for row in cb.get_model() if row[0] == text))
		assert editor._action.to_string() == parse(text).to_string()
