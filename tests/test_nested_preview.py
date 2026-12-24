"""'Preview Changes Immediately' in an editor opened from another editor.

An action inside a modeshift, ring or macro is edited in a second ActionEditor,
whose callback is a local function of the outer editor. The preview passes
mark_changed=False to its callback, which those functions did not accept, so
ticking the box raised TypeError and previewed nothing.

A preview is written to the live profile, so the outer editor has to send the
whole action, and to put the original back unless the user presses OK.
"""
import os

import pytest
from test_action_editor import make_editor

pytestmark = pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)

MODE = "mode(LGRIP, mouse(), dpad(button(Keys.KEY_A)))"
MODE_PREVIEWED = "mode(LGRIP, mouse(), mouse())"
RING = "ring(0.5, dpad(button(Keys.KEY_A)), mouse())"
MACRO = "button(Keys.KEY_A); button(Keys.KEY_B)"


class Profile:
	"""What App.on_action_chosen does with a binding, without the files."""

	def __init__(self, action):
		self.action = action
		self.marked = []  # (before, after) of every change meant to last

	def on_action_chosen(self, id, action, mark_changed=True):
		before, self.action = self.action, action
		if mark_changed:
			self.marked.append((before.to_string(), action.to_string()))
		return before

	@property
	def text(self):
		return self.action.to_string()


def parse(text):
	from scc_cc.parser import ActionParser

	return ActionParser().restart(text).parse()


@pytest.fixture
def open_editor(monkeypatch):
	"""Opens an outer editor, clicks through to an inner one, returns both."""
	app = make_editor().app
	from scc_cc.actions import Action
	from scc_cc.gui.editor import Editor
	from scc_cc.gui.macro_editor import MacroEditor
	from scc_cc.gui.modeshift_editor import ModeshiftEditor
	from scc_cc.gui.ring_editor import RingEditor

	shown = []
	monkeypatch.setattr(Editor, "show", lambda self, *a: shown.append(self))

	def open_editor(kind, text):
		profile = Profile(parse(text))
		cls = {"mode": ModeshiftEditor, "nomod": ModeshiftEditor, "ring": RingEditor, "macro": MacroEditor}[kind]
		outer = cls(app, profile.on_action_chosen)
		outer.set_input("RPAD", profile.action, mode=Action.AC_BUTTON if kind == "macro" else Action.AC_PAD)
		if kind == "mode":
			outer.on_actionb_clicked(None, 0, outer.actions[0][0][0])
		elif kind == "nomod":
			outer.on_nomodbt_clicked(None)
		elif kind == "ring":
			outer.on_actionb_clicked(outer.action_widgets[0][0])
		else:
			outer.on_actionb_clicked(None, 0, outer.actions[0])
		return profile, outer, shown[-1]

	return open_editor


CASES = [
	("nomod", MODE, MODE_PREVIEWED),
	("mode", "mode(LGRIP, dpad(button(Keys.KEY_A)), mouse())", MODE_PREVIEWED),
	("ring", RING, "ring(0.5, mouse(), mouse())"),
	("macro", MACRO, "mouse(); button(Keys.KEY_B)"),
]


def preview(inner, text="mouse()"):
	inner.ac_callback(inner.id, parse(text), mark_changed=False)


def test_ticking_the_box_previews_the_whole_action(open_editor):
	"""The reported error, through the checkbox itself."""
	profile, outer, inner = open_editor("mode", "mode(LGRIP, mouse(), dpad(button(Keys.KEY_A)))")
	applied = []
	real = profile.on_action_chosen
	outer.ac_callback = lambda id, action, mark_changed=True: (applied.append(action.to_string()), real(id, action, mark_changed))[1]
	inner.builder.get_object("cbPreview").set_active(True)
	assert applied == [MODE]
	inner.builder.get_object("cbPreview").set_active(False)
	assert profile.text == MODE and profile.marked == []


@pytest.mark.parametrize("kind, text, previewed", CASES)
def test_the_outer_action_is_previewed_and_the_inner_original_returned(open_editor, kind, text, previewed):
	profile, outer, inner = open_editor(kind, text)
	before = inner.ac_callback(inner.id, parse("mouse()"), mark_changed=False)
	assert parse(profile.text).to_string() == parse(previewed).to_string()
	assert profile.marked == []
	inner.ac_callback(inner.id, before, mark_changed=False)
	assert profile.text == parse(text).to_string(), "the inner editor undoes its preview this way"


@pytest.mark.parametrize("kind, text, previewed", CASES)
def test_cancelling_the_outer_editor_restores_the_original(open_editor, kind, text, previewed):
	"""Even if the inner editor was confirmed."""
	profile, outer, inner = open_editor(kind, text)
	preview(inner)
	inner.ac_callback(inner.id, parse("mouse()"))
	outer.close()
	assert profile.text == parse(text).to_string()
	assert profile.marked == []


@pytest.mark.parametrize("kind, text, previewed", CASES)
def test_confirming_records_the_change_from_the_original(open_editor, kind, text, previewed):
	"""Undo compares with what was there before the preview."""
	profile, outer, inner = open_editor(kind, text)
	preview(inner)
	inner.ac_callback(inner.id, parse("mouse()"))
	outer.on_btOK_clicked()
	assert profile.marked == [(parse(text).to_string(), parse(previewed).to_string())]
	assert profile.text == parse(previewed).to_string(), "closing must not undo it"


@pytest.mark.parametrize("kind, text, previewed", CASES)
def test_clearing_after_a_preview_stays_cleared(open_editor, kind, text, previewed):
	profile, outer, inner = open_editor(kind, text)
	preview(inner)
	outer.on_btClear_clicked()
	assert not profile.action


def test_a_preview_leaves_the_soft_pull_level_alone(open_editor):
	"""The level is read from a slider, and used to be written into the edited
	action itself, both when loading it and when building the result."""
	text = parse("mode(RT >= 0.3, mouse(), dpad(button(Keys.KEY_A)))").to_string()
	profile, outer, inner = open_editor("nomod", text)
	assert profile.text == text, "opening the editor changed the profile"
	preview(inner)
	outer.builder.get_object("adjSoftLevel").set_value(0.6)
	assert "0.6" in outer._make_action().to_string(), "the slider stopped working after a preview"
	outer.close()
	assert profile.text == text
