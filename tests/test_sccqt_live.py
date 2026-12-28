# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Which inputs are in use, and the configuration file. Needs no Qt.

Written from `docs/protocol.md` and `docs/config-file.md`, without reference to
`scc_cc`.
"""

import json
from pathlib import Path

import pytest

from sccqt.config import ConfigError, change_config, config_path, read_config
from sccqt.live import Live
from sccqt.looks import read_look

ROOT = Path(__file__).parent.parent
CONTROLLERS = [
	("sc-config.json", 0), ("sc2.config.json", 145), ("deck.config.json", 145), ("ds4-config.json", 41),
	("ds5-config.json", 41), ("x360-config.json", 33), ("", 0),
]  # fmt: skip


def live(config="sc2.config.json", flags=145):
	return Live(read_look(config, flags, str(ROOT)))


@pytest.mark.parametrize(("config", "flags"), CONTROLLERS)
def test_every_input_lights_up_and_goes_out(config, flags):
	look = read_look(config, flags, str(ROOT))
	state, seen = Live(look), set()
	for source in state.sources:
		values = [255, 0] if source in ("LT", "RT") else [0, -20000]
		assert state.event(source, values)
		assert len(state.keys) == 1
		seen |= state.keys
		assert not state.event(source, values)  # nothing new
		assert state.event(source, [0] * len(values))
		assert not state.keys
	assert seen == look.inputs - {"gyro"}  # which has no events


def test_only_known_sources():
	"""An old daemon closes the connection for any other."""
	pytest.importorskip("PySide6.QtNetwork", exc_type=ImportError)
	from sccqt.client import SOURCES

	for config, flags in CONTROLLERS:
		assert set(live(config, flags).sources) <= SOURCES


def test_small_movements_of_sticks_and_triggers():
	state = live()
	assert not state.event("STICK", [900, -1200])
	assert not state.event("RT", [5, 0])
	assert not state.event("RT", [2, 200])  # the second is where it was before
	assert state.event("LSTICK", [0, 9000])  # another name for it
	assert state.keys == {"stick"}
	assert state.event("STICK", [900, -1200])


def test_a_finger_on_a_pad():
	state = live()
	assert state.event("LPADTOUCH", [1])
	assert not state.event("LEFT", [0, 0])  # exactly in the middle
	assert not state.event("LEFT", [200, 5])
	assert state.keys == {"pad_left"}
	assert state.event("LPADTOUCH", [0])  # also if it does not go back to the middle
	assert not state.keys
	assert state.event("LEFT", [200, 5])
	assert state.event("LEFT", [0, 0])


def test_right_stick_in_the_place_of_a_pad():
	state = live("ds5-config.json", 41)
	assert "RPADTOUCH" not in state.sources
	assert not state.event("RIGHT", [900, 900])
	assert state.event("RIGHT", [9000, 900])
	assert state.keys == {"pad_right"}


def test_events_that_make_no_sense():
	state = live()
	assert not state.event("NEW", [1])
	assert not state.event("A", [])
	assert not state.keys


@pytest.fixture
def path(tmp_path, monkeypatch):
	monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
	return config_path()


def test_config_keeps_everything_else(path):
	assert read_config() == {}
	change_config(enable_sniffing=True)
	assert read_config() == {"enable_sniffing": True}
	path.write_text(json.dumps({"enable_sniffing": False, "new": {"ü": [1]}, "recent_max": 3}))
	path.chmod(0o600)
	change_config(enable_sniffing=True)
	assert read_config() == {"enable_sniffing": True, "new": {"ü": [1]}, "recent_max": 3}
	assert path.stat().st_mode & 0o777 == 0o600
	assert [p.name for p in path.parent.iterdir()] == ["config.json"]


@pytest.mark.parametrize("text", ["{,}", "[]", ""])
def test_damaged_config_is_left_alone(path, text):
	path.parent.mkdir()
	path.write_text(text)
	assert read_config() == {}
	with pytest.raises(ConfigError, match="Cannot read"):
		change_config(enable_sniffing=True)
	assert path.read_text() == text
