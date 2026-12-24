# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""sccprofile: what each keyword takes, which names exist, and checking against both.

Clean-room: written from the documents in docs/, not from scc_cc or its tests.
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

from sccprofile import (
	CONTROLLER_BUTTONS,
	CONTROLLER_INPUTS,
	INPUT_KEYS,
	INPUT_NAMES,
	KEYWORDS,
	OFFERED_INPUTS,
	TOUCH_SENSORS,
	Call,
	Constant,
	OptionalGroup,
	Param,
	ParamType,
	ProblemLevel,
	String,
	check_action,
	input_name_for_code,
	match_call,
	parse_action,
	parse_action_strict,
)
from sccprofile._input_codes import ALIASES, AXES, KEYS, RELS
from sccprofile.check import _check_argument
from sccprofile.check_corpus import main, run
from sccprofile.generate_input_codes import HEADER, OUTPUT, read_header, render
from sccprofile.signatures import SIGNATURES

ROOT = Path(__file__).resolve().parent.parent
CORPUS = [ROOT / "default_profiles", ROOT / "profile_examples", ROOT / "default_menus"]
INVALID, UNDOCUMENTED = ProblemLevel.INVALID, ProblemLevel.UNDOCUMENTED

# Headings whose list of arguments is written as "action1, [action2... actionN]".
REPEATING = {"mode", "gestures", "dialog", "cycle"}


def heading_params():
	"""Yield (keyword, [(name, optional, default)]) for each form in actions.md."""
	text = (ROOT / "docs" / "actions.md").read_text(encoding="utf-8")
	for line in text.splitlines():
		for keyword, args in re.findall(r'<a name="(\w+)"></a> \1\((.*?)\)(?=, <a|\s*$)', line):
			params, depth = [], 0
			for token in re.findall(r"[\[\]]|[^\[\],]+", args):
				if token in "[]":
					depth += 1 if token == "[" else -1
				elif token.strip():
					name, _, default = (part.strip() for part in token.partition("="))
					params.append((name, depth > 0 or bool(default), default or None))
			yield keyword, params


def test_signatures_match_the_headings_in_actions_md():
	forms = list(heading_params())
	assert {k for k, _ in forms} == set(KEYWORDS) == set(SIGNATURES)
	for keyword, params in forms:
		if keyword in REPEATING:
			continue
		# These differ from their heading for a reason given in signatures.py,
		# or, for XY, in its second heading.
		if keyword in ("mouse", "trackpad"):
			params = [("axis", True, None), ("speed", True, "1")]
		elif keyword == "dpad":
			params = [(name, name != "up", default) for name, _, default in params]
		elif params == [("xaction", False, None), ("yaction", False, None)] and keyword == "XY":
			continue
		elif keyword == "type":
			params = [("text", False, None)]
		ours = []
		for signature in KEYWORDS[keyword].signatures:
			required = [id(p) for p in signature.required]
			ours.append([(p.name, id(p) not in required, p.default) for p in signature.params if not p.observed])
		# deadzone's upper default is given in profile-file.md, its mode's in the text.
		names = [[p[:2] for p in form] for form in ours]
		assert [p[:2] for p in params] in names, keyword
		form = ours[names.index([p[:2] for p in params])]
		for (name, _, default), (_, _, our_default) in zip(params, form, strict=True):
			assert default in (None, our_default), (keyword, name)


def test_every_default_is_a_value_the_parameter_accepts():
	for keyword, signatures in SIGNATURES.items():
		for param in (p for s in signatures for p in s.params):
			assert param.summary
			if param.default is not None:
				assert _check_argument(param, parse_action_strict(param.default)) == [], (keyword, param.name)


@pytest.mark.parametrize("text", [
	"button(Keys.KEY_A)", "button(BTN_A, KEY_B)", "button(KEY_A, None)", "mouse()",
	"ball(mouse)", "trackball", "mouse(ROLL)",
	"mouse(REL_WHEEL, -1)", "mouse(REL_X, 0.5)",
	"dpad(mouse())", "dpad(1, mouse(), mouse())", "dpad(mouse(), None, mouse())",
	"mode(LPADTOUCH, mouse(), RGRIPTOUCH, None)", "button(KEY_BRIGHTNESS_MAX)",
	"axis(ABS_X, 0, 32767)", "dpad(45, None, None, None, None)", "ring(0.3, mouse(), trackball())",
	"hipfire(button(KEY_A), button(KEY_B), 0.2)", "hipfire(50, 254, turnoff(), turnoff(), SENSIBLE, 1)",
	"menu('m', SAME, B, True)", "menu('m', STICK)", "dialog('q', turnoff())", "dialog(A, B, 'q', turnoff(), restart())",
	"mode(A, turnoff())", "mode(RT >= 0.5, mouse(), LGRIP, None, mouse())", "gestures(0.5, 'iUD', mouse())",
	"sens(1, mouse())", "sens(1, 2, 3, mouse())", "deadzone(1, mouse())", "deadzone(CUT, 1, 2, mouse())",
	"smooth(8.0, mouse())", "osd('x')", "osd(0, 1, 'x')", "osd(5, mouse())", "XY(mouse())", "cycle(mouse(); mouse())",
	# text from a newer version cannot be judged
	"futureaction(42)", "click(futureaction(42))", "OSK.close(); OSK.move()",
])
def test_documented_forms_have_no_problems(text):
	assert check_action(parse_action(text)) == []


@pytest.mark.parametrize("text", [
	"mouse(None)", "mouse(None, 1.0)", "button(30)", "hatup(17)", "gyro(REL_X)", "gyroabs(None, ABS_X)",
	"mode(RT, mouse())", "menu('m', DEFAULT)", "menu('m', A, SAME)", "press(button(KEY_A))",
])
def test_forms_seen_only_in_profiles_are_marked_and_not_refused(text):
	assert [p.level for p in check_action(parse_action(text))] == [UNDOCUMENTED]


@pytest.mark.parametrize(("text", "message"), [
	("button()", "button cannot take 0 arguments: expected button(button1 [, button2])"),
	("button", "'button' is not an action"),
	("button(LEFT)", "button1: expected a key or button, not 'LEFT'"),
	("button(KEY_NOSUCH)", "button1: expected a key or button, not 'KEY_NOSUCH'"),
	("button(Axes.KEY_A)", "button1: expected a key or button, not 'Axes.KEY_A'"),
	("button(99999)", "button1: expected a key or button, not '99999'"),
	("axis(REL_X)", "id: expected a gamepad axis, not 'REL_X'"),
	("dpad()", "dpad cannot take 0 arguments: expected dpad([diagonal_range,] up [, down [, left [, right]]])"),
	("dpad(45)", "up: expected an action, not '45'"),
	("menu('m', LPADTOUCH)", "confirm_button: expected a controller button or SAME, not 'LPADTOUCH'"),
	("dpad(90, None, None, None, None)", "diagonal_range: 90 is above 89"),
	("ring(0.5, mouse())", "inner: expected an action, not '0.5'"),
	("trigger(-1, mouse())", "press_level: -1 is below 0"),
	("feedback(UP, mouse())", "side: expected LEFT or RIGHT or BOTH, not 'UP'"),
	("mode(LT >= 1.5, mouse())", "button: expected a controller button or a touch sensor or a trigger threshold, not 'LT >= 1.5'"),
	("mode(A >= 0.5, mouse())", "button: expected a controller button or a touch sensor or a trigger threshold, not 'A >= 0.5'"),
	("gestures('up', mouse())", "gesture: expected a gesture, not ''up''"),
	("tap(KEY_A, 1.5)", "number: expected a whole number, not '1.5'"),
	("menu('m', A, B, true)", "show_with_release: expected a boolean, not 'true'"),
	("'text'", "''text'' is not an action"),
	("turnoff() and LEFT", "'LEFT' is not an action"),
])
def test_invalid(text, message):
	assert [(p.level, p.message) for p in check_action(parse_action(text))] == [(INVALID, message)]


def test_a_problem_says_where_it_is():
	action = parse_action("click(mode(A, button(KEY_A, LEFT), None))")
	[problem] = check_action(action)
	assert problem.node is action.args[0].args[1]
	assert problem.argument == 1


@pytest.mark.parametrize(("text", "names"), [
	("dpad(1, None, None, None, None)", ["diagonal_range", "up", "down", "left", "right"]),
	("osd(5, 'x')", ["timeout", "text"]),
	("osd(5, mouse())", ["timeout", "action"]),
	("hipfire(9, mouse(), mouse(), 0.1)", ["partialpress_level", "partialpress_action", "fullpress_action", "delay"]),
	("deadzone(1, 2, mouse())", ["lower", "upper", "action"]),
	("mode(A, None, B, None, None)", ["button", "action", "button", "action", "default"]),
	("dialog(A, 'q', None, None)", ["confirm_button", "text", "action", "action"]),
])
def test_match_call_names_each_argument(text, names):
	assert [p.name for p in match_call(parse_action(text)).params] == names


def test_match_call_without_a_match():
	assert match_call(Call("futureaction")) is None
	assert match_call(Call("turnoff", (String("x"),))) is None


def test_groups_and_choices_are_there_for_a_form():
	[sens] = KEYWORDS["sens"].signatures
	assert [p.name for p in sens.required] == ["x_axis", "action"]
	group = sens.items[1]
	assert isinstance(group, OptionalGroup)
	assert isinstance(group.items[0], Param)
	assert isinstance(group.items[1], OptionalGroup)
	[button] = KEYWORDS["button"].signatures
	assert button.params[0].types == (ParamType.KEY,)
	assert "Keys.KEY_A" in button.params[0].choices()
	assert not {"Keys.BTN_GAMEPAD", "Keys.BTN_SOUTH", "Keys.KEY_BRIGHTNESS_MAX"} & set(button.params[0].choices())
	[mode] = KEYWORDS["mode"].signatures
	assert mode.params[0].choices() == [*CONTROLLER_BUTTONS, *TOUCH_SENSORS]
	assert KEYWORDS["feedback"].signatures[0].params[0].choices() == ["LEFT", "RIGHT", "BOTH"]
	assert KEYWORDS["menu"].signatures[0].params[1].choices()[:2] == ["SAME", "A"]


def test_every_choice_is_accepted():
	for param in {p for signatures in SIGNATURES.values() for s in signatures for p in s.params}:
		for choice in param.choices():
			assert _check_argument(param, parse_action(choice)) == [], (param.name, choice)


def test_repository_corpus_agrees_with_the_signatures():
	report = run(CORPUS)
	assert report.actions > 300
	assert report.unreadable == []
	assert report.grouped(INVALID) == {}
	# Anything new here is a gap in the documents, and worth a look.
	assert set(report.grouped(UNDOCUMENTED)) == {
		("mouse", "axis: 'None' is not documented here"),
		("mode", "button: 'RT' is not documented here"),
		("gyroabs", "axis1: 'None' is not documented here"),
		("radialmenu", "confirm_button: 'DEFAULT' is not documented here"),
		("radialmenu", "cancel_button: 'SAME' is not documented here"),
	}


def test_corpus_check_exit_code(tmp_path, capsys):
	assert main([str(tmp_path)]) == 1
	assert main([str(CORPUS[0])]) == 0
	(tmp_path / "bad.sccprofile").write_text('{"gyro": {"action": "button(LEFT)"}}')
	assert main([str(tmp_path), "--show", "1"]) == 1
	assert "bad.sccprofile: button(LEFT)" in capsys.readouterr().out
	(tmp_path / "bad.sccprofile").write_bytes(b"\xff")
	assert main([str(tmp_path)]) == 1


def test_input_names():
	assert (INPUT_NAMES["KEY_ENTER"].text, INPUT_NAMES["KEY_ENTER"].code) == ("Keys.KEY_ENTER", 28)
	assert INPUT_NAMES["ABS_HAT0X"].text == "Axes.ABS_HAT0X"
	assert INPUT_NAMES["REL_WHEEL"].text == "Rels.REL_WHEEL"
	assert "KEY_BRIGHTNESS_MAX" in INPUT_NAMES
	assert not {"KEY_MAX", "KEY_CNT", "KEY_RESERVED", "ABS_MAX", "REL_CNT"} & set(INPUT_NAMES)
	assert INPUT_NAMES["BTN_A"].alias_of == INPUT_NAMES["BTN_GAMEPAD"].alias_of == "BTN_SOUTH"
	assert input_name_for_code("Keys", 0x130).name == "BTN_A"
	assert input_name_for_code("Keys", INPUT_NAMES["BTN_DIGI"].code).name == "BTN_TOOL_PEN"
	assert input_name_for_code("Rels", 999) is None


def test_offered_inputs():
	assert {group: len(names) for group, names in OFFERED_INPUTS.items()} == {
		"Keyboard": 115, "Mouse buttons": 5, "Gamepad buttons": 11, "Gamepad axes": 8, "Mouse axes": 4,
	}
	offered = [(n.namespace, n.code) for names in OFFERED_INPUTS.values() for n in names]
	assert len(offered) == len(set(offered))


def test_aliases_share_the_code_of_a_usual_name():
	for name, usual in ALIASES.items():
		assert INPUT_NAMES[name].code == INPUT_NAMES[usual].code
		assert usual not in ALIASES
	usual = [(n.namespace, n.code) for n in INPUT_NAMES.values() if n.alias_of is None]
	assert len(usual) == len(set(usual))


def test_controller_names_match_the_document():
	assert tuple(CONTROLLER_INPUTS) == INPUT_KEYS
	text = (ROOT / "docs" / "profile-file.md").read_text(encoding="utf-8")
	section = text[text.index('name="buttons"'):text.index("`STICK` is accepted")]
	assert set(CONTROLLER_BUTTONS) == set(re.findall(r"`([A-Z0-9]+)`", section))


def test_generator_reads_a_header():
	tables, aliases = read_header(
		"#define KEY_RESERVED\t\t0\n#define KEY_ONE 1 /* note */\n#define KEY_UNO KEY_ONE\n"
		"#define KEY_EINS KEY_UNO\n#define BTN_GROUP\t0x100\n#define BTN_FIRST\t0x100\n"
		"#define KEY_MAX 0x2ff\n#define KEY_CNT (KEY_MAX+1)\n#define ABS_X 0x00\n#define SW_LID 0x00\n",
	)
	assert tables["KEYS"] == {"KEY_ONE": 1, "KEY_UNO": 1, "KEY_EINS": 1, "BTN_GROUP": 256, "BTN_FIRST": 256}
	assert (tables["AXES"], tables["RELS"]) == ({"ABS_X": 0}, {})
	assert aliases == {"KEY_UNO": "KEY_ONE", "KEY_EINS": "KEY_ONE", "BTN_GROUP": "BTN_FIRST"}
	with pytest.raises(ValueError, match="KEY_ODD"):
		read_header("#define KEY_ODD (1 << 3)\n")


def test_table_is_exactly_what_the_generator_writes():
	assert OUTPUT.read_text(encoding="utf-8") == render({"KEYS": KEYS, "AXES": AXES, "RELS": RELS}, ALIASES)


@pytest.mark.skipif(not HEADER.exists(), reason="no kernel headers installed")
def test_table_agrees_with_this_machines_header():
	# The header may be older or newer than the table, so only shared names count.
	tables, _ = read_header(HEADER.read_text(encoding="utf-8"))
	for ours, theirs in ((KEYS, tables["KEYS"]), (AXES, tables["AXES"]), (RELS, tables["RELS"])):
		shared = set(ours) & set(theirs)
		assert len(shared) > len(theirs) * 0.9
		assert {n: ours[n] for n in shared} == {n: theirs[n] for n in shared}


def test_new_modules_do_not_load_scc_cc():
	code = (
		"import sys, sccprofile.check_corpus, sccprofile.generate_input_codes; "
		"sys.exit(any(m.split('.')[0] == 'scc_cc' for m in sys.modules))"
	)
	assert subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=False).returncode == 0


def test_none_is_an_action_but_other_constants_are_not():
	assert check_action(Constant("None")) == []
	assert [p.level for p in check_action(Constant("LEFT"))] == [INVALID]
