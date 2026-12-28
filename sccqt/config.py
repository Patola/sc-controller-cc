# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The configuration file, shared with the daemon and other programs. Needs no Qt.

Clean-room: written from `docs/config-file.md`, with no reference to the
implementation in `scc_cc`.
"""

import json
from pathlib import Path
from typing import Any

from sccprofile.jsonio import write_text

from .profiles import config_dir


class ConfigError(Exception):
	"""The file could not be changed. The text is for the user."""


def config_path() -> Path:
	"""Where the file is."""
	return config_dir() / "config.json"


def read_config() -> dict[str, Any]:
	"""All settings. Empty if there is no file, or if it is damaged."""
	try:
		return _load()
	except (OSError, ValueError, RecursionError):
		return {}


def change_config(**changes: Any) -> None:
	"""Change some settings and keep everything else that is in the file now.

	A damaged file is left alone, because the daemon keeps a copy of it when it
	finds it.
	"""
	path = config_path()
	try:
		config = _load()
	except FileNotFoundError:
		config = {}
	except (OSError, ValueError, RecursionError) as exc:
		raise ConfigError(f"Cannot read {path}: {getattr(exc, 'strerror', None) or exc}") from exc
	try:
		path.parent.mkdir(parents=True, exist_ok=True)
		write_text(path, json.dumps(config | changes, ensure_ascii=False, indent=4) + "\n")
	except (OSError, ValueError) as exc:
		raise ConfigError(f"Cannot write {path}: {getattr(exc, 'strerror', None) or exc}") from exc


def _load() -> dict[str, Any]:
	config = json.loads(config_path().read_text(encoding="utf-8"))
	if not isinstance(config, dict):
		raise ValueError("it does not contain settings")
	return config
