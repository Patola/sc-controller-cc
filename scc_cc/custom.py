#!/usr/bin/env python3
"""SC-Controller - Custom module loader

Loads ~/.config/scc-cc/custom.py, if present. This allows injecting custom
action classes by user and breaking everything in very creative ways.

load_custom_module function needs to be called by daemon and GUI, so it exists
in separate module.
"""

import importlib.util
import os
import re

from scc_cc.paths import get_config_path

# A custom.py written for this fork before v0.6.1.0, or for upstream
# sc-controller, imports the package under its old name. That import now fails,
# and "No module named 'scc'" does not tell anyone what to do about it.
_OLD_PACKAGE_IMPORT = re.compile(r"(?m)^\s*(?:from|import)\s+scc(?:\.|\s|$)")


def load_custom_module(log, who_calls="daemon"):
	"""Loads and imports ~/.config/scc-cc/custom.py, if it is present and
	displays big, fat warning in such case.

	Returns True if the file was loaded.
	"""
	filename = os.path.join(get_config_path(), "custom.py")
	if not os.path.exists(filename):
		return False

	log.warning("=" * 60)
	log.warning("Loading %s", filename)
	log.warning(
		"If you don't know what this means or you haven't created it, stop daemon right now and remove this file.",
	)
	log.warning("")
	log.warning("Also try removing it if %s crashes shortly after this message.", who_calls)

	try:
		source = open(filename).read()
	except OSError as e:
		log.error("Could not read %s: %s", filename, e)
		log.warning("=" * 60)
		return False

	if _OLD_PACKAGE_IMPORT.search(source):
		# Say this before attempting the import, so the explanation appears
		# whether or not the import happens to fail for this reason first.
		log.error("%s imports 'scc', which this program no longer provides.", filename)
		log.error("Change 'import scc' to 'import scc_cc' (and 'from scc.x' to "
			"'from scc_cc.x'). The package was renamed in v0.6.1.0 so that "
			"SC Controller CC and sc-controller can be installed together.")

	try:
		spec = importlib.util.spec_from_file_location("custom", filename)
		module = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(module)
	except Exception as e:
		# Carry on without it. This is opt-in code the user injected; losing a
		# custom action is a smaller harm than refusing to start, and the lines
		# above say exactly what went wrong. Previously this used imp, which
		# Python removed in 3.12, so the whole feature raised ModuleNotFoundError
		# before it ever reached the user's file.
		log.error("Failed to load %s: %s", filename, e)
		log.error("Continuing without it.")
		log.warning("=" * 60)
		return False

	log.warning("=" * 60)
	return True
