"""Seeding the new config directory from the pre-split one.

This fork used ~/.config/scc, the same directory as upstream sc-controller, so
the two shared profiles that are not interchangeable and -- worse -- shared
daemon.socket and daemon.pid, which two running daemons would contend for
(#14). The directory is now ~/.config/scc-cc, and existing users' settings are
copied across once.

Copied, not moved: the old directory is also upstream's, and the point of the
split is that both can be installed at once.
"""
import os

import pytest

from scc_cc import paths


@pytest.fixture
def dirs(tmp_path, monkeypatch):
	"""A fake XDG_CONFIG_HOME, so the real ~/.config is never touched."""
	monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
	return tmp_path / "scc", tmp_path / "scc-cc"


def test_settings_are_copied_once(dirs):
	old, new = dirs
	(old / "profiles").mkdir(parents=True)
	(old / "config.json").write_text('{"recent_max": 7}')
	(old / "profiles" / "Mine.sccprofile").write_text("{}")

	assert paths.migrate_old_config() is True
	assert (new / "config.json").read_text() == '{"recent_max": 7}'
	assert (new / "profiles" / "Mine.sccprofile").exists()


def test_the_old_directory_is_left_alone(dirs):
	"""Upstream still uses it; moving would break the setup this is for."""
	old, new = dirs
	old.mkdir(parents=True)
	(old / "config.json").write_text("{}")

	paths.migrate_old_config()
	assert (old / "config.json").exists(), "the old settings were taken away"


def test_runtime_state_is_not_copied(dirs):
	"""A socket and pid belong to a daemon process, not to the user."""
	old, new = dirs
	old.mkdir(parents=True)
	(old / "config.json").write_text("{}")
	(old / "daemon.pid").write_text("12345")
	(old / "daemon.socket").write_text("")

	paths.migrate_old_config()
	assert not (new / "daemon.pid").exists()
	assert not (new / "daemon.socket").exists()


def test_it_does_not_run_twice(dirs):
	"""Otherwise a profile deleted here would reappear tomorrow."""
	old, new = dirs
	old.mkdir(parents=True)
	(old / "config.json").write_text('{"a": 1}')
	assert paths.migrate_old_config() is True

	(new / "config.json").write_text('{"a": 2}')
	assert paths.migrate_old_config() is False
	assert (new / "config.json").read_text() == '{"a": 2}', "overwrote newer settings"


def test_nothing_to_migrate_is_not_an_error(dirs):
	old, new = dirs
	assert not old.exists()
	assert paths.migrate_old_config() is False
	assert not new.exists(), "created a directory with nothing to put in it"


def test_an_unreadable_old_directory_does_not_stop_startup(dirs, monkeypatch):
	"""A fresh default config is a working state; refusing to start because an
	old directory could not be read would be worse.
	"""
	old, new = dirs
	old.mkdir(parents=True)
	(old / "config.json").write_text("{}")

	def explode(*a, **kw):
		raise PermissionError("nope")

	monkeypatch.setattr("scc_cc.paths.shutil.copytree", explode)
	assert paths.migrate_old_config() is False


def test_the_two_directories_are_not_the_same_place(dirs):
	"""The whole point: separate from upstream's."""
	assert paths.get_config_path() != paths.get_old_config_path()
	assert os.path.basename(paths.get_config_path()) == "scc-cc"
	assert os.path.basename(paths.get_old_config_path()) == "scc"


def test_a_directory_created_by_something_else_does_not_block_it(dirs):
	"""The bug that made this silently not happen on a real machine.

	The GUI's UserDataManager creates profiles/, menus/ and menu-icons/ in its
	constructor, before anything reads the config. That made the config path
	exist, so a guard of "the directory exists" skipped the migration and the
	user got empty directories plus a default config -- with their profiles
	still sitting in the old location.
	"""
	old, new = dirs
	(old / "profiles").mkdir(parents=True)
	(old / "menus").mkdir()
	(old / "config.json").write_text('{"recent_max": 7}')
	(old / "profiles" / "Mine.sccprofile").write_text("{}")
	(old / "menus" / "Default.menu").write_text("[]")

	# exactly what UserDataManager does first
	(new / "profiles").mkdir(parents=True)
	(new / "menus").mkdir()
	(new / "menu-icons").mkdir()

	assert paths.migrate_old_config() is True
	assert (new / "config.json").read_text() == '{"recent_max": 7}'
	assert (new / "profiles" / "Mine.sccprofile").exists()
	assert (new / "menus" / "Default.menu").exists(), "menus were left behind"


def test_an_installation_already_set_up_is_not_overwritten(dirs):
	"""config.json present means this installation has been used; its settings
	must survive, even though the old directory still exists.
	"""
	old, new = dirs
	old.mkdir(parents=True)
	(old / "config.json").write_text('{"from": "old"}')
	new.mkdir(parents=True)
	(new / "config.json").write_text('{"from": "new"}')

	assert paths.migrate_old_config() is False
	assert (new / "config.json").read_text() == '{"from": "new"}'


def test_renamed_commands_inside_menus_are_updated(dirs):
	"""A migrated menu that still says scc-osd-launcher shows the item and does
	nothing when it is chosen -- the commands were renamed with everything else.
	The GUI writes these itself, from DEFAULT_MENU_OPTIONS.
	"""
	old, new = dirs
	(old / "menus").mkdir(parents=True)
	(old / "config.json").write_text("{}")
	(old / "menus" / "Default.menu").write_text(
		"""[{"name": "Run Program...", "action": "shell('scc-osd-launcher')"},"""
		""" {"name": "Bindings", "action": "shell('scc-osd-show-bindings')"},"""
		""" {"name": "Edit", "action": "shell('sc-controller --osd')"},"""
		""" {"name": "Restart", "action": "shell('scc-daemon restart')"}]""")

	assert paths.migrate_old_config() is True
	menu = (new / "menus" / "Default.menu").read_text()
	assert "scc-cc-osd-launcher" in menu
	assert "scc-cc-osd-show-bindings" in menu
	assert "sc-controller-cc --osd" in menu
	assert "scc-cc-daemon restart" in menu


def test_rewriting_commands_is_idempotent(dirs):
	"""Applying the renames to already-renamed text must not produce
	scc-cc-cc-osd-* or sc-controller-cc-cc.
	"""
	old, new = dirs
	(old / "menus").mkdir(parents=True)
	(old / "config.json").write_text("{}")
	already = ("""[{"action": "shell('scc-cc-osd-launcher')"},"""
	           """ {"action": "shell('sc-controller-cc --osd')"},"""
	           """ {"action": "shell('scc-cc-daemon restart')"}]""")
	(old / "menus" / "Default.menu").write_text(already)

	paths.migrate_old_config()
	assert (new / "menus" / "Default.menu").read_text() == already


def test_profiles_are_rewritten_too(dirs):
	"""shell() actions live in profiles as readily as in menus."""
	old, new = dirs
	(old / "profiles").mkdir(parents=True)
	(old / "config.json").write_text("{}")
	(old / "profiles" / "Mine.sccprofile").write_text(
		"""{"buttons": {"A": {"action": "shell('scc-osd-menu Default.menu')"}}}""")

	paths.migrate_old_config()
	assert "scc-cc-osd-menu" in (new / "profiles" / "Mine.sccprofile").read_text()


def test_unrelated_text_is_not_touched(dirs):
	"""Only the commands this fork actually renamed."""
	old, new = dirs
	(old / "menus").mkdir(parents=True)
	(old / "config.json").write_text("{}")
	(old / "menus" / "Default.menu").write_text(
		"""[{"action": "shell('xdotool key a')"}, {"name": "sccprofile notes"}]""")

	paths.migrate_old_config()
	text = (new / "menus" / "Default.menu").read_text()
	assert "xdotool key a" in text
	assert "sccprofile notes" in text
