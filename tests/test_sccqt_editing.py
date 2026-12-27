# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Editing bindings, putting them into words, and which inputs a controller has. Needs no Qt.

Written without reference to `scc_cc`.
"""

import json
from pathlib import Path

import pytest

from sccprofile import Binding, Profile, parse_action
from sccqt.editing import Draft, History, binding_text, keys_text, read_input, read_text
from sccqt.looks import PRESSES, TOUCHES, find_icon, read_icons, read_look
from sccqt.words import describe, describe_binding

ROOT = Path(__file__).parent.parent
CORPUS = sorted([
	*ROOT.glob("default_profiles/*.sccprofile"), *ROOT.glob("default_profiles/.*.sccprofile"),
	*ROOT.glob("profile_examples/*.sccprofile"),
])  # fmt: skip


def keys_of(profile):
	return [*profile.inputs, *(profile.buttons or {})]


def shown(text):
	"""What a text field gives back for a text."""
	return text.replace("\r\n", "\n").replace("\xa0", " ").replace("\u2028", "\n")


# -- opening without changing ------------------------------------------------


def test_the_corpus_has_the_keyboard():
	assert ".scc-osd.keyboard.sccprofile" in [p.name for p in CORPUS]


@pytest.mark.parametrize("path", CORPUS, ids=lambda p: p.name)
def test_opening_a_binding_and_pressing_ok_changes_nothing(path):
	profile = Profile.load(path)
	before = profile.dumps()
	history = History(profile)
	for key in keys_of(profile):
		value = read_input(profile, key)
		draft = Draft(value)
		draft.set_text(shown(draft.text))
		draft.is_keys(), draft.outputs(), draft.is_json, draft.action()
		assert not draft.changed
		assert not draft.read().error  # even if the check does not like it
		assert draft.read().value is value
		describe_binding(value)
	assert profile.dumps() == before
	assert not history.modified


@pytest.mark.parametrize("path", CORPUS, ids=lambda p: p.name)
def test_every_binding_can_be_typed_again(path):
	"""Its text, whether an action or JSON, reads back as the same binding."""
	profile = Profile.load(path)
	for key in keys_of(profile):
		value = read_input(profile, key)
		name = value.name if value.name and value.to_json().keys() <= {"action", "name"} else ""
		reading = read_text(binding_text(value), name)
		assert not reading.error, (key, reading.error)
		found = reading.value.to_json() if reading.value else {}
		assert found == {k: v for k, v in value.to_json().items() if (k, v) != ("action", "")}


@pytest.mark.parametrize("path", CORPUS, ids=lambda p: p.name)
def test_changing_and_undoing_gives_back_the_same_text(path):
	profile = Profile.load(path)
	before = profile.dumps()
	history = History(profile)
	keys = keys_of(profile)
	for key in keys:
		history.change(key, None)
		history.change(key, read_text("button(Keys.KEY_A)").value)
	after = profile.dumps()
	assert after != before and history.modified
	while history.can_undo:
		history.undo()
	assert profile.dumps() == before
	assert not history.modified
	while history.can_redo:
		history.redo()
	assert profile.dumps() == after


@pytest.mark.parametrize("text", [
	" button( KEY_A ) ;", "button(KEY_A)\nbutton(KEY_B)", "type('a\xa0b')", "futureaction(42)", "button(KEY_A", "OSK.close()",
	"button(LEFT)",
])  # fmt: skip
def test_odd_text_is_kept(text):
	draft = Draft(Binding.from_json({"action": text, "name": "Odd"}))
	draft.set_text(shown(draft.text))
	assert not draft.changed
	draft.set_text("button(KEY_A)")
	assert draft.changed
	draft.set_text(shown(text))  # typed back
	assert not draft.changed and draft.text == text
	draft.name = "Even"
	assert draft.read().value.to_json() == {"action": text, "name": "Even"}
	assert draft.original.name == "Odd"


# -- undo ----------------------------------------------------------------------


def test_history_knows_what_is_in_the_file():
	profile = Profile.loads('{"buttons": {"A": {"action": "button(KEY_A)"}}}')
	history = History(profile)
	history.change("A", read_text("button(KEY_B)").value)
	history.saved()
	assert not history.modified
	history.undo()
	assert history.modified and history.can_redo
	history.redo()
	assert not history.modified
	history.undo()
	history.change("A", read_text("button(KEY_C)").value)  # what is in the file cannot come back
	assert history.modified and not history.can_redo
	history.undo()
	assert history.modified


def test_history_with_unusual_profiles():
	profile = Profile.loads('{"buttons": {"STICK": {"action": "button(KEY_A)"}, "B": 5}, "stick": [1]}')
	before = profile.dumps()
	history = History(profile)
	history.change("STICKPRESS", read_text("button(KEY_B)").value)  # keeps the name in the file
	assert profile.to_json()["buttons"]["STICK"] == {"action": "button(KEY_B)"}
	assert "STICKPRESS" not in profile.buttons
	assert binding_text(read_input(profile, "B")) == "5"
	assert binding_text(read_input(profile, "stick")) == "[\n  1\n]"
	history.change("B", None)
	history.change("stick", None)
	assert profile.to_json() == {"buttons": {"STICK": {"action": "button(KEY_B)"}}, "stick": {}}
	for _ in range(3):
		history.undo()
	assert profile.dumps() == before

	empty = Profile.loads("{}")
	history = History(empty)
	history.change("A", read_text("button(KEY_B)").value)
	history.undo()
	assert read_input(empty, "A") is None


# -- typing ----------------------------------------------------------------------


@pytest.mark.parametrize(("text", "error"), [
	("button(KEY_A", "at character 13"), ("button(LEFT)", "expected a key"), ("button()", "cannot take 0"),
	("Keys.KEY_A", "is not an action"), ('{"action": "button(KEY_A"}', "at character 13"), ('{"action"', "Line 1"),
	('{"modes": {"A": {"action": "button(LEFT)"}}}', "expected a key"),
])  # fmt: skip
def test_mistakes_are_reported(text, error):
	reading = read_text(text)
	assert error in reading.error
	assert reading.value is None


def test_what_is_not_known_is_a_warning():
	for text in ("buton(KEY_A)", "OSK.close()", '{"action": "button(KEY_A)", "future": 1}'):
		reading = read_text(text)
		assert not reading.error and reading.warning and reading.value
	assert read_text("buton(KEY_A)").value.action_text == "buton(KEY_A)"


def test_nothing():
	assert read_text("  ").value is None
	assert read_text("", "Name").value.to_json() == {"name": "Name"}
	assert read_text("None").value.action_text == "None"


def test_choosing_on_the_picture():
	draft = Draft(Binding.from_json({"action": "button(BTN_SOUTH)", "name": "Jump"}))
	assert draft.outputs() == ["A"] and draft.is_keys()  # another name for the same button
	draft.choose("button(Keys.BTN_B)")
	assert draft.outputs() == ["B"]
	assert draft.read().value.to_json() == {"action": "button(Keys.BTN_B)", "name": "Jump"}
	both = Draft(Binding.from_json({"action": "button(BTN_LEFT) and button(BTN_X)"}))
	assert both.outputs() == ["MOUSE1", "X"]
	key = Draft(Binding.from_json({"action": "button(KEY_Q)"}))
	assert key.outputs() == [] and key.is_keys()
	for action in ("hold(button(BTN_A))", "button(BTN_A); button(BTN_B)", "button(KEY_A, KEY_B)", "OSK.close()"):
		other = Draft(Binding.from_json({"action": action}))
		assert other.outputs() == [] and not other.is_keys()


def test_a_binding_with_more_than_an_action():
	json_text = {"action": "mouse()", "modes": {"A": {"action": "button(BTN_A)"}}, "name": "Aim", "future": [1]}
	binding = Binding.from_json(json_text)
	draft = Draft(binding)
	assert draft.is_json and not draft.is_keys() and json.loads(draft.text) == json_text
	assert draft.outputs() == []
	draft.choose("button(Keys.BTN_A)")
	assert draft.read().value.to_json() == {"action": "button(Keys.BTN_A)", "name": "Aim"}
	assert binding.to_json() == json_text


def test_grabbed_keys():
	assert keys_text([29, 46, 29]) == "button(Keys.KEY_LEFTCTRL) and button(Keys.KEY_C)"
	assert keys_text([99999]) == ""


# -- words -----------------------------------------------------------------------


@pytest.mark.parametrize(("action", "words"), [
	("button(Keys.KEY_ENTER)", "Enter"),
	("button(KEY_LEFTALT) and button(KEY_F4)", "Left Alt + F4"),
	("button(BTN_SOUTH)", "Gamepad A"),
	("button(30)", "A"),
	("button(KEY_A); sleep(0.5); button(KEY_B)", "A, then wait 0.5 s, then B"),
	("smooth(8, 0.78, 2.0, feedback(RIGHT, 256, ball(mouse())))", "Mouse, as a trackball"),
	("XY(axis(Axes.ABS_X), raxis(Axes.ABS_Y))", "Gamepad left stick"),
	("dpad(button(KEY_UP), button(KEY_DOWN), button(KEY_LEFT), button(KEY_RIGHT))", "Arrow keys"),
	("hold(menu('Default.menu'), button(KEY_A))", "A · Hold: Menu “Default”"),
	("mode(RT >= 0.7, mouse(), None)", "With Right trigger at 70%: Mouse"),
	("name('Jump', button(KEY_SPACE))", "Jump"),
	("None", "Not set"),
	("futureaction( 42 )", "futureaction( 42 )"),
	("button(KEY_A", "button(KEY_A"),
	("button(LEFT)", "button(LEFT)"),
])  # fmt: skip
def test_words(action, words):
	assert describe(parse_action(action)) == words


def test_words_of_a_whole_binding():
	parts = {"action": "mouse()", "modes": {"A": {"action": "button(BTN_A)"}}, "hold": {"action": "button(KEY_A)"}}
	assert describe_binding(Binding.from_json(parts)) == "Mouse · Hold: A · With A button: Gamepad A"
	axes = {"X": {"action": "axis(ABS_RX)"}, "Y": {"action": "raxis(ABS_RY)"}}
	assert describe_binding(Binding.from_json(axes)) == "Gamepad right stick"
	assert describe_binding(None) == describe_binding(Binding()) == "Not set"


# -- the inputs of a controller ----------------------------------------------------


@pytest.mark.parametrize(("config", "flags", "has", "lacks"), [
	("sc-config.json", 0, "pad_left pad_right stick LPAD RPAD STICKPRESS LGRIP gyro", "rstick dpad cpad LGRIP2 DOTS LSTICKTOUCH"),
	("sc2.config.json", 145, "rstick RSTICKPRESS dpad LGRIP2 LGRIPTOUCH RSTICKTOUCH DOTS gyro", "cpad CPADPRESS"),
	("deck.config.json", 145, "rstick RSTICKPRESS dpad LGRIP2 RSTICKTOUCH DOTS gyro", "cpad LGRIPTOUCH"),
	("ds4-config.json", 41, "cpad CPADPRESS gyro trigger_left STICKPRESS", "LGRIP RGRIP LGRIP2 rstick dpad DOTS"),
	("x360-config.json", 33, "trigger_left stick pad_right", "gyro cpad LGRIP"),
	("", 0, "gyro stick LGRIP", "rstick"),
	("missing.json", 0, "gyro stick LGRIP", "rstick"),
])  # fmt: skip
def test_inputs(config, flags, has, lacks):
	look = read_look(config, flags, str(ROOT))
	assert set(has.split()) <= look.inputs
	assert not set(lacks.split()) & look.inputs
	assert {"A", "B", "X", "Y", "BACK", "START", "C", "LB", "RB"} <= look.inputs
	# Every input is somewhere in the window
	placed = [k for keys in look.places().values() for k in keys]
	placed += [k for key in placed for k in look.inside(key)]
	assert sorted(placed) == sorted(look.inputs)
	assert Path(look.picture).is_file()
	assert all(look.icon(k) for k in look.inputs - set(PRESSES.values()))


def test_places():
	"""As in the GTK interface."""
	sc2, sc = read_look("sc2.config.json", 145, str(ROOT)), read_look("sc-config.json", 0, str(ROOT))
	assert sc2.places() == {
		"leftTop": ["trigger_left", "LB", "dpad", "LGRIP", "LGRIP2", "BACK", "C"],
		"leftBottom": ["Y", "X"],
		"rightTop": ["trigger_right", "RB", "RGRIP", "RGRIP2", "START", "DOTS"],
		"rightBottom": ["B", "A"],
		"centre": ["gyro"],
		"bottom": ["LGRIPTOUCH", "pad_left", "stick", "rstick", "pad_right", "RGRIPTOUCH"],
	}
	assert sc2.inside("stick") == {PRESSES["stick"]: "Pressed", TOUCHES["stick"]: "Touched"}
	assert sc.places()["bottom"] == ["pad_left", "stick", "pad_right"]
	assert "C" in sc.places()["rightTop"]
	assert sc.inside("stick") == {PRESSES["stick"]: "Pressed"}


def test_icon_of_a_controller(tmp_path):
	"""Chosen in the configuration, or the first that is free for the type."""

	def icon(*args, **kwargs):
		return Path(find_icon(*args, config_dir=tmp_path, shared_data=str(ROOT), **kwargs)).name

	assert read_icons(tmp_path) == {}
	(tmp_path / "config.json").write_text(json.dumps({"controllers": {
		"1:2": {"icon": "sc2-1.svg"}, "ds4": {"icon": None}, "x": 5, "y": {"icon": "../../secret.svg"},
	}}))  # fmt: skip
	assert read_icons(tmp_path) == {"1:2": "sc2-1.svg"}
	assert icon("sc2-1.svg", "sc2") == "sc2-1.svg"
	assert icon("", "sc2", taken=frozenset({"sc2-0.svg"})) == "sc2-1.svg"
	assert icon("gone.svg", "ds5bt_hidraw") == "ds5-0.svg"
	assert icon("", "deck", taken=frozenset({"deck-0.svg"})) == "deck-0.svg"
	assert icon("", "new kind") == "unknown.svg"
	(tmp_path / "controller-icons").mkdir()
	(tmp_path / "controller-icons/mine.svg").write_text("<svg/>")
	assert icon("mine.svg", "sc2") == "mine.svg"
	assert find_icon("", "sc2", tmp_path, str(tmp_path)) == ""


def test_images_and_labels():
	sc2, ds4 = read_look("sc2.config.json", 145, str(ROOT)), read_look("ds4-config.json", 41, str(ROOT))
	assert Path(sc2.button_images()["DOTS"]).name == "sc2_DOTS.svg"
	assert sc2.icon("LGRIP").endswith("images/sc2/LGRIP.svg")
	assert (sc2.label("LGRIP"), sc2.label("LGRIP2")) == ("L4 paddle", "L5 paddle")
	assert (ds4.label("A"), ds4.label("pad_right"), ds4.label("RPAD")) == (
		"Cross button", "Right stick", "Right stick, pushed in",
	)  # fmt: skip
	assert "DOTS" not in ds4.button_images()
	assert read_look("remotepad.json", 0, str(ROOT)).button_images() == {}


@pytest.mark.parametrize("text", [
	"", "[]", "{", '{"gui": 5, "buttons": 5, "axes": "x", "gyros": 1}',
	'{"gui": {"background": "../x", "buttons": [1, null, "a/b"]}, "buttons": {"1": null}, "axes": {"0": {"min": 1}}}',
])  # fmt: skip
def test_damaged_description(tmp_path, text):
	path = tmp_path / "pad.json"
	path.write_text(text)
	look = read_look(str(path), 0, str(ROOT))
	assert look.background == "sc"
	assert "A" in look.inputs


def test_description_of_a_registered_controller(tmp_path):
	path = tmp_path / "hid-pad.json"
	path.write_text(json.dumps({
		"gui": {"background": "psx", "buttons": ["CROSS"]}, "buttons": {"288": "LPADPRESS", "289": "RGRIP2"},
		"axes": {"0": {"axis": "stick_y", "min": 0}, "1": "rtrig"}, "gyros": True,
	}))  # fmt: skip
	look = read_look(str(path), 33, str(ROOT))
	assert {"stick", "trigger_right", "gyro", "RGRIP2", "LPAD"} <= look.inputs
	assert not {"pad_left", "trigger_left", "LGRIP"} & look.inputs
	assert look.picture.endswith("psx.svg")
	assert look.button_images().keys() == {"A"}


def test_without_the_daemons_directory(tmp_path, monkeypatch):
	monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path))
	assert read_look("sc2.config.json", 0, "").picture == ""
	(tmp_path / "scc-cc").mkdir()
	(tmp_path / "scc-cc/images").symlink_to(ROOT / "images")
	assert read_look("sc2.config.json", 0, "").picture.endswith("sc2.svg")
