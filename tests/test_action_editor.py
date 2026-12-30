"""Action editor smoke tests.

These construct the real ActionEditor against a stub app. They exist because
the GUI is the one part of this codebase the rest of the suite cannot reach --
importing it loads Gtk, so it was left untested, and two bugs shipped that
opening the editor would have caught immediately: a missing class attribute
that made it fail to construct at all, and effect settings being dropped
whenever anything else rebuilt the editor from its state.

Skipped without a display. Run them under `xvfb-run -a python -m pytest` to
get the coverage on a headless machine.
"""
import os

import pytest

pytestmark = pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)


def make_editor(ctype="sc2", flags=None, connected=True):
	"""Builds a real ActionEditor against a stub app.

	`flags` is what the daemon would report for the connected controller; the
	editor uses it to decide, among other things, whether the RIGHT pad slot is
	really a stick.

	`connected=False` is the switcher with no controller on it -- the pad is
	switched off, or the daemon is not running. That is a third state, distinct
	from a controller that is present but lacks a capability.
	"""
	import gi

	gi.require_version("Gtk", "3.0")
	gi.require_version("Gdk", "3.0")
	import scc_cc.actions  # noqa: F401  (import order: the GUI needs it first)
	from scc_cc.constants import ControllerFlags
	from scc_cc.gui.action_editor import ActionEditor
	from scc_cc.paths import get_share_path

	if flags is None:
		flags = ControllerFlags.HAS_RSTICK | ControllerFlags.HAS_RPAD

	class FakeController:
		def get_type(self):
			return ctype

		def get_flags(self):
			return flags

	class FakeSwitcher:
		def get_controller(self):
			return FakeController() if connected else None

	class FakeApp:
		gladepath = os.path.join(os.getcwd(), "glade")
		imagepath = os.path.join(get_share_path(), "images")
		profile_switchers = (FakeSwitcher(),)

		def __getattr__(self, name):
			return lambda *a, **kw: None

	ae = ActionEditor(FakeApp(), lambda *a: None)
	ae._modifiers_enabled = True
	return ae


@pytest.fixture
def editor():
	return make_editor()


def test_constructs(editor):
	"""It used to raise AttributeError during setup_widgets."""
	assert editor.window is not None


def test_effect_rows_follow_the_chosen_effect(editor):
	from scc_cc.modifiers import HAPTIC_EFFECT_MODIFIERS

	for i, cls in enumerate(HAPTIC_EFFECT_MODIFIERS):
		editor._cbFeedbackEffect.set_active(i)
		shown = [k for k, (trash, trash2, field, trash3)
			in editor.feedback_effect_rows.items() if field.get_visible()]
		assert shown == list(cls.PARAMS), (
			"%s shows rows %s but declares %s" % (cls.LABEL, shown, cls.PARAMS))
		assert editor.get_feedback_effect() == cls.EFFECT

		# the rows are hidden, not absent, so any show_all() further up the tree
		# would put every one of them back on screen
		editor.window.show_all()
		still_shown = [k for k, (trash, trash2, field, trash3)
			in editor.feedback_effect_rows.items() if field.get_visible()]
		assert still_shown == list(cls.PARAMS), (
			"%s revived rows %s after show_all" % (cls.LABEL, still_shown))


def test_effect_survives_a_rebuild(editor):
	"""update_modifiers() rebuilds the action from tracked state. Anything it
	does not track is silently lost the next time some other change fires it.
	"""
	from scc_cc.actions import MouseAction
	from scc_cc.constants import HapticEffect
	from scc_cc.modifiers import HAPTIC_EFFECT_MODIFIERS

	editor.builder.get_object("cbFeedback").set_active(True)
	for i, cls in enumerate(HAPTIC_EFFECT_MODIFIERS):
		if cls.EFFECT == HapticEffect.CLICK:
			continue
		editor._cbFeedbackEffect.set_active(i)
		for n, key in enumerate(cls.PARAMS):
			# via the accessor: some rows are dropdowns, not scales
			editor._set_row_value(key, 100 + n * 37)
		editor.update_modifiers()
		before = editor.generate_modifiers(MouseAction()).to_string()
		editor.update_modifiers()          # a rebuild triggered by anything else
		after = editor.generate_modifiers(MouseAction()).to_string()
		assert before == after, "%s lost its settings on rebuild" % (cls.LABEL,)
		assert cls.COMMAND in after, "%s did not survive as %s" % (cls.LABEL, cls.COMMAND)


def test_opening_the_editor_keeps_the_feedback(editor):
	"""Open a saved binding the way the GUI does, and get back what was saved.

	set_input() is the real entry point, and it is the one that broke: writing
	the effect widgets while load_modifiers was still parsing fired their
	'changed' handlers, and update_modifiers rebuilt the action from an editor
	that had not applied the feedback yet -- so the dialog came up with no
	action at all and feedback switched off.
	"""
	from scc_cc.actions import MouseAction
	from scc_cc.constants import HapticPos
	from scc_cc.modifiers import FeedbackToneModifier
	from scc_cc.profile import Profile

	action = FeedbackToneModifier(HapticPos.RIGHT, 512, 220, 300, 4, 128, MouseAction())
	editor.set_input(Profile.RPAD, action)

	assert editor.builder.get_object("entAction").get_text() == action.to_string()
	assert editor.builder.get_object("cbFeedback").get_active()
	assert editor.feedback_position == HapticPos.RIGHT
	assert editor.generate_modifiers(editor._action).to_string() == action.to_string()


def test_loading_an_effect_restores_the_widgets(editor):
	from scc_cc.actions import MouseAction
	from scc_cc.constants import HapticEffect, HapticPos
	from scc_cc.modifiers import FeedbackToneModifier
	from scc_cc.profile import Profile

	editor.set_input(Profile.RPAD,
		FeedbackToneModifier(HapticPos.RIGHT, 512, 220, 300, 4, 128, MouseAction()))

	assert editor.get_feedback_effect() == HapticEffect.TONE
	assert editor.feedback_effect == HapticEffect.TONE
	assert editor._row_value("tone_frequency") == 220
	assert editor._row_value("duration") == 300
	assert editor.feedback_params["lfo_depth"] == 128


def test_the_effect_chooser_survives_a_sleeping_controller():
	"""Editing a profile with the pad switched off is an ordinary thing to do.

	The chooser is hidden on hardware that cannot synthesise effects, which is
	right -- but "no controller attached" was being treated as "controller
	without the capability", so the whole Effect row vanished from the Feedback
	tab whenever the pad was off or the daemon was not running. Nothing about
	an absent controller says the profile is not for a Steam Controller 2.
	"""
	editor = make_editor(connected=False)
	assert editor._feedback_effects_supported, (
		"the Effect chooser disappears when no controller is attached")
	assert editor._cbFeedbackEffect.get_visible()
	assert editor._lblFeedbackEffect.get_visible()


def test_a_controller_that_cannot_do_effects_still_hides_them():
	"""The other side of it: a KNOWN incapable controller must keep hiding the
	chooser, or the fix above would just delete the feature it guards.
	"""
	editor = make_editor(ctype="ds4")
	assert not editor._feedback_effects_supported
	assert not editor._cbFeedbackEffect.get_visible()


def test_a_saved_effect_is_not_flattened_by_editing_it_offline():
	"""The part that would have been worse than a missing widget.

	Open a saved Tone with no controller attached and press OK: the binding
	must come back as a Tone, not silently rewritten to a plain click.
	"""
	from scc_cc.actions import MouseAction
	from scc_cc.constants import HapticEffect, HapticPos
	from scc_cc.modifiers import FeedbackToneModifier
	from scc_cc.profile import Profile

	editor = make_editor(connected=False)
	action = FeedbackToneModifier(HapticPos.RIGHT, 512, 220, 300, 4, 128, MouseAction())
	editor.set_input(Profile.RPAD, action)

	assert editor.feedback_effect == HapticEffect.TONE
	editor.update_modifiers()
	assert editor.generate_modifiers(editor._action).to_string() == action.to_string()


def test_preset_row_is_a_named_dropdown(editor):
	"""The firmware presets are an enumeration, not a magnitude, so they get
	names rather than a 0-255 slider.
	"""
	import gi

	gi.require_version("Gtk", "3.0")
	from gi.repository import Gtk

	from scc_cc.modifiers import HAPTIC_SCRIPTS

	trash, widget, trash2, trash3 = editor.feedback_effect_rows["script_id"]
	assert isinstance(widget, Gtk.ComboBoxText)
	for value, name in HAPTIC_SCRIPTS:
		editor._set_row_value("script_id", value)
		assert editor._row_value("script_id") == value

	# an id the firmware may have that our list does not must survive, not be
	# silently rewritten to something else
	editor._set_row_value("script_id", 0x42)
	assert editor._row_value("script_id") == 0x42


def test_numeric_rows_pair_a_slider_with_a_spin_button(editor):
	"""A slider alone cannot hit 220 Hz on a 20-1000 range: that is ~5 Hz per
	pixel. The spin button is how you land on a value exactly, and it shares the
	slider's adjustment so the two can never disagree.
	"""
	import gi

	gi.require_version("Gtk", "3.0")
	from gi.repository import Gtk

	trash, scale, field, trash2 = editor.feedback_effect_rows["tone_frequency"]
	spins = [w for w in field.get_children() if isinstance(w, Gtk.SpinButton)]
	assert len(spins) == 1
	assert spins[0].get_adjustment() is scale.get_adjustment()

	spins[0].set_value(223)
	assert editor._row_value("tone_frequency") == 223
	editor._set_row_value("tone_frequency", 447)
	assert spins[0].get_value_as_int() == 447

	# arrow keys and the spin button step by one; only Page Up/Down jumps
	adj = scale.get_adjustment()
	assert adj.get_step_increment() == 1
	assert adj.get_page_increment() > 1


@pytest.mark.parametrize(("ctype", "rstick_only", "ball_offered"), [
	("ds4", True, False),   # RIGHT is a stick: a ball there provably does nothing
	("sc2", False, True),   # RIGHT is a real touchpad: a ball is the whole point
])
def test_trackball_is_offered_only_where_it_can_work(ctype, rstick_only, ball_offered):
	"""The DS4/DS5 right STICK arrives in the right pad slot, so the editor opens
	a pad dialog for it and used to offer Trackball Mode. BallModifier steps
	aside for a stick, so the checkbox did nothing at all -- and the friction
	slider under it did nothing either.
	"""
	from scc_cc.actions import MouseAction
	from scc_cc.constants import ControllerFlags
	from scc_cc.profile import Profile

	flags = ControllerFlags.HAS_RSTICK
	if not rstick_only:
		flags |= ControllerFlags.HAS_RPAD
	ae = make_editor(ctype, flags)
	ae.set_input(Profile.RPAD, MouseAction())

	assert ae.builder.get_object("cbBallMode").get_sensitive() is ball_offered
	for name in ("sclFriction", "lblFriction", "btClearFriction"):
		if not ball_offered:
			assert not ae.builder.get_object(name).get_sensitive()


def test_the_left_pad_still_offers_a_trackball_on_a_ds4():
	"""Only the RIGHT slot is special. The DS4 touchpad and the left pad are
	real pads and must keep the option.
	"""
	from scc_cc.actions import MouseAction
	from scc_cc.constants import ControllerFlags
	from scc_cc.profile import Profile

	ae = make_editor("ds4", ControllerFlags.HAS_RSTICK)
	ae.set_input(Profile.LPAD, MouseAction())
	assert ae.builder.get_object("cbBallMode").get_sensitive()


@pytest.fixture
def previewing():
	"""An editor with 'Preview Changes Immediately' on, showing a changed action.

	Returns it with the binding as the profile would hold it, and the list of
	(before, after) that undo is built from.
	"""
	from scc_cc.actions import Action
	from scc_cc.parser import ActionParser

	def parse(text):
		return ActionParser().restart(text).parse()

	profile, marked = {"action": parse("mouse()")}, []

	def on_action_chosen(id, action, mark_changed=True):
		before, profile["action"] = profile["action"], action
		if mark_changed:
			marked.append((before.to_string(), action.to_string()))
		return before

	editor = make_editor()
	editor.ac_callback = on_action_chosen
	editor.set_input("RPAD", profile["action"], mode=Action.AC_PAD)
	editor.builder.get_object("cbPreview").set_active(True)
	editor.set_action(parse(PREVIEWED))
	assert profile["action"].to_string() == PREVIEWED, "the preview should be live"
	return editor, profile, marked


PREVIEWED = "XY(axis(Axes.ABS_X), axis(Axes.ABS_Y))"


def test_ok_after_a_preview_can_be_undone(previewing):
	"""The change was compared with its own preview, so it looked like no change
	at all and undo was not offered."""
	editor, profile, marked = previewing
	editor.on_btOK_clicked()
	assert marked == [("mouse()", PREVIEWED)]
	assert profile["action"].to_string() == PREVIEWED


def test_clear_during_a_preview_clears(previewing):
	"""Closing the window ended the preview after the binding was cleared, which
	put the old one back."""
	editor, profile, marked = previewing
	editor.on_btClear_clicked()
	assert not profile["action"]
	assert [before for before, after in marked] == ["mouse()"]


def test_closing_during_a_preview_restores_the_original(previewing):
	editor, profile, marked = previewing
	editor.close()
	assert profile["action"].to_string() == "mouse()"
	assert marked == []


def test_unticking_the_preview_restores_the_original(previewing):
	editor, profile, marked = previewing
	editor.builder.get_object("cbPreview").set_active(False)
	assert profile["action"].to_string() == "mouse()"
	assert marked == []


def parse(text):
	from scc_cc.gui.parser import GuiActionParser

	return GuiActionParser().restart(text).parse()


def test_require_click_can_be_set_for_a_mouse():
	"""It was greyed out, although the daemon can do it."""
	from scc_cc.profile import Profile

	editor = make_editor()
	editor.set_input(Profile.RPAD, parse("mouse()"))
	box = editor.builder.get_object("cbRequireClick")
	assert box.get_sensitive()
	box.set_active(True)
	assert editor.generate_modifiers(editor._action).to_string() == "click(mouse())"


@pytest.mark.parametrize("text", ["click(mouse())", "click(ball(mouse()))"])
def test_opening_and_saving_keeps_the_click(text):
	"""Opening a profile written by hand and pressing OK lost it."""
	from scc_cc.profile import Profile

	editor = make_editor()
	editor.set_input(Profile.CPAD, parse(text))
	assert editor.builder.get_object("cbRequireClick").get_active()
	assert editor.generate_modifiers(editor._action).to_string() == parse(text).to_string()


def test_require_click_is_offered_only_where_it_works():
	from scc_cc.constants import ControllerFlags as Flags
	from scc_cc.profile import Profile

	sc1, sc2 = Flags(0), Flags.HAS_RSTICK | Flags.HAS_RPAD | Flags.SEPARATE_STICK
	dualshock = Flags.HAS_CPAD | Flags.HAS_RSTICK | Flags.SEPARATE_STICK

	def offered(flags, id, connected=True):
		editor = make_editor(flags=flags, connected=connected)
		editor.set_input(id, parse("mouse()"))
		return editor.builder.get_object("cbRequireClick").get_sensitive()

	for flags in (sc1, sc2, dualshock):
		assert offered(flags, Profile.LPAD) and offered(flags, Profile.RPAD)
		assert not offered(flags, Profile.RSTICK)
	assert offered(dualshock, Profile.CPAD)
	assert offered(sc1, Profile.STICK)
	assert not offered(sc2, Profile.STICK)
	assert not offered(dualshock, Profile.STICK)
	assert offered(sc2, Profile.STICK, connected=False)
