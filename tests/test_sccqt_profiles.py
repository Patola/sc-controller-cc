# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Finding, opening and saving profiles in the Qt interface. Needs no Qt.

Written without reference to `scc_cc`.
"""

import ast
import json
import os
from pathlib import Path

import pytest

from sccqt import profiles
from sccqt.profiles import ProfileFile, ProfileFileError, list_profiles

ROOT = Path(__file__).parent.parent
CORPUS = sorted([*ROOT.glob("default_profiles/*.sccprofile"), *ROOT.glob("profile_examples/*.sccprofile")])
TEXT = '{"buttons": {"A": {"action": "button(KEY_A)"}}, "version": 1.4}'


@pytest.fixture
def dirs(tmp_path, monkeypatch):
	"""The user's directory, not made yet, and the installed one with Desktop in it."""
	monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
	monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "share"))
	installed = tmp_path / "share/scc-cc/default_profiles"
	installed.mkdir(parents=True)
	(installed / "Desktop.sccprofile").write_text(TEXT)
	return tmp_path / "config/scc-cc/profiles", installed


def test_never_imports_scc_cc():
	"""The program is MIT and must stay separate from the GPL package."""
	for file in (ROOT / "sccqt").glob("*.py"):
		for node in ast.walk(ast.parse(file.read_text())):
			names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
			if isinstance(node, ast.ImportFrom):
				names = [node.module or ""]
			assert not [n for n in names if n.split(".")[0] == "scc_cc"], file


def test_list(dirs):
	user, installed = dirs
	assert [e.target for e in list_profiles()] == ["Desktop"]
	user.mkdir(parents=True)
	for name in ("b.sccprofile", "A game.sccprofile", ".hidden.sccprofile", "try.mod", "two\nlines.sccprofile"):
		(user / name).write_text(TEXT)
	(installed / " padded.sccprofile").write_text(TEXT)
	found = list_profiles()
	assert [(e.name, e.installed) for e in found] == [
		("A game", False), ("b", False), (" padded", True), ("Desktop", True),
	]  # fmt: skip
	# The daemon drops spaces around a name, so this one needs its path
	assert found[2].target == str(installed / " padded.sccprofile")


def test_installed_profile_with_the_name_of_a_user_profile(dirs):
	"""Its name would give the user's, so it is chosen by path."""
	user, installed = dirs
	user.mkdir(parents=True)
	(user / "Desktop.sccprofile").write_text(TEXT)
	assert [e.target for e in list_profiles()] == [
		str(user / "Desktop.sccprofile"),
		str(installed / "Desktop.sccprofile"),
	]


def test_list_with_the_directory_from_the_daemon(dirs, tmp_path):
	"""The usual places are not looked at then."""
	user, usual = dirs
	(usual / "Not this.sccprofile").write_text(TEXT)
	installed = tmp_path / "source folder/default_profiles"
	installed.mkdir(parents=True)
	user.mkdir(parents=True)
	for path in (user / "Desktop.sccprofile", installed / "Desktop.sccprofile", installed / "XBox.sccprofile"):
		path.write_text(TEXT)
	assert [e.target for e in list_profiles(str(installed.parent))] == [
		str(user / "Desktop.sccprofile"),
		str(installed / "Desktop.sccprofile"),
		"XBox",
	]
	assert [e.name for e in list_profiles(str(tmp_path / "missing"))] == ["Desktop"]


@pytest.mark.parametrize("source", CORPUS, ids=lambda p: p.stem)
def test_saving_keeps_the_meaning(source, tmp_path):
	path = tmp_path / source.name
	path.write_bytes(source.read_bytes())
	opened = ProfileFile(path)
	opened.save()
	opened.save()
	assert json.loads(path.read_text()) == json.loads(source.read_text())
	# Sorted, because saving sorts the keys of the file
	assert sorted(ProfileFile(path).profile.action_texts()) == sorted(ProfileFile(source).profile.action_texts())


def test_corpus_is_there():
	assert len(CORPUS) > 10


def test_failed_save_leaves_the_old_file(tmp_path, monkeypatch):
	path = tmp_path / "x.sccprofile"
	path.write_text(TEXT)
	opened = ProfileFile(path)

	def full(fd):
		raise OSError(28, "No space left on device")

	monkeypatch.setattr(os, "fsync", full)
	with pytest.raises(ProfileFileError, match="No space left"):
		opened.save()
	assert path.read_text() == TEXT
	assert os.listdir(tmp_path) == ["x.sccprofile"]


def test_save_does_not_undo_the_changes_of_another_program(tmp_path):
	path = tmp_path / "x.sccprofile"
	path.write_text(TEXT)
	opened = ProfileFile(path)
	path.write_text("{}")
	with pytest.raises(ProfileFileError, match="changed by another program"):
		opened.save()
	assert path.read_text() == "{}"
	path.unlink()
	opened.save()  # nothing left to lose
	assert json.loads(path.read_text()) == json.loads(TEXT)


def test_installed_profiles_are_never_written(dirs, tmp_path):
	user, installed = dirs
	user.mkdir(parents=True)
	target = installed / "Desktop.sccprofile"
	link = user / "Link.sccprofile"
	link.symlink_to(target)
	elsewhere = tmp_path / "AppImage/default_profiles/Desktop.sccprofile"
	elsewhere.parent.mkdir(parents=True)
	elsewhere.write_text(TEXT)
	for path in (target, link, elsewhere):
		opened = ProfileFile(path)
		assert opened.installed
		with pytest.raises(ProfileFileError, match="came with the program"):
			opened.save()
	with pytest.raises(ProfileFileError, match="came with the program"):
		ProfileFile(target).save_as("Link", replace=True)
	assert target.read_text() == elsewhere.read_text() == TEXT


def test_directory_from_the_daemon_is_never_written(dirs, tmp_path):
	"""Also when only the daemon's word tells that a file is installed."""
	user, _ = dirs
	user.mkdir(parents=True)
	store, shared = tmp_path / "store", tmp_path / "shared"
	store.mkdir()
	shared.mkdir()
	(shared / "default_profiles").symlink_to(store)
	target = store / "Desktop.sccprofile"
	target.write_text(TEXT)
	(user / "Link.sccprofile").symlink_to(target)

	opened = ProfileFile(target)
	assert not opened.installed
	with pytest.raises(ProfileFileError, match="came with the program"):
		opened.save(str(shared))
	with pytest.raises(ProfileFileError, match="came with the program"):
		opened.save_as("Link", replace=True, shared_data=str(shared))
	opened.check_installed(str(shared))
	opened.check_installed("")  # the connection was lost
	assert opened.installed
	with pytest.raises(ProfileFileError, match="came with the program"):
		opened.save()
	assert target.read_text() == TEXT
	opened.save_as("Copy")
	assert not opened.installed
	opened.save(str(shared))


def test_save_as(dirs):
	user, installed = dirs
	opened = ProfileFile(installed / "Desktop.sccprofile")
	opened.save_as(" My copy.sccprofile ")
	assert opened.path == user / "My copy.sccprofile"
	assert not opened.installed
	opened.save()
	with pytest.raises(ProfileFileError, match="already is a profile"):
		opened.save_as("My copy")
	opened.save_as("My copy", replace=True)
	assert [e.name for e in list_profiles()] == ["My copy", "Desktop"]


@pytest.mark.parametrize("name", ["", "  ", ".sccprofile", "../x", "a/b", ".x", "a\nb", "x" * 300, "\udcff"])
def test_save_as_refuses_bad_names(dirs, name):
	user, installed = dirs
	opened = ProfileFile(installed / "Desktop.sccprofile")
	with pytest.raises(ProfileFileError):
		opened.save_as(name)
	assert not user.exists() or not os.listdir(user)


@pytest.mark.parametrize("content", [b"", b"[]", b'{"a": 1,}', b"\xff\xfe", b"[" * 200000])
def test_open_reports_bad_files(tmp_path, content):
	path = tmp_path / "bad.sccprofile"
	path.write_bytes(content)
	with pytest.raises(ProfileFileError, match="Cannot open"):
		ProfileFile(path)


def test_open_reports_what_is_not_a_file(tmp_path):
	for path in (tmp_path, tmp_path / "missing"):
		with pytest.raises(ProfileFileError, match="Cannot open"):
			ProfileFile(path)


def test_config_dir(monkeypatch, tmp_path):
	monkeypatch.setenv("XDG_CONFIG_HOME", "/somewhere")
	assert str(profiles.socket_path()) == "/somewhere/scc-cc/daemon.socket"
	monkeypatch.setenv("XDG_CONFIG_HOME", "")
	monkeypatch.setenv("HOME", str(tmp_path))
	assert profiles.config_dir() == tmp_path / ".config/scc-cc"


def test_trial_copy(dirs, tmp_path):
	"""Changes can be tried out without writing the profile or listing the copy."""
	user, installed = dirs
	user.mkdir(parents=True)
	(user / "Game.sccprofile").write_text(TEXT)
	file = ProfileFile(user / "Game.sccprofile")
	file.profile.buttons.clear()
	assert file.write_trial() is None
	assert file.trial_path == user / "Game.sccprofile.mod"
	assert "KEY_A" not in file.trial_path.read_text()
	assert (user / "Game.sccprofile").read_text() == TEXT
	assert [e.name for e in list_profiles()] == ["Game", "Desktop"]
	assert profiles.display_name(file.trial_path) == "Game"
	file.save()  # the copy is not a change by another program


def test_trial_copy_of_an_installed_profile(dirs):
	"""It goes to the user's directory, which may not be there yet."""
	user, installed = dirs
	file = ProfileFile(installed / "Desktop.sccprofile")
	assert file.write_trial() is None
	assert [p.name for p in user.iterdir()] == ["Desktop.sccprofile.mod"]
	assert [p.name for p in installed.iterdir()] == ["Desktop.sccprofile"]


def test_trial_copy_that_cannot_be_written(tmp_path):
	path = tmp_path / "Game.sccprofile"
	path.write_text(TEXT)
	(tmp_path / "Game.sccprofile.mod").mkdir()
	with pytest.raises(ProfileFileError, match="Cannot write"):
		ProfileFile(path).write_trial()


def test_trial_copy_of_another_program_is_kept(tmp_path):
	path, trial = tmp_path / "Game.sccprofile", tmp_path / "Game.sccprofile.mod"
	path.write_text(TEXT)
	trial.write_text(TEXT)
	file = ProfileFile(path)
	assert file.write_trial() is None  # nothing in it that is not in the profile
	trial.write_text("unsaved")
	assert file.write_trial() == tmp_path / "Game.sccprofile.mod.old"
	trial.write_text("unsaved too")
	assert file.write_trial() == tmp_path / "Game.sccprofile.mod.old1"
	assert (tmp_path / "Game.sccprofile.mod.old").read_text() == "unsaved"
	assert (tmp_path / "Game.sccprofile.mod.old1").read_text() == "unsaved too"
	file.profile.buttons.clear()
	assert file.write_trial(ours=True) is None
	assert file.write_trial(ours=True) is None
	assert len(list(tmp_path.iterdir())) == 4
