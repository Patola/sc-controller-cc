"""SC-Controller - Paths.

Methods in this module are used to determine stuff like where user data is stored,
where sccdaemon can be executed from and similar.

This is gui-only thing, as sccdaemon doesn't really need to load anything what
python can't handle.
All this is needed since I want to have entire thing installable, runnable
from source tarball *and* debugable in working folder.
"""

import logging
import os
import pathlib
import re
import shutil
import sys

log = logging.getLogger("paths")


def get_config_path() -> str:
	"""Return configuration directory.

	~/.config/scc-cc under normal conditions.

	NOT "scc": upstream sc-controller uses that, the two projects' profiles and
	settings are not interchangeable, and sharing a directory also means
	sharing daemon.socket and daemon.pid, so two daemons would contend for
	them. See migrate_old_config.
	"""
	confdir = os.path.expanduser("~/.config")
	if "XDG_CONFIG_HOME" in os.environ:
		confdir = os.environ["XDG_CONFIG_HOME"]
	return os.path.join(confdir, "scc-cc")


def get_profiles_path() -> str:
	"""Return directory where profiles are stored.

	~/.config/scc-cc/profiles under normal conditions.
	"""
	return os.path.join(get_config_path(), "profiles")


def get_default_profiles_path() -> str:
	"""Return directory where default profiles are stored.

	Probably something like /usr/share/scc-cc/default_profiles,
	or $SCC_CC_SHARED/default_profiles if program is being started from
	script extracted from source tarball
	"""
	return os.path.join(get_share_path(), "default_profiles")


def get_menuicons_path() -> str:
	"""Return directory where menu icons are stored.

	~/.config/scc-cc/menu-icons under normal conditions.
	"""
	return os.path.join(get_config_path(), "menu-icons")


def get_default_menuicons_path() -> str:
	"""Return directory where default menu icons are stored.

	Probably something like /usr/share/scc-cc/images/menu-icons,
	or $SCC_CC_SHARED/images/menu-icons if program is being started from
	script extracted from source tarball
	"""
	return os.path.join(get_share_path(), "images/menu-icons")


def get_button_images_path() -> str:
	"""Return directory where button images are stored.

	/usr/share/scc-cc/images/button-images by default.
	"""
	return os.path.join(get_share_path(), "images/button-images")


def get_menus_path() -> str:
	"""Return directory where profiles are stored.

	~/.config/scc-cc/profiles under normal conditions.
	"""
	return os.path.join(get_config_path(), "menus")


def get_default_menus_path() -> str:
	"""Return directory where default profiles are stored.

	Probably something like /usr/share/scc-cc/default_profiles,
	or ./default_profiles if program is being started from
	extracted source tarball
	"""
	return os.path.join(get_share_path(), "default_menus")


def get_controller_icons_path() -> str:
	"""Return directory where controller icons are stored.

	~/.config/scc-cc/controller-icons under normal conditions.

	This directory may not exist.
	"""
	return os.path.join(get_config_path(), "controller-icons")


def get_default_controller_icons_path() -> str:
	"""Return directory where controller icons are stored.

	Probably something like /usr/share/scc-cc/images/controller-icons,
	or ./images/controller-icons if program is being started from
	extracted source tarball.

	This directory should always exist.
	"""
	return os.path.join(get_share_path(), "images", "controller-icons")


def get_share_path() -> str:
	"""Return directory where shared files are kept.

	Usually "/usr/share/scc-cc" or $SCC_CC_SHARED if program is being started from
	script extracted from source tarball
	"""
	if "SCC_CC_SHARED" in os.environ:
		return os.environ["SCC_CC_SHARED"]
	paths = (
		"/usr/local/share/scc-cc/",
		os.path.expanduser("~/.local/share/scc-cc"),
		os.path.join(sys.prefix, "share/scc-cc"),
	)
	for path in paths:
		if os.path.exists(path):
			return path
	# No path found, assume default and hope for best
	return "/usr/share/scc-cc"


def get_pid_file() -> str:
	"""Return path to PID file.

	~/.config/scc-cc/daemon.pid under normal conditions.
	"""
	return os.path.join(get_config_path(), "daemon.pid")


def get_daemon_socket() -> str:
	"""Return path to socket that can be used to control sccdaemon.

	~/.config/scc-cc/daemon.socket under normal conditions.
	"""
	return os.path.join(get_config_path(), "daemon.socket")


# Runtime state that belongs to a particular daemon process, not to the user's
# settings: copying these would point the new installation at a socket and a
# pid that are not its own.
_NOT_MIGRATED = ("daemon.socket", "daemon.pid")

# Menus and profiles may hold shell() actions naming commands this fork
# renamed -- the GUI writes them itself, from DEFAULT_MENU_OPTIONS. Left alone,
# a migrated "Run Program..." item appears in the OSD menu and silently does
# nothing, which is the worst of both outcomes. Each pattern is written so that
# applying it twice is a no-op.
_COMMAND_RENAMES = (
	(re.compile(r"\bscc-osd-"), "scc-cc-osd-"),
	(re.compile(r"\bscc-daemon\b"), "scc-cc-daemon"),
	(re.compile(r"\bsc-controller\b(?!-cc)"), "sc-controller-cc"),
)
_REWRITTEN = ("*.menu", "*.sccprofile")


def _rewrite_renamed_commands(root: str) -> int:
	"""Updates command names inside migrated menus and profiles. Returns the
	number of files changed."""
	changed = 0
	for pattern in _REWRITTEN:
		for path in pathlib.Path(root).rglob(pattern):
			try:
				before = path.read_text()
			except (OSError, UnicodeDecodeError):
				continue
			after = before
			for rx, replacement in _COMMAND_RENAMES:
				after = rx.sub(replacement, after)
			if after != before:
				try:
					path.write_text(after)
				except OSError as e:
					log.warning("Could not update commands in %s: %s", path, e)
					continue
				changed += 1
	return changed


def get_old_config_path() -> str:
	"""Where this fork kept its settings before the namespace split."""
	confdir = os.path.expanduser("~/.config")
	if "XDG_CONFIG_HOME" in os.environ:
		confdir = os.environ["XDG_CONFIG_HOME"]
	return os.path.join(confdir, "scc")


def migrate_old_config() -> bool:
	"""Seeds a fresh config directory from the pre-split one, once.

	Returns True if anything was copied.

	COPIES rather than moves, deliberately. That directory is also upstream
	sc-controller's, and the point of the split is that both can be installed
	at once -- taking it away would break the very setup this is for. The cost
	is that later changes on either side do not follow, which is correct:
	the profiles are not interchangeable.

	Does nothing once the new directory exists, so a user who deletes a profile
	here does not find it back tomorrow.
	"""
	new, old = get_config_path(), get_old_config_path()
	if not os.path.isdir(old):
		return False
	# Keyed on config.json, not on the directory: several things create a
	# SUBDIRECTORY of the config path before anything reads it -- the GUI's
	# UserDataManager makes profiles/, menus/ and menu-icons/ in its
	# constructor -- so "the directory exists" was true before the migration
	# ever ran, and it silently skipped. config.json is written by Config(),
	# which is what actually marks this installation as set up.
	if os.path.exists(os.path.join(new, "config.json")):
		return False
	try:
		shutil.copytree(old, new, ignore=shutil.ignore_patterns(*_NOT_MIGRATED),
			symlinks=True, dirs_exist_ok=True)
	except Exception as e:
		# Not fatal: a fresh default config is a working state, and failing to
		# start because an old directory could not be read would be worse.
		log.error("Could not copy settings from %s to %s: %s", old, new, e)
		return False
	log.info("Copied settings from %s to %s; %s is left untouched and is still "
		"used by upstream sc-controller.", old, new, old)
	rewritten = _rewrite_renamed_commands(new)
	if rewritten:
		log.info("Updated renamed commands in %d migrated file(s).", rewritten)
	return True
