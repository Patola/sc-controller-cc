# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""sccprofile: profile and menu files, the corpus in the repository, and provenance.

Clean-room: written from the documents in docs/, not from scc_cc or its tests.
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from sccprofile import (
	KEYWORDS,
	Binding,
	Generator,
	MenuItem,
	Opaque,
	Profile,
	ProfileError,
	Separator,
	SerializationError,
	Submenu,
	load_menu,
	menu_from_json,
	menu_to_json,
	multi,
	parse_action,
	save_menu,
)
from sccprofile.roundtrip import find_files, main, run

ROOT = Path(__file__).resolve().parent.parent
CORPUS = [ROOT / "default_profiles", ROOT / "profile_examples", ROOT / "default_menus"]
PACKAGE = ROOT / "sccprofile"
ACT = {"action": "button(KEY_A)"}

# Every additional key documented in profile-file.md.
EVERY_KEY = {
	**ACT, "name": "n", "X": ACT, "Y": ACT, "levels": [30, 90], "dpad": [ACT] * 4, "tilt": [ACT] * 4,
	"ring": {"inner": ACT, "outer": ACT, "radius": 0.65}, "deadzone": {"lower": 11, "upper": 22},
	"sensitivity": [1.5, 3.0], "rotate": -8, "feedback": ["BOTH", 77, 3], "feedbacktone": ["LEFT"],
	"feedbacksweep": ["RIGHT", 512], "feedbackscript": ["RIGHT", 9, 1], "smooth": [4, 0.9],
	"osd": True, "click": True, "ball": [], "circular": True, "circularabs": False,
	"modes": {"A": ACT}, "gestures": {"UD": ACT}, "doubleclick": ACT, "hold": ACT, "time": 5,
}


def test_every_documented_key_is_read_and_written():
	binding = Binding.from_json(EVERY_KEY)
	assert binding.extra == {}
	assert binding.to_json() == EVERY_KEY
	assert len(binding.actions()) == 1 + 2 + 4 + 4 + 2 + 1 + 1 + 2


@pytest.mark.parametrize("key", sorted(EVERY_KEY))
@pytest.mark.parametrize("value", [None, 7, "x", [None, 1], {"new": None}])
def test_values_of_the_wrong_shape_are_not_dropped(key, value):
	assert Binding.from_json({key: value}).to_json() == {key: value}


def test_untouched_action_is_byte_identical_even_around_the_edges():
	binding = Binding.from_json({"action": "  osd(1,'x') ;\n"})
	assert binding.to_json() == {"action": "  osd(1,'x') ;\n"}
	binding.action = binding.action.replace(keyword="osd")
	assert binding.to_json() == {"action": "osd(1, 'x')"}


def test_profile_keeps_unknown_keys_and_absent_versus_empty(tmp_path):
	obj = {"gyro": {}, "future": [1], "buttons": {"NEW": {**ACT, "k": 1}}, "stick": None, "menus": {"m": 3, "l": [4]}}
	profile = Profile.from_json(obj)
	assert "gyro" in profile.inputs
	assert "cpad" not in profile.inputs
	profile.save(tmp_path / "p")
	assert json.loads((tmp_path / "p").read_text()) == obj


@pytest.mark.parametrize("used", ["STICK", "STICKPRESS"])
def test_button_is_found_by_either_name_and_the_file_keeps_its_own(used):
	obj = {"buttons": {used: ACT, "A": {}}}
	profile = Profile.from_json(obj)
	for name in ("STICK", "STICKPRESS"):
		assert profile.button_keys(name) == [used]
		assert profile.button(name) is profile.buttons[used]
	assert profile.button_keys("B") == Profile().button_keys("STICK") == []
	assert profile.button("B") is Profile().button("STICK") is None
	assert profile.to_json() == obj


def test_file_with_both_names_of_a_button_keeps_both():
	obj = {"buttons": {"STICK": {"action": "clearosd()"}, "STICKPRESS": ACT}}
	profile = Profile.from_json(obj)
	assert profile.button_keys("STICK") == ["STICK", "STICKPRESS"]
	assert profile.button_keys("STICKPRESS") == ["STICKPRESS", "STICK"]
	assert profile.button("STICK").action_text == "clearosd()"
	assert profile.button("STICKPRESS").action_text == ACT["action"]
	assert profile.to_json() == obj
	profile = Profile.from_json({"buttons": {"STICK": None, "STICKPRESS": ACT}})
	assert profile.button("STICK") is profile.buttons["STICKPRESS"]


@pytest.mark.parametrize("prefer_source", [False, True])
def test_failed_save_leaves_the_file_alone(tmp_path, prefer_source):
	path = tmp_path / "p"
	path.write_text("before")
	profile = Profile.from_json({"buttons": {"A": ACT}})
	binding = profile.button("A")
	binding.action = multi(parse_action("OSK.close(); OSK.move()"), binding.action)
	with pytest.raises(SerializationError):
		profile.save(path, prefer_source)
	assert path.read_text() == "before"
	assert [p.name for p in tmp_path.iterdir()] == ["p"]


def test_save_replaces_the_file_and_leaves_nothing_behind(tmp_path):
	real, link = tmp_path / "real", tmp_path / "link"
	real.write_text("{}")
	real.chmod(0o600)
	link.symlink_to(real)
	Profile.from_json({"version": 1.4}).save(link)
	assert link.is_symlink()
	assert json.loads(real.read_text()) == {"version": 1.4}
	assert real.stat().st_mode & 0o777 == 0o600
	assert sorted(p.name for p in tmp_path.iterdir()) == ["link", "real"]


@pytest.mark.parametrize("text", ['{"a": 1,}', "[]", ""])
def test_a_file_that_is_not_a_profile_is_an_error(text):
	with pytest.raises(ProfileError):
		Profile.loads(text)


def test_menu_entry_kinds(tmp_path):
	menu = load_menu(ROOT / "default_menus" / "Default.menu")
	assert [type(e) for e in menu] == [Separator, Generator, Submenu, Separator, Submenu, MenuItem, MenuItem]
	assert (menu[1].rows, menu[5].id, menu[5].icon, menu[5].osd) == (3, "item4", "system/turn-off", True)
	save_menu(menu, tmp_path / "m")
	assert load_menu(tmp_path / "m") == menu


@pytest.mark.parametrize("entry", [
	{"separator": True, "name": None}, {"separator": 1}, {"submenu": None}, {"generator": "recent", "rows": "3"},
	{"id": 5, "icon": None, "new": 1, **ACT}, {"submenu": "x", "new": 1}, "text", None,
])
def test_odd_menu_entries_are_not_dropped(entry):
	assert json.dumps(menu_to_json(menu_from_json([entry])), sort_keys=True) == json.dumps([entry], sort_keys=True)


def test_repository_corpus():
	report = run(CORPUS)
	assert report.actions > 300
	assert report.unreadable == report.changed == report.not_preserved == report.data_lost == []
	# The only actions in the repository outside the documented grammar.
	assert {p.name for p, _ in report.opaque} == {".scc-osd.keyboard.sccprofile"}
	assert all("OSK." in text for _, text in report.opaque)


def test_no_prefix_of_a_real_action_is_lost_or_raises():
	texts = {t for f in find_files(CORPUS[:2]) for t in Profile.load(f).action_texts()}
	for text in texts:
		for end in range(len(text)):
			assert Binding.from_json({"action": text[:end]}).to_json() == {"action": text[:end]}


def test_harness_reports_failure_for_an_empty_corpus(tmp_path, capsys):
	assert main([str(tmp_path)]) == 1
	assert main([str(CORPUS[0])]) == 0
	assert "parse completely" in capsys.readouterr().out


def test_registry_matches_actions_md():
	text = (ROOT / "docs" / "actions.md").read_text(encoding="utf-8")
	anchors = {n for line in text.splitlines() if line.startswith("####") for n in re.findall(r'<a name="(\w+)">', line)}
	assert set(KEYWORDS) == anchors - {"and", "semicolon"}
	assert not any(isinstance(parse_action(f"{k}()"), Opaque) for k in KEYWORDS)


def test_package_only_imports_itself_and_the_standard_library():
	for path in PACKAGE.rglob("*.py"):
		for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
			names = []
			if isinstance(node, ast.Import):
				names = [alias.name for alias in node.names]
			elif isinstance(node, ast.ImportFrom) and node.level == 0:
				names = [node.module]
			assert all(n.split(".")[0] in sys.stdlib_module_names for n in names), (path.name, names)


def test_importing_it_does_not_load_scc_cc():
	code = "import sys, sccprofile, sccprofile.roundtrip; sys.exit(any(m.split('.')[0] == 'scc_cc' for m in sys.modules))"
	assert subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=False).returncode == 0
