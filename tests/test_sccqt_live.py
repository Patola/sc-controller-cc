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
def test_every_input_shows_and_stops(config, flags):
	look = read_look(config, flags, str(ROOT))
	state, seen = Live(look), set()
	for source in state.sources:
		moves = source in ("STICK", "RSTICK", "LEFT", "RIGHT", "CPAD", "DPAD")
		values = [0, -20000] if moves else [255, 0] if source in ("LT", "RT") else [1]
		state.event(source, values)
		found = state.pressed | state.touched
		assert found or source == "CPADTOUCH"  # shown when it is known where
		seen |= found
		state.event(source, [0] * len(values))
		assert not state.pressed and not state.touched and not state.dots
	assert seen == look.inputs - {"gyro"}  # which has no events


def test_only_known_sources():
	"""An old daemon closes the connection for any other."""
	pytest.importorskip("PySide6.QtNetwork", exc_type=ImportError)
	from sccqt.client import SOURCES

	for config, flags in CONTROLLERS:
		assert set(live(config, flags).sources) <= SOURCES


def test_sticks_and_triggers():
	state = live()
	state.event("STICK", [900, -1200])
	assert not state.dots
	state.event("LSTICK", [0, 16384])  # another name for it
	assert state.dots == {"stick": (0, 0.5)}
	state.event("STICK", [900, -1200])
	assert not state.dots
	state.event("RT", [3, 0])
	assert state.pressed == {"trigger_right"}
	state.event("RT", [0, 3])  # the second is where it was before
	assert not state.pressed


def test_touching_is_not_pressing():
	state = live()
	state.event("LSTICKTOUCH", [1])
	assert state.dots == {"stick": (0, 0)}
	assert state.touched == {"stick", "LSTICKTOUCH"} and not state.pressed
	state.event("STICKPRESS", [1])
	assert state.pressed == {"STICKPRESS"}
	state.event("RPADTOUCH", [1])
	state.event("RIGHT", [-16384, 0])
	assert state.dots["pad_right"] == (-0.5, 0) and "RPAD" not in state.pressed
	state.event("RPAD", [1])
	assert "RPAD" in state.pressed


def test_a_finger_on_a_pad():
	state = live()
	state.event("LPADTOUCH", [1])
	state.event("LEFT", [0, 0])  # exactly in the middle
	assert state.touched == {"pad_left"}
	state.event("LEFT", [200, 5])
	state.event("LPADTOUCH", [0])  # also if it does not go back to the middle
	assert not state.touched
	state.event("LEFT", [200, 5])
	assert state.touched == {"pad_left"}


def test_centre_touchpad():
	state = live("ds5-config.json", 41)
	state.event("CPAD", [0, 0])  # sent when observing starts
	assert not state.dots
	state.event("CPADTOUCH", [1])
	assert not state.dots  # not known where yet
	for position, place in (
		([-32768, 32767], (-1, 1)),
		([32767, 32767], (1, 1)),
		([-32768, -32768], (-1, -1)),
		([40000, -40000], (1, -1)),  # past the end
		([0, 0], (0, 0)),
	):
		state.event("CPAD", position)
		assert state.dots["cpad"] == pytest.approx(place, abs=0.001)
	state.event("CPADTOUCH", [0])
	assert not state.dots
	state.event("CPAD", [0, 0])
	assert not state.dots
	state.event("CPADTOUCH", [1])
	assert not state.dots  # not in the middle for a moment
	state.event("CPAD", [-20000, 9000])
	assert state.dots["cpad"][0] < 0 < state.dots["cpad"][1]


def test_right_stick_in_the_place_of_a_pad():
	state = live("ds5-config.json", 41)
	assert "RPADTOUCH" not in state.sources
	state.event("RIGHT", [900, 900])
	assert not state.dots
	state.event("RIGHT", [16384, 900])
	assert state.dots.keys() == {"pad_right"}


def test_events_that_make_no_sense():
	state = live()
	state.event("NEW", [1])
	state.event("A", [])
	state.event("STICK", [20000])
	assert not state.pressed and not state.touched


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
